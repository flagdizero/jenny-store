"""``bottega publish``: carica ``dist/v1/`` sul server d'amministrazione.

L'ordine è la regola: **prima i pacchetti e le copertine, poi l'indice**. In nessun
momento l'indice in vetrina punta a un file che non c'è, e il server lo ricontrolla.
Ricaricare un file identico è innocuo (risponde 200); uno diverso con lo stesso nome viene
rifiutato (409), ed è il segno che una versione è cambiata senza alzare il numero.

Il token d'amministrazione arriva da ``BOTTEGA_ADMIN_TOKEN`` o dal file indicato da
``BOTTEGA_ADMIN_TOKEN_FILE`` (di default ``server/secrets/admin_token``, quello del
container sul Mac).
"""

from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _token() -> str:
    token = os.environ.get("BOTTEGA_ADMIN_TOKEN")
    if token:
        return token.strip()
    path = Path(os.environ.get("BOTTEGA_ADMIN_TOKEN_FILE") or REPO / "server" / "secrets" / "admin_token")
    if not path.is_file():
        raise SystemExit(f"no admin token: set BOTTEGA_ADMIN_TOKEN or create {path}")
    return path.read_text(encoding="utf-8").strip()


def _put(url: str, token: str, data: bytes, content_type: str) -> tuple[int, dict]:
    if not url.startswith(("http://127.0.0.1", "http://localhost", "http://100.", "https://")):
        raise SystemExit(f"refusing to send the admin token to {url}")
    request = urllib.request.Request(url, data=data, method="PUT", headers={  # noqa: S310
        "Authorization": f"Bearer {token}", "Content-Type": content_type})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 — schema controllato sopra
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        body = exc.read()
        try:
            return exc.code, json.loads(body)
        except ValueError:
            return exc.code, {"error": body.decode("utf-8", "replace")[:200]}


def publish(dist: Path, base: str) -> int:
    """Si carica sempre tutto: un file identico costa una richiesta, non un rischio."""
    base = base.rstrip("/")
    index = dist / "index.json"
    signature = dist / "index.json.sig"
    if not index.is_file() or not signature.is_file():
        raise SystemExit(f"nothing to publish in {dist}: run sign first")
    token = _token()
    uploaded = 0
    for path in sorted((dist / "p").glob("*/*.jenny")):
        status, body = _put(f"{base}/admin/v1/p/{path.parent.name}/{path.stem}", token,
                            path.read_bytes(), "application/zip")
        if status not in (200, 201):
            raise SystemExit(f"{path.parent.name} {path.stem}: {status} {body}")
        uploaded += status == 201
    for path in sorted((dist / "c").glob("*")):
        status, body = _put(f"{base}/admin/v1/c/{path.name}", token, path.read_bytes(),
                            "application/octet-stream")
        if status not in (200, 201):
            raise SystemExit(f"cover {path.name}: {status} {body}")
        uploaded += status == 201
    payload = json.dumps({"index": base64.b64encode(index.read_bytes()).decode("ascii"),
                          "signature": base64.b64encode(signature.read_bytes()).decode("ascii")})
    status, body = _put(f"{base}/admin/v1/index", token, payload.encode("utf-8"), "application/json")
    if status != 200:
        raise SystemExit(f"index: {status} {body}")
    print(f"{uploaded} new files, index {body.get('serial')} in the shop window")
    return 0
