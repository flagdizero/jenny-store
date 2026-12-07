#!/usr/bin/env python3
"""Il programma di un corso di lingua: lo legge, lo controlla, ne fa i dati dell'app.

    python3 tools/build_course.py                 # controlla e scrive i dati
    python3 tools/build_course.py --check         # solo i controlli
    python3 tools/build_course.py --unit 7        # solo i controlli fino all'unità 7

Il sorgente sta in ``course-src/<corso>/``: un file per unità (``u01.md`` …) e
``names.txt`` (i nomi propri che un testo può usare senza impararli). I dati vanno nei
dati di partenza dell'app del corso (``catalog/<app>/payload/data/``):
``units.jsonl``, ``words.jsonl``, ``texts.jsonl`` con il solo tedesco, e in
``data/lang/it/`` gli stessi file con l'italiano (:func:`build_language`). Un set di
un'altra lingua si scrive a mano in ``data/lang/<codice>/``, con la stessa forma: lo
script lo controlla e non lo tocca.

Un'unità:

```
# 3 · Im Café
situation: Sei in un bar e ordini.
goal: Ordinare da bere e chiedere quanto costa.
rule: Tre righe in italiano.
example: Ich möchte einen Kaffee. = Vorrei un caffè.

## words
der Kaffee, -s = il caffè | Ein Kaffee, bitte. = Un caffè, per favore.
fahren (fährst, fährt; ist gefahren) = andare (con un mezzo) | Ich fahre nach Berlin. = Vado a Berlino.
auf|stehen (stehst auf, steht auf; ist aufgestanden) = alzarsi | Ich stehe um 7 Uhr auf. = Mi alzo alle 7.
!der [die das den dem des] = il, la, lo
gut [besser] = buono, bene | Das ist gut. = Va bene.

## dialogue
Kellner: Guten Tag! Was möchten Sie? = Buongiorno! Cosa desidera?

## text: Ein Kaffee
Un testo. Una parola che il lettore non conosce ancora si spiega così: Zucker{zucchero}.
? Domanda in italiano = la risposta giusta | una sbagliata | un'altra sbagliata
```

Le forme di una parola: quelle scritte fra parentesi (tonde o quadre) più quelle che lo
script ricava (il plurale di un nome, il presente regolare e l'imperativo di un verbo,
le desinenze di un aggettivo). Un ``!`` davanti alla riga: la parola si usa nei testi ma
non diventa una carta (gli articoli).

I controlli fanno fallire lo script: una parola doppia, un nome senza articolo o senza
plurale, una parola di un esempio, di un dialogo o di un testo che non è delle unità
fino a quella (o dei nomi propri), un testo con troppe parole spiegate al volo.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COURSE = "de-a1"
APP = "jenny.corso-tedesco"
# La lingua in cui il sorgente spiega il tedesco: il suo set lo scrive lo script.
SOURCE_LANGUAGE = "it"

ARTICLES = ("der", "die", "das")
AUXILIARIES = frozenset({"hat", "ist", "habe", "hast", "haben", "sind", "bin", "bist"})
# Plurale: "-" uguale, "-n", "-en", "-e", "-er", "-s", "-nen", "¨" solo dieresi, "¨-e", "¨-er".
NO_PLURAL = ("(Sg.)", "(nur Sg.)")
# Quante parole spiegate al volo al più in un testo: una ogni tante.
GLOSS_EVERY = 20
WORD_RE = re.compile(r"[A-Za-zÄÖÜäöüßéÉ]+")
GLOSS_RE = re.compile(r"([A-Za-zÄÖÜäöüßéÉ]+)\{([^}]*)\}")
UMLAUT = {"a": "ä", "o": "ö", "u": "ü", "A": "Ä", "O": "Ö", "U": "Ü"}


class CourseError(Exception):
    pass


@dataclass
class Word:
    unit: int
    line: str
    lemma: str            # la forma base senza articolo: "Name", "heißen", "auf|stehen"
    display: str          # come la vede chi studia: "der Name, die Namen"
    it: str
    article: str = ""
    plural: str = ""
    card: bool = True
    ex_de: str = ""
    ex_it: str = ""
    forms: set[str] = field(default_factory=set)

    @property
    def id(self) -> str:
        plain = self.lemma.replace("|", "")
        for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"),
                     ("Ü", "Ue"), ("ß", "ss")):
            plain = plain.replace(a, b)
        base = unicodedata.normalize("NFKD", plain)
        base = "".join(c for c in base if c.isalnum() and ord(c) < 128).lower()
        if not self.article and self.lemma[:1].isupper():
            base += "-c"  # «Sie» non è «sie»: la maiuscola conta
        # Il nome porta l'articolo: «der Morgen» e «morgen» sono due parole.
        return f"w-{base}" + (f"-{self.article}" if self.article else "")


@dataclass
class Text:
    unit: int
    n: int
    title: str
    body: str
    questions: list[dict]


@dataclass
class Unit:
    n: int
    title: str
    path: Path
    info: dict[str, str] = field(default_factory=dict)
    examples: list[dict] = field(default_factory=list)
    words: list[Word] = field(default_factory=list)
    dialogue: list[dict] = field(default_factory=list)
    texts: list[Text] = field(default_factory=list)


# ── forme ───────────────────────────────────────────────────────────────────


def umlaut(stem: str) -> str:
    """La dieresi sull'ultima vocale piena (``au`` → ``äu``)."""
    low = stem.lower()
    i = low.rfind("au")
    j = max(low.rfind(v) for v in "aou")
    if i >= 0 and i >= j - 1:
        return stem[:i] + UMLAUT[stem[i]] + stem[i + 1:]
    if j >= 0:
        return stem[:j] + UMLAUT[stem[j]] + stem[j + 1:]
    return stem


