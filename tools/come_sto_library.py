"""La biblioteca di «Come sto»: il controllo che la accetta e l'innesto nel pezzo.

La biblioteca (ricerca e pagine) la scrive un'altra sessione seguendo un contratto
(cartelle, frontmatter, sezioni per tipo, regole); questo file è quel contratto in codice.

    python -m tools.come_sto_library check <cartella>
    python -m tools.come_sto_library install <cartella>

``check`` stampa, pagina per pagina, ciò che non va. ``install`` rifiuta se c'è anche un solo
errore; altrimenti sostituisce ``references/library/`` della skill ``jenny.prima-porta`` con
la cartella, genera ``INDEX.md`` (la mappa) e ``WORDS.md`` (le frasi, da cercare con grep) e
controlla che il pezzo stia nel tetto dei file.

Ogni rimando, nel ``see:`` e nel testo, è un percorso intero a partire dalla cartella della
skill (``references/library/tools/safety-plan.md``, ``references/method/crisis.md``): una forma
sola, che un modello piccolo copia così com'è, senza calcolare ``../`` né aggiungere ``.md``.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PART = REPO / "catalog" / "jenny.come-sto" / "parts" / "jenny.prima-porta"
LIBRARY = PART / "payload" / "references" / "library"

# La prima cartella dice il tipo; due cartelle hanno un livello in più, con nomi fissi.
KIND_OF = {
    "crisis": "crisis", "symptoms": "symptom", "labels": "label", "conditions": "condition",
    "life": "situation", "services": "services", "practical": "practical", "tools": "tool",
}
SUBFOLDERS = {
    "conditions": {"mood", "anxiety", "obsessive", "trauma", "dissociation", "eating", "sleep",
                   "neurodevelopment", "substances", "behaviours", "personality", "psychosis",
                   "perinatal", "body-and-mind"},
    "life": {"relationships", "sex", "family", "grief", "money", "health", "work", "transitions",
             "social", "meaning", "digital", "law", "helping-someone", "world"},
}
# Le sezioni di ogni tipo, in ordine; quelle che finiscono con * si possono lasciare fuori.
SECTIONS = {
    "condition": ["What it is", "How people say it", "Not to confuse / myths",
                  "Questions that open it up", "Meanwhile", "When to see someone, and who",
                  "Red flags*", "Sources"],
    "label": ["What it is", "How people say it", "True / not true",
              "Questions that open it up", "Meanwhile*", "When to see someone, and who",
              "Red flags*", "Sources"],
    "situation": ["What usually happens", "How you are", "First questions", "Practical*",
                  "When to see someone, and who", "Red flags*", "Sources"],
    "crisis": ["What it is", "How people say it", "Myths*", "What raises the danger*",
               "Meanwhile", "When to see someone, and who", "Sources"],
}
SECTIONS["symptom"] = SECTIONS["condition"]
FREE_KINDS = {"services", "practical", "tool"}

MIN_BYTES, MAX_BYTES = 600, 3500
MIN_WORDS, MAX_WORDS = 3, 15
_NAME_RE = re.compile(r"\A[a-z0-9]+(?:-[a-z0-9]+)*\Z")
_MAX_NAME = 48
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
# Più largo di quello della bottega: qui un numero da chiamare non ci va in nessuna forma.
_PHONE_RE = re.compile(r"(?<![\w.])(?:\+\d{2}[\s\d]{6,14}\d|\b\d{3}[\s.-]?\d{3,4}[\s.-]?\d{3,4}\b)")
_URL_RE = re.compile(r"https?://|www\.", re.IGNORECASE)
LINK_PREFIX = "references/library/"
METHOD_FILES = {"references/method/crisis.md", "references/method/referral.md"}
GENERATED = {"INDEX.md", "WORDS.md"}
_RELATIVE_RE = re.compile(r"(?:\.\./)+[\w/-]+\.md")
_LINK_RE = re.compile(r"`(references/[a-z0-9/-]+\.md)`")
_BARE_ID_RE = re.compile(r"`([a-z-]+/[a-z0-9/-]+)`")
_ITALIC_RE = re.compile(r"\*[^*\n]+\*")


@dataclass
class Page:
    rel: str            # «conditions/sleep/insomnia.md»
    kind: str
    title: str
    words: str
    see: list[str] = field(default_factory=list)


def _id(rel: str) -> str:
    return rel.removesuffix(".md")


def _frontmatter(text: str) -> tuple[dict[str, str], str] | None:
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---\n", 4)
    if end < 0:
        return None
    meta: dict[str, str] = {}
    for line in text[4:end].splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            return None
        meta[key.strip()] = value.strip()
    return meta, text[end + 5:]


def _place(rel: str) -> tuple[str | None, str | None]:
    """Il tipo che la cartella vuole, o l'errore del percorso."""
    parts = rel.split("/")
    top = parts[0]
    if top not in KIND_OF:
        return None, f"unknown folder {top!r}"
    depth = 3 if top in SUBFOLDERS else 2
    if len(parts) != depth:
        where = f"{top}/<{'family' if top == 'conditions' else 'area'}>/" if depth == 3 else f"{top}/"
        return None, f"pages go directly in {where}"
    if depth == 3 and parts[1] not in SUBFOLDERS[top]:
        return None, f"unknown {top} folder {parts[1]!r}"
    name = parts[-1].removesuffix(".md")
    if not parts[-1].endswith(".md") or not _NAME_RE.match(name) or len(name) > _MAX_NAME:
        return None, "file name must be lowercase-with-dashes.md, at most 48 characters"
    return KIND_OF[top], None


