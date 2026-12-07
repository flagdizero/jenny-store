"""L'app del corso di tedesco: le regole del ripasso, uguali nello schermo e nel codice.

Lo schermo calcola in JavaScript (``app/srs.js``), l'app in Python (``lib/course.py``):
Jenny legge quel che dice l'app, l'utente vede lo schermo. Se dicessero due cose
diverse, l'utente vedrebbe «unità superata» e Jenny resterebbe all'unità di prima.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tools.bottega import jenny as jenny_src

read_dir = jenny_src.package().read_dir

APP = Path(__file__).resolve().parents[1] / "catalog" / "jenny.corso-tedesco"
NODE = shutil.which("node")
DAY = "2027-03-10"


def _db() -> dict[str, list[dict]]:
    words = [{"id": f"w{u}{i}", "u": u, "de": f"das Wort{u}{i}, die Wörter", "tr": f"parola {u}{i}",
              "art": "das", "ex": f"Das ist Wort{u}{i}.", "ex_tr": "È una parola."}
             for u in (1, 2, 3) for i in range(5)]
    units = [{"id": f"u0{u}", "n": u, "title": f"Unità {u}", "words": [f"w{u}{i}" for i in range(5)],
              "texts": [f"t0{u}-1"]} for u in (1, 2, 3)]
    good = {"rb": 3, "rd": "2027-03-20", "pb": 2, "pd": "2027-03-12", "lapses": 0, "seen": "2027-03-01"}
    progress = [dict(good, id=f"w1{i}") for i in range(5)]
    progress += [dict(good, id="w20", rb=2, rd=DAY), dict(good, id="w21", rb=1, pb=0, pd="2027-03-09"),
                 dict(good, id="w22", rb=0, rd="2027-03-11", pb=0, pd="2027-03-11", seen=DAY)]
    return {
        "words": words, "units": units, "texts": [], "progress": progress,
        "opened": [{"n": 1}, {"n": 2}], "reads": [{"text": "t01-1", "score": 2, "total": 3}],
        "trials": [{"n": 1, "ok": True}], "placement": [{"upto": 0, "ts": "2027-03-01T08:00:00Z"}],
        "mine": [{"id": "m1", "de": "der Löffel", "it": "il cucchiaio"}],
        "errors": [{"id": "e1", "de": "Ich habe Hunger.", "it": "Ho fame.", "wrong": "Ich bin Hunger."}],
        "prefs": [],
    }


STATE = ("progress", "opened", "reads", "trials", "placement", "mine", "errors", "prefs", "language")


def _reader(db: dict[str, list[dict]]) -> dict:
    """I numeri del corso come li conta l'app (``lib/course.py``), per un quaderno."""
    ns: dict = {}
    exec((APP / "payload" / "lib" / "course.py").read_text(encoding="utf-8"), ns)  # noqa: S102 — il nostro file
    units = sorted(db["units"], key=lambda u: u["n"])
    got = ns["course"](DAY, db["words"], units, {k: db.get(k, []) for k in ns["STATE"]})
    return {k: v for k, v in got.items() if k not in ("code", "language", "last")}


def _srs(script: str) -> dict:
    code = (f"const SRS = require({json.dumps(str(APP / 'payload' / 'app' / 'srs.js'))});\n"
            f"console.log(JSON.stringify((() => {{ {script} }})()));")
    out = subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


def test_the_app_package_is_valid_and_brings_the_programme() -> None:
    pkg = read_dir(APP)
    assert pkg.kind == "app" and "app/srs.js" in pkg.payload and "run.py" in pkg.payload
    assert "lib/course.py" in pkg.payload
    manifest = json.loads(pkg.payload["app.json"])
    assert manifest["format"] == 3 and manifest["conducts"] is True


def test_the_programme_is_german_and_the_users_language_is_a_set() -> None:
    """Il materiale non ha la lingua di chi studia; la porta il set, unito quando si legge.
    Le regole per Jenny non nominano una lingua: la dicono i ``tr`` che le azioni rendono."""
    from jenny.apps.languages import languages, with_language

    payload = APP / "payload"
    assert languages(payload) == ["en", "es", "fr", "id", "it"]
    base = [json.loads(line) for line in (payload / "data" / "units.jsonl").read_text(encoding="utf-8").splitlines()]
    assert not {"goal", "rule", "situation", "new"} & set(base[0])
    unit = with_language(payload, "units", base)[0]
    assert unit["goal"] and all(line["tr"] for line in unit["dialogue"])
    agent = (payload / "AGENT.md").read_text(encoding="utf-8")
    assert "Italian" not in agent and "user's language" in agent
    manifest = json.loads((payload / "app.json").read_text(encoding="utf-8"))
    for name, fn in manifest["functions"].items():
        assert "it" not in fn.get("params", {}), name
        assert "Italian" not in json.dumps(fn)
    # Le frasi per Jenny nominano la lingua solo col segnaposto: la dà il quaderno.
    assert "Italian" not in json.dumps(manifest["says"])