def noun_plural(noun: str, code: str) -> str:
    code = code.strip()
    if code in NO_PLURAL or not code:
        return ""
    if code.startswith("¨"):
        return umlaut(noun) + code[1:].lstrip("-")
    if code == "-":
        return noun
    if not code.startswith("-"):
        return code  # un plurale scritto intero: Museum, Museen
    return noun + code.lstrip("-")


def verb_forms(inf: str) -> set[str]:
    """Presente regolare, imperativo e participio regolare di un infinito."""
    out = {inf}
    if inf.endswith(("ern", "eln")):
        stem = inf[:-1]
        out |= {stem, stem + "st", stem + "t", stem[:-2] + "le" if inf.endswith("eln") else stem + "e",
                stem[:-2] + "re", "ge" + stem + "t"}
        return out
    if not inf.endswith("en") and inf.endswith("n"):
        stem = inf[:-1]  # tun, sein: forme scritte a mano
        return out | {stem}
    stem = inf[:-2] if inf.endswith("en") else inf
    # -e- fra radice e desinenza dopo t, d e dopo una consonante più m/n (atmen, öffnen),
    # non dopo una doppia (schwimmt) né dopo l, r, h (lernt, wohnt).
    e = "e" if re.search(r"([td]|[^aeiouhlrmn][mn])$", stem) else ""
    st = "t" if re.search(r"(s|ß|z|x)$", stem) and not e else "st"
    out |= {stem, stem + "e", stem + e + st, stem + e + "t", stem + "en", "ge" + stem + e + "t"}
    return out


