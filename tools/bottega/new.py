"""``bottega new``: lo scheletro di un pezzo, già valido, da riempire.

``bottega new jenny.piante --kind app`` crea ``catalog/jenny.piante/`` con:

- ``package.json`` già compilato (titolo e riassunto da cambiare, in it ed en);
- ``listing/cover.svg``, una copertina provvisoria coi colori del tipo;
- un payload minimo che passa ``bottega check``: per un'app uno schermo con il Jenny Kit e
  ``AGENT.md``; per una skill ``SKILL.md``.

Con ``--from <cartella>`` prende i file di un'app o di una skill già fatta (per esempio
copiata dal telefono): mai ``data/``, salvo le collezioni elencate con ``--seed``, che
diventano dati di partenza. Con ``--part-of <id>`` il pezzo nasce dentro
``catalog/<id>/parts/``. Con ``--notebook`` un'app vive nei quaderni.

Non sovrascrive mai una cartella che c'è già.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

ID_RE = re.compile(r"\A[a-z0-9]+(?:-[a-z0-9]+)*\.[a-z0-9]+(?:-[a-z0-9]+)*\Z")
_COLORS = {"app": ("#2a6f68", "#7ed6c8"), "skill": ("#3b2f6b", "#b9a7ff")}
# Cosa si prende da una cartella esistente, per tipo (il resto non entra nel pacchetto).
_TAKE = {"app": ("app.json", "AGENT.md", "run.py", "app", "lib"),
         "skill": ("SKILL.md", "references", "scripts")}


def _title(name: str) -> str:
    return name.replace("-", " ").capitalize()


def _cover(kind: str, title: str) -> str:
    dark, light = _COLORS[kind]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 400">'
            f'<rect width="640" height="400" fill="{dark}"/>'
            f'<circle cx="520" cy="90" r="150" fill="{light}" opacity=".25"/>'
            f'<rect x="60" y="250" width="360" height="22" rx="11" fill="{light}" opacity=".8"/>'
            f'<rect x="60" y="290" width="240" height="22" rx="11" fill="{light}" opacity=".5"/>'
            f'<!-- {title}: copertina provvisoria, da sostituire -->'
            f'</svg>\n')


def _package(pkg_id: str, kind: str, title: str) -> dict:
    return {
        "id": pkg_id, "kind": kind, "version": "1.0",
        "title": {"it": title, "en": title},
        "summary": {"it": "Da scrivere: una riga su cosa fa.",
                    "en": "To write: one line on what it does."},
    }


_SCREEN = """<!DOCTYPE html>
<html lang="it">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <link rel="stylesheet" href="/html-mobile/assets/apps/jenny-kit.css">
  <script src="/html-mobile/assets/apps/jenny-sdk.js"></script>
</head>
<body>
  <main id="app"><div class="empty">{title}</div></main>
  <script>
    // Lo schermo parla solo con jenny.action(...): v. docs/jenny-app/04-schermo.md
  </script>
</body>
</html>
"""

_AGENT = """# {title}

What this app is for, in two lines. What the user prefers (thresholds, habits) and how
the data are kept. Do not repeat the actions: Jenny already sees them.
"""

_SKILL = """---
name: {name}
description: >
  One sentence on when Jenny uses this skill. Write it in English.
---

# {title}

What Jenny does, step by step, in English.
"""


def create(catalog: Path, pkg_id: str, kind: str, *, source: Path | None = None,
           seeds: tuple[str, ...] = (), part_of: str | None = None,
           notebook: bool = False) -> Path:
    if not ID_RE.match(pkg_id):
        raise SystemExit(f"{pkg_id!r}: an id is author.name, lowercase with hyphens")
    if kind not in _COLORS:
        raise SystemExit(f"--kind is app or skill, not {kind!r}")
    if part_of:
        if not (catalog / part_of / "package.json").is_file():
            raise SystemExit(f"--part-of {part_of}: no such piece in catalog/")
        folder = catalog / part_of / "parts" / pkg_id
    else:
        folder = catalog / pkg_id
    if folder.exists():
        raise SystemExit(f"{folder} already exists: nothing written")
    name = pkg_id.split(".", 1)[1]
    title = _title(name)
    payload = folder / "payload"
    payload.mkdir(parents=True)
    (folder / "listing").mkdir()
    (folder / "listing" / "cover.svg").write_text(_cover(kind, title), encoding="utf-8")
    meta = _package(pkg_id, kind, title)

    if source is not None:
        for entry in _TAKE[kind]:
            src = source / entry
            if src.is_dir():
                shutil.copytree(src, payload / entry,
                                ignore=shutil.ignore_patterns(".*", "__pycache__"))
            elif src.is_file():
                shutil.copy2(src, payload / entry)
        for seed in seeds:
            src = source / "data" / f"{seed}.jsonl"
            if not src.is_file():
                raise SystemExit(f"--seed {seed}: {src} not found")
            (payload / "data").mkdir(exist_ok=True)
            shutil.copy2(src, payload / "data" / src.name)
        manifest = payload / "app.json"
        if kind == "app" and manifest.is_file():
            app = json.loads(manifest.read_text(encoding="utf-8"))
            title = str(app.get("name") or title)
            meta["title"] = {"it": title, "en": title}
            if app.get("description"):
                meta["summary"]["en"] = str(app["description"])[:160]
    elif kind == "app":
        app = {"format": 3, "name": title,
               "description": "To write: what the app does, in one line.", "icon": "ti-apps"}
        if notebook:
            app["lives"] = "notebook"
        (payload / "app.json").write_text(json.dumps(app, indent=2) + "\n", encoding="utf-8")
        (payload / "AGENT.md").write_text(_AGENT.format(title=title), encoding="utf-8")
        (payload / "app").mkdir()
        (payload / "app" / "index.html").write_text(_SCREEN.format(title=title),
                                                    encoding="utf-8")
    else:
        (payload / "SKILL.md").write_text(_SKILL.format(name=name, title=title),
                                          encoding="utf-8")
    (folder / "package.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return folder
