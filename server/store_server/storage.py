"""I file della bottega sul volume, e le regole per cambiarli.

```
<data>/p/<id>/<versione>.jenny     i pacchetti: una versione non cambia mai i suoi byte
<data>/c/<sha256>.<ext>            le copertine e le icone, nominate per hash
<data>/index/<serial>.json(.sig)   tutti gli indici accettati, non solo l'ultimo
<data>/current                     il serial dell'indice in vetrina (sostituito atomicamente)
<data>/listed.json                 [id, …]: i pezzi che un indice ha messo in vetrina, anche
                                   dopo che ne escono (i file non si cancellano)
<data>/stats.sqlite                scaricamenti per pezzo, versione e giorno; mai un IP
```

**Il server non ha la chiave privata**: accetta un indice solo se la firma torna con una
delle chiavi pubbliche ammesse, se il ``serial`` sale e se ogni file che cita c'è già con
l'hash giusto. Chi controlla il server può spegnere la bottega, non far installare altro.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

ID_RE = re.compile(r"\A[a-z0-9]+(?:-[a-z0-9]+)*\.[a-z0-9]+(?:-[a-z0-9]+)*\Z")
VERSION_RE = re.compile(r"\A\d{1,4}(?:\.\d{1,4}){0,2}\Z")
COVER_RE = re.compile(r"\A([0-9a-f]{64})\.(svg|png|webp|jpg)\Z")
KEY_NAME_RE = re.compile(r"\A[a-z0-9][a-z0-9-]{0,40}\Z")
INDEX_FORMAT = 1
MAX_PACKAGE_BYTES = 2 * 1024 * 1024
MAX_COVER_BYTES = 200 * 1024
MAX_INDEX_BYTES = 4 * 1024 * 1024


class RefusedError(Exception):
    """Una richiesta d'amministrazione rifiutata: ``code`` per il client, ``status`` HTTP."""

    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


@dataclass(frozen=True)
class Index:
    serial: int
    body: bytes
    signature: bytes
    data: dict[str, Any]

    @property
    def etag(self) -> str:
        return '"' + hashlib.sha256(self.body).hexdigest()[:32] + '"'

    def entry(self, pkg_id: str) -> dict[str, Any] | None:
        return next((p for p in self.data.get("packages") or [] if p.get("id") == pkg_id), None)