UNITS_DE = ("ein", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun")
TENS_DE = ("zwanzig", "dreißig", "vierzig", "fünfzig", "sechzig", "siebzig", "achtzig", "neunzig")


def adjective_forms(word: str) -> set[str]:
    return {word + end for end in ("", "e", "en", "er", "es", "em")}


# ── lettura ─────────────────────────────────────────────────────────────────


def split_pair(text: str, where: str) -> tuple[str, str]:
    if " = " not in text:
        raise CourseError(f"{where}: manca ' = ' fra tedesco e italiano: {text!r}")
    de, it = text.split(" = ", 1)
    return de.strip(), it.strip()


def parse_word(line: str, unit: int, where: str) -> Word:
    card = not line.startswith("!")
    line = line.lstrip("!").strip()
    head, _, example = line.partition(" | ")
    de, it = split_pair(head, where)
    ex_de, ex_it = split_pair(example, where) if example.strip() else ("", "")
    extra: list[str] = []
    for group in re.findall(r"[\(\[]([^\)\]]*)[\)\]]", de):
        extra += [x for x in re.split(r"[,;/]\s*|\s+", group) if x]
    base = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", de).strip()
    article, plural, display = "", "", base
    if base.split(" ", 1)[0] in ARTICLES and "," in base and card:
        article, rest = base.split(" ", 1)
        noun, code = (x.strip() for x in rest.split(",", 1))
        plural = noun_plural(noun, code)
        lemma = noun
        display = f"{article} {noun}" + (f", die {plural}" if plural else "")
    elif base.split(" ", 1)[0] in ARTICLES and card and " " in base:
        raise CourseError(f"{where}: un nome vuole il plurale dopo la virgola: {base!r}")
    else:
        lemma = base
        display = base.replace("|", "")  # «auf|stehen» si studia come «aufstehen»
    forms: set[str] = set()
    for chunk in [lemma.replace("|", ""), *extra]:
        for token in WORD_RE.findall(chunk):
            forms.add(token)
    for x in extra:
        low = x.lower()
        # du gibst → gib!, du liest → lies!, du isst → iss!: l'imperativo di un verbo che
        # cambia vocale viene dalla forma con du scritta fra parentesi.
        if len(low) > 4 and low.endswith("st") and not low.startswith("ge"):
            forms |= {low[:-2], low[:-1]}  # gibst → gib; liest, isst → lies, iss
        # war, hatte, konnte, musste → anche le altre persone del passato.
        if re.fullmatch(r"[a-zäöüß]*te|war", low):
            forms |= {low + "n", low + "st", low + "t", low + "en"}
    if plural:
        forms |= {plural, plural + "n" if not plural.endswith(("n", "s")) else plural}
        forms |= set(WORD_RE.findall(plural))  # E-Mails: «mails» si legge da solo
        forms |= {lemma + "s", lemma + "es", lemma + "n", lemma + "en"}
    if article:
        pass
    elif "|" in lemma:  # separabile: le forme del verbo semplice, la particella, il participio
        particle, simple = lemma.split("|", 1)
        forms |= verb_forms(simple) | {particle, particle + simple, particle + "zu" + simple}
        forms |= {particle + f for f in verb_forms(simple) if f.startswith("ge")}
    elif re.fullmatch(r"[a-zäöüß]+(en|ern|eln|n)", lemma) and len(lemma) > 3:
        forms |= verb_forms(lemma)
    if not article and re.fullmatch(r"[a-zäöüß]+", lemma):
        forms |= adjective_forms(lemma)
    if lemma in TENS_DE:  # einundzwanzig … neunundneunzig vengono con la loro decina
        forms |= {f"{u}und{lemma}" for u in UNITS_DE}
    if not article and " " in lemma:  # un'espressione: ogni parola dentro vale
        forms |= set(WORD_RE.findall(lemma))
    return Word(unit=unit, line=line, lemma=lemma, display=display, it=it, article=article,
                plural=plural, card=card, ex_de=ex_de, ex_it=ex_it,
                forms={f.lower() for f in forms})


def parse_unit(path: Path, lenient: bool = False) -> Unit:
    """Un'unità dal suo file. *lenient*: solo le parole, e senza fermarsi a una riga
    sbagliata fuori da lì (un'unità che qualcun altro sta scrivendo)."""
    if lenient:
        try:
            return parse_unit(path)
        except CourseError:
            pass
        unit = parse_unit_words(path)
        return unit
    return _parse_unit(path)


def parse_unit_words(path: Path) -> Unit:
    lines = path.read_text(encoding="utf-8").splitlines()
    m = re.match(r"#\s*(\d+)\s*·\s*(.+)", lines[0] if lines else "")
    if not m:
        raise CourseError(f"{path.name}: la prima riga è '# <n> · <titolo>'")
    unit = Unit(n=int(m.group(1)), title=m.group(2).strip(), path=path)
    section = ""
    for i, raw in enumerate(lines[1:], start=2):
        if raw.startswith("## "):
            section = raw[3:].split(":", 1)[0].strip()
        elif section == "words" and raw.strip():
            head = raw.strip().split(" | ", 1)[0]
            unit.words.append(parse_word(head, unit.n, f"{path.name}:{i}"))
    return unit


def _parse_unit(path: Path) -> Unit:
    lines = path.read_text(encoding="utf-8").splitlines()
    m = re.match(r"#\s*(\d+)\s*·\s*(.+)", lines[0] if lines else "")
    if not m:
        raise CourseError(f"{path.name}: la prima riga è '# <n> · <titolo>'")
    unit = Unit(n=int(m.group(1)), title=m.group(2).strip(), path=path)
    section, text = "", None
    for i, raw in enumerate(lines[1:], start=2):
        line = raw.rstrip()
        where = f"{path.name}:{i}"
        if not line.strip() or line.lstrip().startswith("<!--"):
            continue
        if line.startswith("## "):
            head = line[3:].strip()
            section = head.split(":", 1)[0].strip()
            if section == "text":
                text = Text(unit=unit.n, n=len(unit.texts) + 1, title=head.split(":", 1)[1].strip(),
                            body="", questions=[])
                unit.texts.append(text)
            continue
        if not section:
            key, _, value = line.partition(":")
            if key == "example":
                de, it = split_pair(value, where)
                unit.examples.append({"de": de, "it": it})
            else:
                unit.info[key.strip()] = value.strip()
        elif section == "words":
            unit.words.append(parse_word(line.strip(), unit.n, where))
        elif section == "dialogue":
            who, _, rest = line.partition(":")
            de, it = split_pair(rest, where)
            unit.dialogue.append({"who": who.strip(), "de": de, "it": it})
        elif section == "text" and text is not None:
            if line.startswith("?"):
                q, answers = split_pair(line[1:].strip(), where)
                options = [a.strip() for a in answers.split(" | ")]
                if len(options) < 3:
                    raise CourseError(f"{where}: una domanda vuole la giusta e due sbagliate")
                text.questions.append({"q": q, "ok": options[0], "no": options[1:]})
            else:
                text.body += (" " if text.body else "") + line.strip()
        else:
            raise CourseError(f"{where}: sezione sconosciuta {section!r}")
    for key in ("situation", "goal", "rule"):
        if not unit.info.get(key):
            raise CourseError(f"{path.name}: manca '{key}:'")
    return unit


# ── controlli ───────────────────────────────────────────────────────────────


def tokens(text: str) -> list[str]:
    text = text.replace("’", "'")
    text = re.sub(r"'s\b", " es", text)
    return [t.lower() for t in WORD_RE.findall(text)]


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)


