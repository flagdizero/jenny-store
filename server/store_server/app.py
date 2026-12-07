"""Le due app: la vetrina pubblica (dietro il tunnel) e l'amministrazione (sul tailnet).

Sono due app su due porte, non due prefissi della stessa: la porta pubblica è l'unica
che il Cloudflare Tunnel conosce, e quella d'amministrazione si pubblica solo
sull'indirizzo Tailscale di hps (``docker-compose.yml``). Il token d'amministrazione è il
secondo cancello, non il primo.

Pubblico, solo GET, niente telemetria: nessun cookie, nessun identificativo, nessun IP
nei log (uvicorn parte con ``access_log=False``). Si contano gli scaricamenti per pezzo.
"""

from __future__ import annotations

import hmac
import threading
import time
from collections import defaultdict

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from store_server.config import Settings
from store_server.storage import MAX_PACKAGE_BYTES, RefusedError, Store

COVER_TYPES = {"svg": "image/svg+xml", "png": "image/png", "webp": "image/webp", "jpg": "image/jpeg"}
IMMUTABLE = "public, max-age=31536000, immutable"
_NO_STORE = {"Cache-Control": "no-store"}


class _RateLimit:
    """Un secchio per indirizzo, in memoria: si scorda tutto al riavvio, e non si scrive."""

    def __init__(self, per_minute: int) -> None:
        self.rate = per_minute / 60.0
        self.burst = float(per_minute)
        self._buckets: dict[str, tuple[float, float]] = defaultdict(lambda: (self.burst, time.monotonic()))
        self._lock = threading.Lock()

    def allow(self, who: str) -> bool:
        with self._lock:
            tokens, last = self._buckets[who]
            now = time.monotonic()
            tokens = min(self.burst, tokens + (now - last) * self.rate)
            if tokens < 1:
                self._buckets[who] = (tokens, now)
                return False
            self._buckets[who] = (tokens - 1, now)
            if len(self._buckets) > 50_000:
                self._buckets.clear()
            return True


def _client(request: Request) -> str:
    # Dietro il tunnel l'indirizzo vero è in CF-Connecting-IP; serve solo al limite, mai scritto.
    return request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "?")


def _error(code: str, status: int, message: str = "") -> JSONResponse:
    return JSONResponse({"error": code, "message": message}, status_code=status, headers=_NO_STORE)


def create_public_app(store: Store, settings: Settings) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    limit = _RateLimit(settings.rate_per_minute)

    @app.middleware("http")
    async def _limit(request: Request, call_next):  # type: ignore[no-untyped-def]
        if request.url.path.startswith("/v1/") and not limit.allow(_client(request)):
            return _error("slow_down", 429)
        return await call_next(request)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    def readyz() -> Response:
        if store.index is None:
            return _error("no_index", 503, "nothing published yet")
        return JSONResponse({"status": "ok", "serial": store.index.serial})

    @app.get("/v1/index.json")
    def index(request: Request) -> Response:
        current = store.index
        if current is None:
            return _error("no_index", 404, "nothing published yet")
        headers = {"ETag": current.etag, "Cache-Control": "public, max-age=300"}
        if request.headers.get("if-none-match") == current.etag:
            return Response(status_code=304, headers=headers)
        return Response(current.body, media_type="application/json", headers=headers)

    @app.get("/v1/index.json.sig")
    def index_sig(request: Request) -> Response:
        current = store.index
        if current is None:
            return _error("no_index", 404, "nothing published yet")
        headers = {"ETag": current.etag, "Cache-Control": "public, max-age=300"}
        if request.headers.get("if-none-match") == current.etag:
            return Response(status_code=304, headers=headers)
        return Response(current.signature, media_type="application/octet-stream", headers=headers)

    @app.get("/v1/p/{pkg_id}/{name}")
    def package(pkg_id: str, name: str, request: Request) -> Response:
        if not name.endswith(".jenny"):
            return _error("not_found", 404)
        version = name.removesuffix(".jenny")
        path = store.package_path(pkg_id, version)
        if path is None:
            return _error("not_found", 404)
        if not store.is_listed(pkg_id):
            return _error("not_found", 404)
        data = path.read_bytes()
        store.count_download(pkg_id, version)
        return Response(data, media_type="application/zip", headers={"Cache-Control": IMMUTABLE})

    @app.get("/v1/c/{name}")
    def cover(name: str) -> Response:
        path = store.cover_path(name)
        if path is None:
            return _error("not_found", 404)
        kind = COVER_TYPES[name.rsplit(".", 1)[1]]
        headers = {"Cache-Control": IMMUTABLE, "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
                   "X-Content-Type-Options": "nosniff"}
        return Response(path.read_bytes(), media_type=kind, headers=headers)

    return app


async def _body(request: Request, cap: int) -> bytes:
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > cap:
        raise RefusedError("too_big", "body too large", 413)
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > cap:
            raise RefusedError("too_big", "body too large", 413)
        chunks.append(chunk)
    return b"".join(chunks)


def create_admin_app(store: Store, settings: Settings) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def _auth(request: Request, call_next):  # type: ignore[no-untyped-def]
        if request.url.path == "/healthz":
            return await call_next(request)
        given = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        if not settings.admin_token or not hmac.compare_digest(given, settings.admin_token):
            return _error("unauthorized", 401)
        return await call_next(request)

    @app.exception_handler(RefusedError)
    async def _refused(_request: Request, exc: RefusedError) -> JSONResponse:
        return _error(exc.code, exc.status, str(exc))

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.put("/admin/v1/p/{pkg_id}/{version}")
    async def put_package(pkg_id: str, version: str, request: Request) -> JSONResponse:
        data = await _body(request, MAX_PACKAGE_BYTES + 1)
        created = store.put_package(pkg_id, version, data)
        return JSONResponse({"ok": True, "created": created}, status_code=201 if created else 200)

    @app.put("/admin/v1/c/{name}")
    async def put_cover(name: str, request: Request) -> JSONResponse:
        data = await _body(request, 200 * 1024 + 1)
        created = store.put_cover(name, data)
        return JSONResponse({"ok": True, "created": created}, status_code=201 if created else 200)

    @app.put("/admin/v1/index")
    async def put_index(request: Request) -> JSONResponse:
        import base64
        import json

        raw = await _body(request, 8 * 1024 * 1024)
        try:
            payload = json.loads(raw)
            body = base64.b64decode(payload["index"], validate=True)
            signature = base64.b64decode(payload["signature"], validate=True)
        except (ValueError, KeyError, TypeError) as exc:
            raise RefusedError("bad_request", "send {index, signature} in base64") from exc
        serial = store.put_index(body, signature)
        return JSONResponse({"ok": True, "serial": serial})

    @app.get("/admin/v1/stats")
    def stats(days: int = 30) -> dict[str, object]:
        return {"rows": store.stats(max(1, min(days, 366)))}

    return app
