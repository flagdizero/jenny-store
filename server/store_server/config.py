"""La configurazione: variabili d'ambiente per il non segreto, file-secret per il resto.

- ``STORE_DATA_DIR`` (``/data``): il volume con pacchetti, copertine, indici, contatori;
- ``STORE_KEYS_DIR`` (``/app/keys``): le chiavi **pubbliche** ammesse, ``<nome>.pub.pem``;
- ``STORE_ACCEPTED_KEYS``: i nomi delle chiavi che firmano un indice valido qui. In
  produzione la chiave principale e la riserva, **mai** ``test``;
- ``STORE_SECRETS_DIR`` (``/run/secrets``): ``admin_token`` (obbligatorio);
- ``STORE_PUBLIC_PORT`` (8000), ``STORE_ADMIN_PORT`` (8001), ``STORE_RATE_PER_MINUTE`` (120).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    keys_dir: Path
    accepted_keys: tuple[str, ...]
    admin_token: str
    public_port: int = 8000
    admin_port: int = 8001
    rate_per_minute: int = 120


def _secret(folder: Path, name: str) -> str:
    path = folder / name
    return path.read_text(encoding="utf-8").strip() if path.is_file() else ""


def load_settings() -> Settings:
    secrets = Path(os.environ.get("STORE_SECRETS_DIR", "/run/secrets"))
    accepted = tuple(k.strip() for k in os.environ.get("STORE_ACCEPTED_KEYS", "").split(",")
                     if k.strip())
    if not accepted:
        raise SystemExit("STORE_ACCEPTED_KEYS is empty: no index could ever be accepted")
    admin_token = _secret(secrets, "admin_token")
    if len(admin_token) < 32:
        raise SystemExit("the admin_token secret is missing or shorter than 32 characters")
    return Settings(
        data_dir=Path(os.environ.get("STORE_DATA_DIR", "/data")),
        keys_dir=Path(os.environ.get("STORE_KEYS_DIR", "/app/keys")),
        accepted_keys=accepted,
        admin_token=admin_token,
        public_port=int(os.environ.get("STORE_PUBLIC_PORT", "8000")),
        admin_port=int(os.environ.get("STORE_ADMIN_PORT", "8001")),
        rate_per_minute=int(os.environ.get("STORE_RATE_PER_MINUTE", "120")),
    )