def check(units: list[Unit], names: set[str], upto: int | None = None,
          only: int | None = None) -> Report:
    report = Report()
    seen_ids: dict[str, str] = {}
    # I nomi propri, anche al genitivo (Annas Bruder), e le lettere sole dello spelling (B-I-A).
    known: set[str] = set(names) | {n + "s" for n in names} | set("abcdefghijklmnopqrstuvwxyzäöüß")
    for unit in units:
        if (upto is not None and unit.n > upto) or (only is not None and unit.n > only):
            break
        mine: set[str] = set()
        for w in unit.words:
            if w.id in seen_ids:
                report.errors.append(f"u{unit.n:02}: «{w.lemma}» c'è già ({seen_ids[w.id]})")
            seen_ids[w.id] = f"u{unit.n:02}"
            mine |= w.forms
        allowed = known | mine
        cards = sum(1 for w in unit.words if w.card)
        report.lines.append(f"u{unit.n:02} {unit.title}: {cards} parole, "
                            f"{len(unit.texts)} letture, {len(unit.dialogue)} battute")

        def unknown(text: str, where: str, glossed: set[str] = frozenset(),
                    allowed: set[str] = allowed, unit: Unit = unit) -> None:
            bad = sorted({t for t in tokens(text) if t not in allowed and t not in glossed})
            if bad:
                report.errors.append(f"u{unit.n:02} {where}: parole fuori programma: {', '.join(bad)}")

        for w in unit.words:
            if w.ex_de:
                unknown(w.ex_de, f"esempio di «{w.lemma}»")
            elif w.card:
                report.errors.append(f"u{unit.n:02}: «{w.lemma}» non ha una frase d'esempio")
        for ex in unit.examples:
            unknown(ex["de"], "esempio della regola")
        for line in unit.dialogue:
            unknown(line["de"], "dialogo")
        for text in unit.texts:
            glossed = {g.lower() for g, _ in GLOSS_RE.findall(text.body)}
            plain = GLOSS_RE.sub(lambda m: m.group(1), text.body)
            count = len(tokens(plain))
            unknown(plain, f"lettura {text.n}", {g for g in glossed})
            if glossed and len(glossed) * GLOSS_EVERY > count:
                report.errors.append(f"u{unit.n:02} lettura {text.n}: {len(glossed)} parole spiegate "
                                     f"su {count}: al più una ogni {GLOSS_EVERY}")
            if not text.questions:
                report.errors.append(f"u{unit.n:02} lettura {text.n}: nessuna domanda")
        known = allowed
    if only is not None:
        tag = f"u{only:02}"
        report.errors = [e for e in report.errors if e.startswith(tag)]
    return report