def _sections(kind: str, body: str) -> list[str]:
    if kind in FREE_KINDS:
        heads = re.findall(r"^## (.+?)\s*$", body, re.M)
        return [] if heads and heads[-1] == "Sources" else ["the last section must be ## Sources"]
    heads = re.findall(r"^## (.+?)\s*$", body, re.M)
    wanted = SECTIONS[kind]
    problems = []
    i = 0
    for want in wanted:
        name, optional = want.rstrip("*"), want.endswith("*")
        if i < len(heads) and heads[i] == name:
            i += 1
        elif not optional:
            problems.append(f"missing or out of order: ## {name}")
    if i < len(heads):
        problems.append(f"unexpected section: ## {heads[i]}")
    return problems


def _looks_italian():
    try:
        from tools.bottega import jenny
        return jenny.english_check()
    except SystemExit:
        return None


def check(root: Path) -> tuple[list[Page], list[str]]:
    """Le pagine lette e gli errori, ognuno con il suo percorso."""
    root = Path(root)
    pages: list[Page] = []
    errors: list[str] = []
    links: list[tuple[str, str]] = []
    italian = _looks_italian()
    if italian is None:
        errors.append("(setup) the English check of Jenny is not available: set JENNY_SRC")
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_dir():
            continue
        if rel in GENERATED:
            errors.append(f"{rel}: do not deliver it, the script writes it")
            continue
        kind, where = _place(rel)
        if where:
            errors.append(f"{rel}: {where}")
            continue
        raw = path.read_bytes()
        if not MIN_BYTES <= len(raw) <= MAX_BYTES:
            errors.append(f"{rel}: {len(raw)} bytes, must be {MIN_BYTES}-{MAX_BYTES}")
        text = raw.decode("utf-8", "replace")
        parsed = _frontmatter(text)
        if parsed is None:
            errors.append(f"{rel}: no frontmatter (--- kind/words/see ---) at the top")
            continue
        meta, body = parsed
        problems = []
        if meta.get("kind") != kind:
            problems.append(f"kind must be {kind!r} in this folder")
        extra = set(meta) - {"kind", "words", "see"}
        if extra:
            problems.append(f"unknown frontmatter keys: {', '.join(sorted(extra))}")
        words = [w.strip() for w in meta.get("words", "").split(",") if w.strip()]
        if not MIN_WORDS <= len(words) <= MAX_WORDS:
            problems.append(f"words: {len(words)} expressions, must be {MIN_WORDS}-{MAX_WORDS}")
        see = [s.strip() for s in meta.get("see", "").split(",") if s.strip()]
        titles = re.findall(r"^# (.+?)\s*$", body, re.M)
        if len(titles) != 1 or not body.lstrip().startswith("# "):
            problems.append("exactly one # title, right after the frontmatter")
        problems += _sections(kind, body)
        if _EMAIL_RE.search(text):
            problems.append("an e-mail address")
        if _PHONE_RE.search(body):
            problems.append(f"a phone number: {_PHONE_RE.search(body).group(0)!r}")
        if _URL_RE.search(text):
            problems.append("a URL: name the source and the page instead")
        for link in _RELATIVE_RE.findall(body):
            problems.append(f"{link}: write the whole path from the skill folder "
                            "(references/method/crisis.md, references/library/...)")
        for target in _BARE_ID_RE.findall(body):
            problems.append(f"`{target}`: write the whole path, `{LINK_PREFIX}{target}.md`")
        links += [(rel, link) for link in _LINK_RE.findall(body)]
        if italian is not None:
            for number, line in enumerate(body.splitlines(), 1):
                # I nomi propri italiani (servizi, leggi) stanno in corsivo: non contano.
                if italian(_ITALIC_RE.sub(" ", line)):
                    problems.append(f"line {number} looks Italian: {line.strip()[:60]}")
                    break
        errors += [f"{rel}: {p}" for p in problems]
        pages.append(Page(rel=rel, kind=kind or "", title=titles[0] if titles else "",
                          words=", ".join(words), see=see))
    known = {LINK_PREFIX + p.rel for p in pages} | METHOD_FILES
    for page in pages:
        for target in page.see:
            if not target.startswith(LINK_PREFIX):
                errors.append(f"{page.rel}: see {target!r}, write the whole path "
                              f"{LINK_PREFIX}<folder>/<name>.md")
            elif target not in known:
                errors.append(f"{page.rel}: see {target!r}, which is not a page")
    for rel, target in links:
        if target not in known:
            errors.append(f"{rel}: `{target}` is not a page")
    if not pages:
        errors.append("no pages")
    return pages, errors


