"""Dai sorgenti in ``catalog/<id>/`` ai ``.jenny``, sempre con gli stessi byte.

Un pezzo è una cartella: ``package.json``, ``payload/``, ``listing/``. ``bench/`` non
entra mai nel pacchetto.

Lo zip lo scrive ``write_zip`` di Jenny (file in ordine, date fisse): rifare la build
senza cambiare niente dà gli stessi byte, ed è questo che rende immutabile una versione.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.bottega import jenny

COVER_TYPES = {".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp",
               ".jpg": "image/jpeg"}


@dataclass
class Built:
    id: str
    kind: str
    version: str
    meta: dict[str, Any]
    data: bytes
    has_code: bool
    cover: tuple[str, bytes] | None  # (nome, byte)
    icon: tuple[str, bytes] | None  # l'icona quadrata (``listing/icon.*``), se c'è
    folder: Path
    outline: dict[str, Any]  # ``jenny.store.package.outline``: quel che la vetrina vede
    payload: dict[str, bytes]  # i file che si installano, per i controlli di check.py

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.data).hexdigest()


PARTS = "parts"


def parent_of(folder: Path) -> str | None:
    """L'id del pezzo che porta *folder*, se *folder* sta nel suo ``parts/``."""
    return folder.parent.parent.name if folder.parent.name == PARTS else None


def parts_of(folder: Path) -> list[Path]:
    root = folder / PARTS
    if not root.is_dir():
        return []
    return sorted(p for p in root.iterdir() if p.is_dir() and (p / "package.json").is_file())


def _linked_meta(folder: Path) -> bytes:
    """``package.json`` con i legami scritti dalla cartella, non a mano.

    Una parte (``<pezzo>/parts/<id>/``) prende ``part_of`` dal pezzo che la porta;
    un pezzo con ``parts/`` prende ``includes`` dalle sue parti. Se il file li scrive
    già, devono dire la stessa cosa (l'ordine di ``includes`` scritto a mano resta: è
    l'ordine in cui le parti entrano).
    """
    raw = (folder / "package.json").read_bytes()
    meta = json.loads(raw)
    changed = False
    parent = parent_of(folder)
    if parent is not None:
        if meta.get("part_of", parent) != parent:
            raise SystemExit(f"{folder.name}: part_of says {meta['part_of']!r}, "
                             f"but it sits in {parent}/parts/")
        if "part_of" not in meta:
            meta["part_of"] = parent
            changed = True
    parts = [p.name for p in parts_of(folder)]
    if parts:
        written = meta.get("includes")
        if written is None:
            meta["includes"] = parts
            changed = True
        elif sorted(written) != parts:
            raise SystemExit(f"{folder.name}: includes {written} but parts/ holds {parts}")
    return json.dumps(meta, ensure_ascii=False).encode("utf-8") if changed else raw


def source_files(folder: Path) -> dict[str, bytes]:
    files: dict[str, bytes] = {"package.json": _linked_meta(folder)}
    for sub in ("payload", "listing"):
        root = folder / sub
        if root.is_dir():
            for path in sorted(root.rglob("*")):
                if (path.is_file() and not path.name.startswith(".")
                        and "__pycache__" not in path.parts):
                    files[f"{sub}/{path.relative_to(root).as_posix()}"] = path.read_bytes()
    return files


def build_one(folder: Path) -> Built:
    pkg = jenny.package()
    try:
        package = pkg.read_files(source_files(folder))
    except pkg.PackageError as exc:
        raise SystemExit(f"{folder.name}: {exc.code}: {exc}") from None
    if package.id != folder.name:
        raise SystemExit(f"{folder.name}: package.json says {package.id}")
    return Built(id=package.id, kind=package.kind, version=package.version,
                 meta=package.meta, data=pkg.write_zip(package), has_code=package.has_code,
                 cover=package.cover, icon=package.icon_image, folder=folder, outline=pkg.outline(package),
                 payload=dict(package.payload))


def pieces(catalog: Path) -> list[Path]:
    """Ogni pezzo: quelli in ``catalog/``, e le parti dentro ``<pezzo>/parts/``."""
    out = []
    for folder in sorted(p for p in catalog.iterdir() if p.is_dir() and (p / "package.json").is_file()):
        out.append(folder)
        out.extend(parts_of(folder))
    return out


def build_all(catalog: Path) -> list[Built]:
    return [build_one(folder) for folder in pieces(catalog)]
