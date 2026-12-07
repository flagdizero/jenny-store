"""L'indice: cosa c'è nella bottega, firmato, e il registro di quello già pubblicato.

``state/published-<chiave>.json`` sta nel repo e ricorda, per ogni pezzo, l'hash di
ogni versione pubblicata e l'ultimo ``serial``: uno per chiave, perché la chiave dice
anche dove si pubblica (``test`` in ``dist/`` per le prove, la vera in ``site/``), e le prove non
devono consumare i numeri dell'indice vero. Da lì vengono le due regole che il
telefono dà per scontate:

- **una versione non cambia mai**: rifare la ``1.1`` con byte diversi è un errore,
  si alza la versione;
- **il ``serial`` sale sempre**: il telefono rifiuta un indice più vecchio di quello
  che ha già visto, così nessuno può rimettergli in vetrina un pezzo ritirato.

Ogni pezzo è gratis (deciso il 07/12/2026): l'indice non porta né prezzo né «a pagamento».

Ogni pezzo firmato con una chiave vera dice anche **da quale codice viene**: ``source``,
il repo pubblico, il commit e la cartella. Il registro lo fissa la prima volta che una
versione esce (``sources``), e da lì non cambia, come i byte: ``bottega verify`` (la CI di
GitHub, o chiunque) ricostruisce il pacchetto a quel commit e confronta.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tools.bottega.build import COVER_TYPES, Built

INDEX_FORMAT = 1


def cover_name(built: Built) -> tuple[str, bytes] | None:
    """``(c/<sha>.<ext>, byte)`` della copertina, nominata per hash."""
    return _image_name(built, built.cover, "cover")


def icon_name(built: Built) -> tuple[str, bytes] | None:
    """``(c/<sha>.<ext>, byte)`` dell'icona quadrata, se il pezzo ne ha una.

    Sta accanto alle copertine (stessa cartella ``c/``, stesso tetto): un telefono
    che non la conosce la ignora e ritaglia la copertina come prima.
    """
    return _image_name(built, built.icon, "icon")


def _image_name(built: Built, image: tuple[str, bytes] | None, what: str) -> tuple[str, bytes] | None:
    import hashlib

    if image is None:
        return None
    name, data = image
    ext = Path(name).suffix.lower()
    if ext not in COVER_TYPES:
        raise SystemExit(f"{built.id}: {what} {name} is not one of {sorted(COVER_TYPES)}")
    return f"c/{hashlib.sha256(data).hexdigest()}{ext}", data


REPO_URL = "https://github.com/flagdizero/jenny-store"


def source_path(built: Built, repo: Path) -> str:
    """La cartella del pezzo nel repo (``catalog/<id>`` o ``catalog/<pezzo>/parts/<id>``)."""
    return built.folder.resolve().relative_to(repo.resolve()).as_posix()


def entry(built: Built, source: dict[str, str] | None = None) -> dict[str, Any]:
    min_jenny = built.meta.get("minJenny")
    out: dict[str, Any] = {
        "id": built.id,
        "kind": built.kind,
        "version": built.version,
        "url": f"p/{built.id}/{built.version}.jenny",
        "size": len(built.data),
        "sha256": built.sha256,
        "meta": built.meta,
        "outline": built.outline,
        "minJenny": min_jenny if isinstance(min_jenny, int) and min_jenny > 0 else 0,
        "hasCode": built.has_code,
        "cover": _ref(cover_name(built)),
    }
    icon = _ref(icon_name(built))
    if icon is not None:
        out["icon"] = icon
    if source is not None:
        out["source"] = source
    return out


def _ref(image: tuple[str, bytes] | None) -> dict[str, Any] | None:
    import hashlib

    if image is None:
        return None
    url, data = image
    return {"url": url, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}


def state_path(repo: Path, key: str) -> Path:
    return repo / "state" / f"published-{key}.json"


def load_state(repo: Path, key: str) -> dict[str, Any]:
    path = state_path(repo, key)
    if not path.is_file():
        return {"serial": 0, "versions": {}, "sources": {}, "retired": [], "featured": []}
    state = json.loads(path.read_text(encoding="utf-8"))
    state.setdefault("retired", [])
    state.setdefault("featured", [])
    state.setdefault("sources", {})
    return state


def save_state(repo: Path, key: str, state: dict[str, Any]) -> None:
    path = state_path(repo, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                    encoding="utf-8")


def immutability_problems(state: dict[str, Any], pieces: list[Built]) -> list[str]:
    """Le versioni già pubblicate che oggi uscirebbero con byte diversi."""
    problems = []
    for b in pieces:
        known = state["versions"].get(b.id, {}).get(b.version)
        if known is not None and known != b.sha256:
            problems.append(f"{b.id} {b.version} was published with other bytes: "
                            "raise its version")
    return problems


def record_sources(state: dict[str, Any], pieces: list[Built], *, commit: str,
                   repo: Path) -> None:
    """Il codice di ogni versione: fissato la prima volta che la versione esce, poi mai più.

    Una versione già nel registro ma senza ``sources`` (uscita prima che l'indice lo
    dicesse) prende il commit di adesso: ``immutability_problems`` ha appena provato che
    questo codice dà gli stessi byte di allora.
    """
    for b in pieces:
        state["sources"].setdefault(b.id, {}).setdefault(
            b.version, {"repo": REPO_URL, "commit": commit, "path": source_path(b, repo)})


def make_index(state: dict[str, Any], pieces: list[Built], *, key: str, serial: int,
               now: datetime | None = None) -> bytes:
    published = (now or datetime.now(UTC)).replace(microsecond=0)
    retired = state.get("retired") or []
    retired_ids = {r["id"] for r in retired if isinstance(r, dict)}
    index = {
        "format": INDEX_FORMAT,
        "serial": serial,
        "published": published.isoformat().replace("+00:00", "Z"),
        "key": key,
        "packages": [entry(b, (state.get("sources") or {}).get(b.id, {}).get(b.version))
                     for b in pieces if b.id not in retired_ids],
        "featured": [f for f in state.get("featured") or [] if f in {b.id for b in pieces}],
        "retired": retired,
    }
    return (json.dumps(index, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