def test_the_screen_reads_the_translation_and_the_words_written_before() -> None:
    """Lo schermo legge ``tr``; le parole e gli errori scritti prima della 1.7 hanno ``it``."""
    html = (APP / "payload" / "app" / "index.html").read_text(encoding="utf-8")
    srs = (APP / "payload" / "app" / "srs.js").read_text(encoding="utf-8")
    assert "r.tr = r.it" in html and "text.glosses" in html
    for name, text in (("index.html", html), ("srs.js", srs)):
        assert not re.search(r"\b(w|word|line|e)\.it\b|\.exit\b", text), name


def test_the_reader_says_where_the_course_is() -> None:
    db = _db()
    got = _reader(db)
    assert got["passed_through"] == 1 and got["unit_n"] == 2
    assert got["step"] == "parole" and got["unit_learned"] == 60  # 3 parole su 5 studiate
    assert got["known"] == 6
    db["placement"] = [{"upto": 3, "ts": "2027-03-01T08:00:00Z"}]
    got = _reader(db)
    assert got["passed_through"] == 3 and got["step"] == "fine"



def test_the_reader_names_the_step_in_the_notebooks_language() -> None:
    """Il passo che Jenny legge ha il nome nella lingua scelta per il quaderno."""
    db = _db()
    assert _reader(db)["step"] == "parole"
    db["language"] = [{"id": "language", "code": "id"}]
    assert _reader(db)["step"] == "kosakata"


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_screen_and_reader_agree_on_every_number() -> None:
    db = _db()
    for upto in (0, 1, 3):
        db["placement"] = [{"upto": upto, "ts": "2027-03-01T08:00:00Z"}]
        js = _srs(f"const s = SRS.compute({json.dumps(db)}, {json.dumps(DAY)});"
                  "const i = s.info[s.unitN];"
                  "const learned = s.step === 'fine' ? 100 : !i ? 0"
                  " : Math.round(i.learned / (i.wordsTotal || 1) * 100);"
                  "return {due: s.dueAll, known: s.known, unit_n: s.unitN, step: s.step,"
                  " unit_learned: learned, passed_through: s.through};")
        assert js == _reader(db), f"placement upto={upto}"


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_a_word_climbs_one_box_a_day_and_falls_back_when_missed() -> None:
    got = _srs("let p = SRS.learn('w', '2027-03-10');"
               "const steps = [];"
               "p = SRS.answer(p, 'r', true, '2027-03-10'); steps.push([p.rb, p.rd]);"
               "p = SRS.answer(p, 'r', true, '2027-03-10'); steps.push([p.rb, p.rd]);"
               "p = SRS.answer(p, 'r', true, '2027-03-11'); steps.push([p.rb, p.rd]);"
               "p = SRS.answer(p, 'r', false, '2027-03-13'); steps.push([p.rb, p.rd, p.lapses]);"
               "return steps;")
    assert got == [[1, "2027-03-11"], [1, "2027-03-11"], [2, "2027-03-13"], [1, "2027-03-13", 1]]


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_typed_answers_forgive_umlauts_and_one_typo_but_not_the_article() -> None:
    got = _srs("return ['der Löffel', 'der Loeffel', 'der Loffel', 'die Löffel', 'Löffel', 'der Löfel']"
               ".map((a) => SRS.checkTyped(a, 'der Löffel'));")
    assert got == ["ok", "ok", "almost", "no", "no", "almost"]


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_new_words_come_from_the_open_lesson_and_the_daily_amount_is_only_advice() -> None:
    """Le parole nuove sono tutte quelle della lezione aperta che non hai ancora visto: la dose
    del giorno dice quante ne consiglia oggi, ma la lezione si può continuare oltre."""
    db = _db()
    got = _srs(f"const s = SRS.compute({json.dumps(db)}, {json.dumps(DAY)});"
               "return [s.fresh.map((w) => w.id), s.mineNew.map((w) => w.id), s.dose];")
    # lezione 3 non aperta; w22 è già di oggi; le tue parole e gli errori vanno nel ripasso
    assert got == [["w23", "w24"], ["m1", "e1"], 2]
    db["prefs"] = [{"id": "prefs", "newPerDay": 2, "reviewsPerDay": 60}]
    got = _srs(f"const s = SRS.compute({json.dumps(db)}, {json.dumps(DAY)}); return [s.fresh.length, s.dose];")
    assert got == [2, 1]  # una già studiata oggi: ne consiglia un'altra, ma ci sono tutte e due


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_the_day_is_done_with_the_review_finished_and_a_piece_of_lesson() -> None:
    """«Per oggi hai fatto»: niente da ripassare e un pezzo della lezione fatto oggi. Il solo
    ripasso finito non basta (la lezione aspetta), le parole nuove di Jenny sì che contano."""
    later = {"rb": 2, "rd": "2027-03-20", "pb": 2, "pd": "2027-03-20", "lapses": 0}
    db = {"units": [{"n": 1, "title": "Hallo!", "words": ["a", "b"], "texts": ["t"]}],
          "words": [{"id": "a", "de": "ja", "tr": "sì"}, {"id": "b", "de": "nein", "tr": "no"}],
          "progress": [dict(later, id="a", seen="2027-03-01", at=DAY)],
          "opened": [{"n": 1, "ts": "2027-03-01T08:00:00Z"}], "reads": [], "trials": [],
          "placement": [{"upto": 0}], "mine": [], "errors": [], "prefs": []}
    js = ("const s = SRS.compute(DB, " + json.dumps(DAY) + ");"
          "return [s.step, s.reviewedToday, s.learnedToday, s.doneToday];")
    assert _srs(js.replace("DB", json.dumps(db))) == ["parole", 1, 0, False]
    db["progress"].append(dict(later, id="b", seen=DAY))
    assert _srs(js.replace("DB", json.dumps(db))) == ["lettura", 1, 1, True]
    db["mine"] = [{"id": "m", "de": "der Löffel", "it": "il cucchiaio"}]
    assert _srs(js.replace("DB", json.dumps(db)))[3] is False  # una parola tua da imparare