class Store:
    def __init__(self, data_dir: Path, keys_dir: Path, accepted_keys: tuple[str, ...]) -> None:
        self.root = data_dir
        self.keys_dir = keys_dir
        self.accepted_keys = accepted_keys
        self._lock = threading.Lock()
        self._index: Index | None = None
        self._stats = _Stats(self.root / "stats.sqlite")
        self.reload()

    # ── lettura ──────────────────────────────────────────────────────────

    def reload(self) -> None:
        current = self.root / "current"
        if not current.is_file():
            self._index = None
            return
        serial = int(current.read_text().strip())
        body = (self.root / "index" / f"{serial}.json").read_bytes()
        sig = (self.root / "index" / f"{serial}.json.sig").read_bytes()
        self._index = Index(serial, body, sig, json.loads(body))

    @property
    def index(self) -> Index | None:
        return self._index

    def package_path(self, pkg_id: str, version: str) -> Path | None:
        if not ID_RE.match(pkg_id) or not VERSION_RE.match(version):
            return None
        path = self.root / "p" / pkg_id / f"{version}.jenny"
        return path if path.is_file() else None

    def cover_path(self, name: str) -> Path | None:
        if not COVER_RE.match(name):
            return None
        path = self.root / "c" / name
        return path if path.is_file() else None

    def is_listed(self, pkg_id: str) -> bool:
        """Un indice ha messo il pezzo in vetrina, quello di adesso o uno di prima.

        Ogni pezzo è gratis (dal 07/12/2026), ma un file caricato e mai messo in vetrina
        non si serve: è una prova, o un pezzo non ancora pronto.
        """
        if self._index is not None and self._index.entry(pkg_id) is not None:
            return True
        return pkg_id in self._listed_register()

    def _listed_register(self) -> set[str]:
        path = self.root / "listed.json"
        if path.is_file():
            return {str(x) for x in json.loads(path.read_text())}
        # Il registro di quando c'erano pezzi a pagamento: le sue chiavi sono gli stessi id.
        old = self.root / "paid.json"
        return set(json.loads(old.read_text())) if old.is_file() else set()

    def count_download(self, pkg_id: str, version: str) -> None:
        self._stats.count(pkg_id, version)

    def stats(self, days: int = 30) -> list[dict[str, Any]]:
        return self._stats.rows(days)

    # ── scrittura (solo amministrazione) ─────────────────────────────────

    def put_package(self, pkg_id: str, version: str, data: bytes) -> bool:
        """Carica un pacchetto. ``True`` se è nuovo, ``False`` se c'era già identico."""
        if not ID_RE.match(pkg_id) or not VERSION_RE.match(version):
            raise RefusedError("bad_name", "bad id or version")
        if len(data) > MAX_PACKAGE_BYTES:
            raise RefusedError("too_big", "the package is larger than 2 MB", 413)
        if not data.startswith(b"PK\x03\x04"):
            raise RefusedError("not_a_package", "a .jenny is a zip")
        path = self.root / "p" / pkg_id / f"{version}.jenny"
        with self._lock:
            if path.is_file():
                if path.read_bytes() == data:
                    return False
                raise RefusedError("version_taken",
                              f"{pkg_id} {version} exists with other bytes: raise the version", 409)
            _atomic_write(path, data)
        return True

    def put_cover(self, name: str, data: bytes) -> bool:
        m = COVER_RE.match(name)
        if not m:
            raise RefusedError("bad_name", "a cover is <sha256>.<svg|png|webp|jpg>")
        if len(data) > MAX_COVER_BYTES:
            raise RefusedError("too_big", "the cover is larger than 200 KB", 413)
        if hashlib.sha256(data).hexdigest() != m.group(1):
            raise RefusedError("bad_hash", "the cover's bytes do not match its name")
        path = self.root / "c" / name
        with self._lock:
            if path.is_file():
                return False
            _atomic_write(path, data)
        return True

    def put_index(self, body: bytes, signature: bytes) -> int:
        """Mette in vetrina un indice nuovo, dopo averlo verificato tutto. Torna il serial."""
        if len(body) > MAX_INDEX_BYTES:
            raise RefusedError("too_big", "the index is too large", 413)
        try:
            data = json.loads(body)
        except ValueError as exc:
            raise RefusedError("bad_index", "the index is not JSON") from exc
        if not isinstance(data, dict) or data.get("format") != INDEX_FORMAT:
            raise RefusedError("bad_index", f"index format must be {INDEX_FORMAT}")
        key = data.get("key")
        if not isinstance(key, str) or key not in self.accepted_keys or not KEY_NAME_RE.match(key):
            raise RefusedError("bad_key", f"key {key!r} is not accepted here", 403)
        if not self._verify(key, body, signature):
            raise RefusedError("bad_signature", "the signature does not verify", 403)
        serial = data.get("serial")
        if not isinstance(serial, int) or isinstance(serial, bool) or serial < 1:
            raise RefusedError("bad_index", "serial must be a positive integer")
        with self._lock:
            current = self._index.serial if self._index is not None else 0
            if serial <= current:
                raise RefusedError("old_serial", f"serial {serial} is not above {current}", 409)
            self._check_files(data)
            _atomic_write(self.root / "index" / f"{serial}.json", body)
            _atomic_write(self.root / "index" / f"{serial}.json.sig", signature)
            listed = self._listed_register() | {e["id"] for e in data.get("packages") or []}
            _atomic_write(self.root / "listed.json",
                          json.dumps(sorted(listed), indent=2).encode("utf-8"))
            _atomic_write(self.root / "current", f"{serial}\n".encode("ascii"))
            self._index = Index(serial, body, signature, data)
        return serial

    def _verify(self, key: str, body: bytes, signature: bytes) -> bool:
        path = self.keys_dir / f"{key}.pub.pem"
        if not path.is_file():
            return False
        public = serialization.load_pem_public_key(path.read_bytes())
        if not isinstance(public, ec.EllipticCurvePublicKey):
            return False
        try:
            public.verify(signature, body, ec.ECDSA(hashes.SHA256()))
        except InvalidSignature:
            return False
        return True

    def _check_files(self, data: dict[str, Any]) -> None:
        packages = data.get("packages")
        if not isinstance(packages, list):
            raise RefusedError("bad_index", "packages must be a list")
        seen: set[str] = set()
        for entry in packages:
            pkg_id, version = entry.get("id"), entry.get("version")
            if not isinstance(pkg_id, str) or not isinstance(version, str) or pkg_id in seen:
                raise RefusedError("bad_index", f"bad or repeated entry {pkg_id!r}")
            seen.add(pkg_id)
            if entry.get("url") != f"p/{pkg_id}/{version}.jenny":
                raise RefusedError("bad_index", f"{pkg_id}: url must be p/<id>/<version>.jenny")
            path = self.package_path(pkg_id, version)
            if path is None:
                raise RefusedError("missing_file", f"{pkg_id} {version} is not uploaded", 409)
            raw = path.read_bytes()
            if len(raw) != entry.get("size") or hashlib.sha256(raw).hexdigest() != entry.get("sha256"):
                raise RefusedError("bad_hash", f"{pkg_id} {version}: size or sha256 do not match", 409)
            for what in ("cover", "icon"):
                ref = entry.get(what)
                if ref is not None:
                    name = str(ref.get("url", "")).removeprefix("c/")
                    if self.cover_path(name) is None:
                        raise RefusedError("missing_file", f"{pkg_id}: {what} {name} is not uploaded", 409)


class _Stats:
    """Contatori di scaricamenti per pezzo, versione e giorno. Niente IP, niente telefono."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS downloads (day TEXT NOT NULL, id TEXT NOT NULL,"
                       " version TEXT NOT NULL, n INTEGER NOT NULL,"
                       " PRIMARY KEY (day, id, version))")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=5)

    def count(self, pkg_id: str, version: str) -> None:
        day = datetime.now(UTC).date().isoformat()
        with self._lock, closing(self._connect()) as db, db:
            db.execute("INSERT INTO downloads (day, id, version, n) VALUES (?, ?, ?, 1)"
                       " ON CONFLICT (day, id, version) DO UPDATE SET n = n + 1",
                       (day, pkg_id, version))

    def rows(self, days: int) -> list[dict[str, Any]]:
        with closing(self._connect()) as db:
            cur = db.execute("SELECT day, id, version, n FROM downloads"
                             " WHERE day >= date('now', ?) ORDER BY day DESC, id",
                             (f"-{int(days)} days",))
            return [{"day": d, "id": i, "version": v, "n": n} for d, i, v, n in cur.fetchall()]