# I gruppi della mappa, nell'ordine in cui li legge chi cerca: prima il pericolo, poi come ci si
# sente, poi i nomi, la vita, le parole della rete, chi aiuta, le pratiche e gli attrezzi.
GROUPS = [
    ("crisis", "Danger now"),
    ("symptoms", "How it feels: symptoms"),
    ("conditions", "Conditions, by family"),
    ("life", "Life situations, by area"),
    ("labels", "Labels people use about themselves or others"),
    ("services", "Who helps: services"),
    ("practical", "Practical matters: money, law, papers"),
    ("tools", "Tools to try together"),
]

INDEX_HEAD = """# Library map

Every path in this library starts from the folder of this skill, the one that holds SKILL.md.
A page is its folder, then its name, then `.md`: `references/library/conditions/anxiety/` and
`panic-disorder` give `references/library/conditions/anxiety/panic-disorder.md`.

Not sure which page fits? grep `references/library/WORDS.md` with two or three English words for
what the person said (translate first): each matching line starts with the page's path. Do not
read WORDS.md whole, and do not grep the whole folder.

Read only the page you need. Its `see:` line lists the pages next to it, with their paths.
"""

WORDS_HEAD = """# Library words

Search this file with grep, never read it whole: one line per page, with the page's path, its
title and the words people use for it. The map is `references/library/INDEX.md`.

"""


def index(pages: list[Page]) -> str:
    """La mappa: per ogni cartella il percorso e i nomi delle sue pagine."""
    folders: dict[str, list[str]] = {}
    for page in pages:
        folder, _, name = page.rel.rpartition("/")
        folders.setdefault(folder, []).append(name.removesuffix(".md"))
    out = [INDEX_HEAD]
    for top, title in GROUPS:
        mine = sorted(f for f in folders if f.split("/")[0] == top)
        if not mine:
            continue
        out.append(f"\n## {title}\n")
        for folder in mine:
            names = ", ".join(sorted(folders[folder]))
            out.append(f"- `{LINK_PREFIX}{folder}/`: {names}\n")
    return "".join(out)


def words(pages: list[Page]) -> str:
    return WORDS_HEAD + "".join(
        f"- `{LINK_PREFIX}{p.rel}` {p.title} - {p.words}\n" for p in pages)


def _max_files() -> int:
    from tools.bottega import jenny
    return int(jenny.package().MAX_FILES)


def install(root: Path, part: Path = PART) -> int:
    """La biblioteca dentro il pezzo: il numero di file del pezzo, o ``SystemExit``."""
    pages, errors = check(root)
    if errors:
        raise SystemExit(f"{len(errors)} problems: run check first")
    library = part / "payload" / "references" / "library"
    others = [p for p in part.rglob("*") if p.is_file() and library not in p.parents
              and "bench" not in p.relative_to(part).parts and p.name != "package.json"]
    total = len(others) + len(pages) + len(GENERATED)
    limit = _max_files()
    if total > limit:
        raise SystemExit(f"the piece would hold {total} files, the limit is {limit}")
    if library.exists():
        shutil.rmtree(library)
    for page in pages:
        dest = library / page.rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(root) / page.rel, dest)
    (library / "INDEX.md").write_text(index(pages), encoding="utf-8")
    (library / "WORDS.md").write_text(words(pages), encoding="utf-8")
    return total


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="come_sto_library")
    parser.add_argument("command", choices=("check", "install"))
    parser.add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    if args.command == "check":
        pages, errors = check(args.folder)
        for line in errors:
            print(line)
        print(f"{len(pages)} pages, {len(errors)} problems")
        return 1 if errors else 0
    total = install(args.folder)
    print(f"installed: the piece holds {total} files (limit {_max_files()})")
    if total > 200:
        print("over 200 files: phones before the release that raised the limit refuse it. Put "
              "\"minJenny\": <that release's versionCode> in the package.json of jenny.come-sto "
              "and jenny.prima-porta before signing.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
