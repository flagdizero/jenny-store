"""``python -m store_server``: le due app, ciascuna sulla sua porta, nello stesso processo."""

from __future__ import annotations

import asyncio
import logging

import uvicorn

from store_server.app import create_admin_app, create_public_app
from store_server.config import load_settings
from store_server.storage import Store


async def _serve() -> None:
    settings = load_settings()
    store = Store(settings.data_dir, settings.keys_dir, settings.accepted_keys)
    logging.getLogger("store").info("serving index %s",
                                    store.index.serial if store.index else "none")
    servers = [
        uvicorn.Server(uvicorn.Config(create_public_app(store, settings), host="0.0.0.0",  # noqa: S104 — nel container; fuori la porta è solo su 127.0.0.1
                                      port=settings.public_port, access_log=False,
                                      proxy_headers=False, server_header=False)),
        uvicorn.Server(uvicorn.Config(create_admin_app(store, settings), host="0.0.0.0",  # noqa: S104 — fuori la porta è solo sull'indirizzo Tailscale
                                      port=settings.admin_port, access_log=False,
                                      server_header=False)),
    ]
    await asyncio.gather(*(s.serve() for s in servers))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    asyncio.run(_serve())


if __name__ == "__main__":
    main()
