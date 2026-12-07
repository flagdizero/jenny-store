"""I controlli prima di pubblicare, oltre a quelli che il formato già fa.

Il formato (``read_files`` di Jenny) boccia da solo: un file in più, un percorso
storto, un tetto superato, un ``package.json`` sbagliato. Qui si aggiunge quello
che il formato non sa:

- errore: un host chiamato dal codice che il pezzo non dichiara in ``hosts``;
- errore: un indirizzo e-mail o un numero di telefono nei file (il repo è pubblico, e i
  pezzi finiscono sui telefoni di altri);
- avviso: testo per Jenny (``SKILL.md``, ``AGENT.md``, ``references/``) che sembra
  italiano — Jenny imita la lingua di quel che legge;
- avviso: una skill senza ``bench/``, cioè mai provata;
- per un'**app**, gli stessi controlli che Jenny fa a una bozza (tool ``app``): il
  manifest letto da ``jenny.apps.manifest.load_app(strict=True)``, «tiene stato ⇒ ha
  dei componenti», e i tre fallimenti silenziosi dello schermo (``<form>``, ``alert``,
  ``fetch`` diretto alle azioni).
"""

from __future__ import annotations

import json
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from tools.bottega import jenny
from tools.bottega.build import Built, build_one, source_files

_URL_HOST_RE = re.compile(rb"https?://([a-z0-9.-]+\.[a-z]{2,})", re.IGNORECASE)
_EMAIL_RE = re.compile(rb"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE_RE = re.compile(rb"(?<![\w.])\+\d{2}[\s\d]{8,14}\d")
_CODE_SUFFIXES = (".py", ".js", ".html", ".mjs")
# Indirizzi che compaiono in un file senza che il codice li chiami.
_HARMLESS_HOSTS = frozenset({"www.w3.org", "example.com", "example.org", "jenny.local"})
_FOR_JENNY = re.compile(r"\A(SKILL\.md|AGENT\.md|references/.+\.md)\Z")


@dataclass
class Report:
    id: str
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _hosts_used(files: dict[str, bytes]) -> set[str]:
    hosts: set[str] = set()
    for rel, data in files.items():
        if rel.startswith("payload/") and rel.endswith(_CODE_SUFFIXES):
            hosts |= {m.decode("ascii").lower() for m in _URL_HOST_RE.findall(data)}
    return hosts - _HARMLESS_HOSTS


def _italian(folder: Path, files: dict[str, bytes]) -> list[str]:
    looks_italian = jenny.english_check()
    if looks_italian is None:
        return ["the English check is not available in JENNY_SRC"]
    texts: list[tuple[str, str]] = []
    for rel, data in files.items():
        if rel.startswith("payload/") and _FOR_JENNY.match(rel.removeprefix("payload/")):
            texts.append((rel, data.decode("utf-8", "replace")))
    hits = []
    for rel, text in texts:
        for number, line in enumerate(text.splitlines(), 1):
            if looks_italian(line):
                hits.append(f"{rel}:{number} looks Italian: {line.strip()[:80]}")
    return hits[:5]


def check(folder: Path) -> tuple[Report, Built | None]:
    report = Report(id=folder.name)
    try:
        built = build_one(folder)
    except SystemExit as exc:
        report.errors.append(str(exc))
        return report, None
    files = source_files(folder)
    declared = set(built.meta.get("hosts") or [])
    for host in sorted(_hosts_used(files) - declared):
        report.errors.append(f"the code calls {host}, which hosts does not declare")
    for rel, data in files.items():
        for pattern, what in ((_EMAIL_RE, "an e-mail address"), (_PHONE_RE, "a phone number")):
            m = pattern.search(data)
            if m:
                report.errors.append(f"{rel} contains {what}: {m.group(0)[:40]!r}")
    report.warnings += _italian(folder, files)
    if built.kind == "skill" and not (folder / "bench").is_dir():
        report.warnings.append("no bench/: this piece was never tried on a bench")
    written = json.loads((folder / "package.json").read_text(encoding="utf-8"))
    for gone in ("price", "paid"):
        if gone in written:
            report.errors.append(f'"{gone}": every piece of the shop is free, drop it')
    # ``languages`` fa chiedere alla Bottega «in che lingua lo segui?»: ha senso solo se
    # il pezzo porta un set di dati per ogni lingua (``data/lang/<codice>/``). Senza, la
    # domanda non cambia niente: l'app parla già la lingua dell'utente.
    for entry in built.meta.get("languages") or []:
        code = entry.get("code") if isinstance(entry, dict) else None
        if code and not any(rel.startswith(f"data/lang/{code}/") for rel in built.payload):
            report.errors.append(
                f"languages lists {code!r} but there is no data/lang/{code}/: drop "
                "languages unless the piece ships a data set per language")
    if built.kind == "app":
        report.errors += app_problems(built)
    return report, built


def app_problems(built: Built) -> list[str]:
    """Cosa direbbe il tool ``app`` di Jenny a questa app, se fosse una sua bozza."""
    manifest_mod = jenny.module("jenny.apps.manifest")
    app_tool = jenny.module("jenny.agent.tools.app_tool")
    out: list[str] = []
    slug = built.id.split(".", 1)[1]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / slug
        for rel, data in built.payload.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        app = manifest_mod.load_app(root, strict=True)
    if app.broken or app.manifest is None:
        return [f"app.json: {app.error}"]
    m = app.manifest
    # Stessa regola di ``AppTool`` (``jenny/agent/tools/app_tool.py``, «stateful … section»):
    # sta dentro un suo metodo e non si può importare da sola.
    stateful = m.state is not None or any(f.changes_data for f in m.functions)
    if stateful and m.section is None:
        out.append("this app keeps state (a `state`, or a function that writes), so it "
                   "must declare `components`: the slips it shows next to its icon on a board")
    if m.has_python and "run.py" not in built.payload:
        out.append("app.json declares Python functions but there is no run.py")
    for rel, data in sorted(built.payload.items()):
        if rel.startswith("app/") and rel.endswith((".html", ".htm", ".js")):
            problem = app_tool._silent_screen_failure(data.decode("utf-8", "replace"))
            if problem:
                out.append(f"{rel}: {problem}")
    return out