def core_forms(word: Word) -> set[str]:
    """Le forme che contano per dire che una parola «c'è» in un testo: di un'espressione la
    sua parola più lunga (in «ein bisschen», bisschen), mai un articolo."""
    if " " in word.lemma:
        longest = max(WORD_RE.findall(word.lemma), key=len).lower()
        return {f for f in word.forms if f.startswith(longest[:4])} or {longest}
    # Non contano gli ausiliari del participio («hat», «ist») né la sola particella di un
    # verbo separabile («an» non dice che c'è «anbieten»).
    skip = set(ARTICLES) | (AUXILIARIES if word.lemma not in ("sein", "haben") else set())
    if "|" in word.lemma:
        skip.add(word.lemma.split("|", 1)[0].lower())
    return {f for f in word.forms if f not in skip}


def exposure(units: list[Unit]) -> tuple[list[str], dict[str, int]]:
    """Ogni parola con la carta deve comparire nel dialogo o nelle letture della sua unità
    (ricerca: una parola si impara incontrandola). Ritorna gli errori e, per parola, in
    quante unità dopo la sua torna (il ripasso nei testi, solo un numero da guardare)."""
    seen: dict[int, set[str]] = {}
    for unit in units:
        toks: set[str] = set()
        for line in unit.dialogue:
            toks |= set(tokens(line["de"]))
        for text in unit.texts:
            toks |= set(tokens(GLOSS_RE.sub(lambda m: m.group(1), text.body)))
        seen[unit.n] = toks
    errors: list[str] = []
    later: dict[str, int] = {}
    for unit in units:
        for w in unit.words:
            if not w.card:
                continue
            core = core_forms(w)
            if not core & seen[unit.n]:
                errors.append(f"u{unit.n:02}: «{w.lemma}» non compare né nel dialogo né nelle letture")
            later[w.id] = sum(1 for n, toks in seen.items() if n > unit.n and core & toks)
    return errors, later


# ── dati dell'app ───────────────────────────────────────────────────────────


def cloze(word: Word) -> tuple[str, str]:
    """La frase d'esempio con un buco dove sta una forma della parola, e la risposta."""
    if not word.ex_de or not word.card:
        return "", ""
    targets = {f for f in word.forms if len(f) > 1} - set(ARTICLES)
    hits = [m for m in WORD_RE.finditer(word.ex_de) if m.group(0).lower() in targets]
    if not hits:
        return "", ""
    # Di un'espressione si toglie la parola piena, non quella piccola: «ein ___», non «___ bisschen».
    m = max(hits, key=lambda m: len(m.group(0)))
    return word.ex_de[:m.start()] + "___" + word.ex_de[m.end():], m.group(0)


def build(units: list[Unit]) -> dict[str, list[dict]]:
    """Il materiale senza la lingua di chi studia: il tedesco e la struttura."""
    out: dict[str, list[dict]] = {"units": [], "words": [], "texts": []}
    before: list[str] = []
    for unit in units:
        cards = [w for w in unit.words if w.card]
        for w in cards:
            gap, answer = cloze(w)
            row = {"id": w.id, "u": unit.n, "de": w.display, "ex": w.ex_de}
            if w.article:
                row["art"] = w.article
            if gap:
                row["gap"], row["ans"] = gap, answer
            out["words"].append(row)
        for text in unit.texts:
            out["texts"].append({"id": f"t{unit.n:02}-{text.n}", "u": unit.n, "title": text.title,
                                 "de": GLOSS_RE.sub(lambda m: m.group(1), text.body)})
        out["units"].append({
            "id": f"u{unit.n:02}", "n": unit.n, "title": unit.title,
            "examples": [{"de": e["de"]} for e in unit.examples],
            "dialogue": [{"who": d["who"], "de": d["de"]} for d in unit.dialogue],
            "words": [w.id for w in cards],
            "known": ", ".join(before),
            "texts": [f"t{unit.n:02}-{t.n}" for t in unit.texts],
        })
        before += [w.display.split(",")[0] for w in unit.words]
    return out