def test_the_screen_loads_its_own_files_with_the_apps_token() -> None:
    """Lo schermo si apre come ``/apps/<slug>/?token=…``: un ``<script src="srs.js">`` chiede
    il file senza il permesso e il gateway lo rifiuta (visto su jenny_s22 il 29/11/2026:
    «SRS is not defined», mentre nel browser con un finto SDK tutto andava)."""
    html = (APP / "payload" / "app" / "index.html").read_text(encoding="utf-8")
    for name in ("srs.js", "strings.js"):
        assert f'src="{name}"' not in html
        assert f"{name}' + location.search" in html


def _strings() -> dict:
    code = (f"const src = require('fs').readFileSync({json.dumps(str(APP / 'payload' / 'app' / 'strings.js'))}, 'utf8');\n"
            "const document = {documentElement: {}};\n"
            "eval(src + '; globalThis.S = STRINGS; globalThis.t = t; globalThis.setLanguage = setLanguage;');\n"
            "const id = (setLanguage('id'), t('wordsNowLeft', {count: 3, left: 9}));\n"
            "const it = (setLanguage('it'), [t('newWords', {n: 1}), t('newWords', {n: 2})]);\n"
            "setLanguage('xx');\n"
            "console.log(JSON.stringify({S, id, it, fallback: t('tabToday')}));")
    out = subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_every_screen_text_is_in_every_language() -> None:
    """Le scritte dello schermo stanno in ``strings.js``, una tabella per lingua del corso:
    ogni chiave usata da ``index.html`` c'è in ognuna, e ogni lingua dei set ha la sua."""
    from jenny.apps.languages import languages

    got = _strings()
    tables = got["S"]
    assert set(tables) == set(languages(APP / "payload"))
    html = (APP / "payload" / "app" / "index.html").read_text(encoding="utf-8")
    used = set(re.findall(r"\bt\('(\w+)'", html))
    for code, table in tables.items():
        assert set(table) == used, code
        for key, text in table.items():
            forms = text.values() if isinstance(text, dict) else [text]
            assert all(isinstance(f, str) and f for f in forms), (code, key)
    assert got["id"] == "3 sekarang, masih ada 9"
    assert got["it"] == ["1 parola nuova", "2 parole nuove"]
    assert got["fallback"] == "Oggi"  # una lingua senza scritte: l'italiano
    # Jenny riceve le richieste dello schermo nella lingua del quaderno.
    assert "jenny.discuss(`" not in html and "jenny.discuss('" not in html


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_the_right_answer_is_not_always_in_the_same_place() -> None:
    """Visto su jenny_s22 il 29/11/2026: le risposte giuste erano sempre le prime, perché il
    «mescola» ordinava per un hash che cresce con l'indice."""
    got = _srs("const firsts = {};"
               "for (let k = 0; k < 60; k++) { const o = SRS.shuffled(['ok', 'no1', 'no2', 'no3'], 'q' + k);"
               " firsts[o.indexOf('ok')] = (firsts[o.indexOf('ok')] || 0) + 1; }"
               "const same = SRS.shuffled([1, 2, 3, 4, 5], 'x').join() === SRS.shuffled([1, 2, 3, 4, 5], 'x').join();"
               "const moved = SRS.scramble('Mein Name ist Lisa.', 's').join(' ') !== 'Name ist Lisa Mein';"
               "return { places: Object.keys(firsts).length, min: Math.min(...Object.values(firsts)), same, moved };")
    assert got["places"] == 4 and got["min"] >= 5 and got["same"] is True