def build_language(units: list[Unit]) -> dict[str, list[dict]]:
    """Il set della lingua del sorgente (l'italiano): per ``id``, solo quel che si traduce.

    Si unisce al materiale quando l'app lo legge (``jenny/apps/languages.py``); un set
    di un'altra lingua ha la stessa forma, e :func:`check_language` lo controlla.
    """
    out: dict[str, list[dict]] = {"units": [], "words": [], "texts": []}
    for unit in units:
        cards = [w for w in unit.words if w.card]
        for w in cards:
            out["words"].append({"id": w.id, "tr": w.it, "ex_tr": w.ex_it})
        for text in unit.texts:
            row: dict = {"id": f"t{unit.n:02}-{text.n}", "qs": text.questions}
            glosses = dict(GLOSS_RE.findall(text.body))
            if glosses:
                row["glosses"] = glosses
            out["texts"].append(row)
        out["units"].append({
            "id": f"u{unit.n:02}",
            "situation": unit.info["situation"], "goal": unit.info["goal"],
            "rule": unit.info["rule"],
            "examples": [{"tr": e["it"]} for e in unit.examples],
            "dialogue": [{"tr": d["it"]} for d in unit.dialogue],
            "new": "; ".join(f"{w.display} = {w.it}" for w in cards),
        })
    return out


def check_language(reference: dict[str, list[dict]], other: dict[str, list[dict]],
                   code: str) -> list[str]:
    """Quel che manca al set *other* rispetto a *reference*: ogni riga, ogni battuta,
    ogni domanda e ogni glossa, con un testo non vuoto. Un set a metà non si spedisce."""
    errors: list[str] = []

    def walk(ref, got, where: str) -> None:
        if isinstance(ref, dict):
            if not isinstance(got, dict):
                errors.append(f"{where}: manca")
                return
            for key, value in ref.items():
                if key not in got:
                    errors.append(f"{where}.{key}: manca")
                else:
                    walk(value, got[key], f"{where}.{key}")
            errors.extend(f"{where}.{key}: in più" for key in got if key not in ref)
        elif isinstance(ref, list):
            if not isinstance(got, list) or len(got) != len(ref):
                errors.append(f"{where}: {len(ref)} voci attese")
                return
            for i, (a, b) in enumerate(zip(ref, got, strict=True)):
                walk(a, b, f"{where}[{i}]")
        elif isinstance(ref, str) and ref:
            if not isinstance(got, str) or not got.strip():
                errors.append(f"{where}: vuoto")

    for name, rows in reference.items():
        mine = {r.get("id"): r for r in other.get(name, [])}
        for row in rows:
            if row["id"] not in mine:
                errors.append(f"lang/{code}/{name}: manca {row['id']}")
            else:
                walk(row, mine[row["id"]], f"lang/{code}/{name}:{row['id']}")
        known = {r["id"] for r in rows}
        errors.extend(f"lang/{code}/{name}: {i} non è del corso" for i in mine if i not in known)
    return errors


def read_language(folder: Path) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for name in ("units", "words", "texts"):
        path = folder / f"{name}.jsonl"
        out[name] = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
                     if line.strip()] if path.is_file() else []
    return out


def write_rows(folder: Path, data: dict[str, list[dict]]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in data.items():
        (folder / f"{name}.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
            encoding="utf-8")


# ── la copertura di una lista di riferimento ────────────────────────────────


def coverage(units: list[Unit], path: Path) -> tuple[dict[str, tuple[int, int]], dict[str, list[str]]]:
    """Quanto del file *path* (TSV: tipo, voce, articolo, plurale — una lista d'esame come
    quella del Goethe, che resta fuori dal repo) il corso insegna. Una voce è coperta se è
    una parola del corso o una sua forma; un'espressione, se lo sono tutte le sue parole.

    Ritorna ``({tipo: (coperte, totale)}, {tipo: [mancanti]})``.
    """
    lemmas: set[str] = set()
    forms: set[str] = set()
    for unit in units:
        for w in unit.words:
            lemmas.add(w.lemma.replace("|", "").lower())
            forms |= w.forms
    totals: dict[str, tuple[int, int]] = {}
    missing: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 2 or not parts[1].strip():
            continue
        kind, word = parts[0], parts[1].strip()
        toks = [t.lower() for t in WORD_RE.findall(word)]
        if word.endswith("-"):
            # «all-», «jed-», «Lieblings-»: la radice di parole con desinenze diverse.
            stem = word[:-1].lower()
            hit = any(f.startswith(stem) for f in forms | lemmas)
        else:
            hit = word.lower() in lemmas or bool(toks) and all(t in forms or t in lemmas
                                                               for t in toks)
        got, total = totals.get(kind, (0, 0))
        totals[kind] = (got + hit, total + 1)
        if not hit:
            missing.setdefault(kind, []).append(word)
    return totals, missing


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="solo i controlli")
    parser.add_argument("--unit", type=int, help="controlla solo fino a questa unità")
    parser.add_argument("--only", type=int, help="dice solo gli errori di questa unità")
    parser.add_argument("--recycle", type=int,
                        help="le parole delle unità prima di questa che nessun testo dopo la "
                             "loro riprende: da far tornare nei testi di questa unità")
    parser.add_argument("--coverage", type=Path,
                        help="TSV di una lista di riferimento: dice quanto il corso ne copre")
    parser.add_argument("--course", default=COURSE)
    parser.add_argument("--app", default=APP)
    args = parser.parse_args()
    src = ROOT / "course-src" / args.course
    try:
        files = sorted(src.glob("u[0-9][0-9].md"))
        # Con --only le altre unità contano solo per le loro parole: chi ne sta
        # scrivendo un'altra in parallelo non ferma il controllo di questa.
        units = sorted((parse_unit(p, lenient=args.only is not None
                                   and p.name != f"u{args.only:02}.md") for p in files),
                       key=lambda u: u.n)
        if [u.n for u in units] != list(range(1, len(units) + 1)):
            raise CourseError(f"unità non consecutive: {[u.n for u in units]}")
        names_file = src / "names.txt"
        names = {t.lower() for t in WORD_RE.findall(names_file.read_text(encoding="utf-8"))} \
            if names_file.is_file() else set()
    except CourseError as exc:
        print(f"ERRORE: {exc}", file=sys.stderr)
        return 1
    if args.coverage:
        totals, missing = coverage(units, args.coverage)
        for kind, (got, total) in sorted(totals.items()):
            print(f"{kind}: {got}/{total} ({round(100 * got / total) if total else 0}%)")
            if missing.get(kind):
                print("  mancano: " + ", ".join(missing[kind]))
        return 0
    if args.recycle:
        _errors, later = exposure(units)
        lost = [f"{w.display.split(',')[0]} (u{u.n})" for u in units if u.n < args.recycle
                for w in u.words if w.card and later.get(w.id) == 0]
        print(f"{len(lost)} parole delle unità 1–{args.recycle - 1} non tornano in nessun "
              "testo dopo la loro:")
        print(", ".join(lost))
        return 0
    report = check(units, names, args.unit, args.only)
    exposed, later = exposure(units)
    if args.only is not None:
        exposed = [e for e in exposed if e.startswith(f"u{args.only:02}")]
    elif args.unit is not None:
        exposed = [e for e in exposed if int(e[1:3]) <= args.unit]
    report.errors += exposed
    if later:
        never = sum(1 for v in later.values() if v == 0)
        report.lines.append(f"ripasso nei testi: {never} parole su {len(later)} non tornano "
                            "in nessuna unità dopo la loro")
    print("\n".join(report.lines))
    total = sum(1 for u in units for w in u.words if w.card)
    print(f"totale: {len(units)} unità, {total} parole con la carta, "
          f"{sum(len(u.texts) for u in units)} letture")
    if report.errors:
        print(f"\n{len(report.errors)} errori:", file=sys.stderr)
        for err in report.errors:
            print(f"- {err}", file=sys.stderr)
        return 1
    if args.check or args.unit or args.only:
        return 0
    data = build(units)
    source = build_language(units)
    target = ROOT / "catalog" / args.app / "payload" / "data"
    # Gli altri set si scrivono a mano: qui si controllano contro quello del sorgente.
    errors: list[str] = []
    for folder in sorted(p for p in (target / "lang").glob("*") if p.is_dir()):
        if folder.name != SOURCE_LANGUAGE:
            errors += check_language(source, read_language(folder), folder.name)
    if errors:
        print(f"\n{len(errors)} errori nei set delle lingue:", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        return 1
    write_rows(target, data)
    write_rows(target / "lang" / SOURCE_LANGUAGE, source)
    print(f"scritti {', '.join(f'{k}.jsonl ({len(v)})' for k, v in data.items())} in "
          f"{target.relative_to(ROOT)}, e il set «{SOURCE_LANGUAGE}» in lang/{SOURCE_LANGUAGE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
