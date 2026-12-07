"""Lo script del programma del corso: le forme che ricava, i controlli che fa, i dati che scrive."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


def _module():
    spec = importlib.util.spec_from_file_location("build_course", REPO / "tools" / "build_course.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["build_course"] = mod
    spec.loader.exec_module(mod)
    return mod


bc = _module()


def test_plurals_and_verb_forms_are_derived() -> None:
    assert bc.noun_plural("Name", "-n") == "Namen"
    assert bc.noun_plural("Apfel", "¨") == "Äpfel"
    assert bc.noun_plural("Haus", "¨-er") == "Häuser"
    assert bc.noun_plural("Museum", "Museen") == "Museen"
    assert bc.noun_plural("Milch", "(Sg.)") == ""
    assert {"arbeite", "arbeitest", "arbeitet", "gearbeitet"} <= bc.verb_forms("arbeiten")
    assert {"wohne", "wohnst", "wohnt", "gewohnt"} <= bc.verb_forms("wohnen")
    assert {"tanzt"} <= bc.verb_forms("tanzen")


def test_a_word_line_gives_the_card_and_its_forms() -> None:
    w = bc.parse_word("auf|stehen (stehst auf, steht auf; ist aufgestanden) = alzarsi | "
                      "Ich stehe früh auf. = Mi alzo presto.", 8, "u08")
    assert w.display == "aufstehen" and w.id == "w-aufstehen"
    assert {"stehe", "auf", "aufgestanden", "steht"} <= w.forms
    noun = bc.parse_word("der Morgen, - = la mattina | Guten Morgen! = Buongiorno!", 8, "u08")
    assert noun.display == "der Morgen, die Morgen" and noun.id == "w-morgen-der"
    assert bc.parse_word("morgen = domani", 13, "u13").id == "w-morgen"
    assert bc.parse_word("Sie [Ihnen] = Lei", 4, "u04").id != bc.parse_word("sie = lei", 2, "u02").id


def _unit(tmp_path: Path, n: int, body: str):
    path = tmp_path / f"u{n:02}.md"
    path.write_text(f"# {n} · Prova\nsituation: s\ngoal: g\nrule: r\n\n{body}", encoding="utf-8")
    return bc.parse_unit(path)


def test_the_check_finds_words_outside_the_programme_and_too_many_glosses(tmp_path: Path) -> None:
    one = _unit(tmp_path, 1, "## words\nich [mich] = io | Ich bin. = Sono.\n"
                "sein (bin, bist, ist) = essere | Ich bin Tom. = Sono Tom.\n\n"
                "## dialogue\nA: Ich bin Tom und du? = Sono Tom e tu?\n\n"
                "## text: T\nIch bin Tom. Ich bin Zucker{zucchero} Salz{sale}.\n? D = a | b | c\n")
    report = bc.check([one], {"tom"})
    assert any("parole fuori programma: du, und" in e for e in report.errors)
    assert any("2 parole spiegate su 7" in e for e in report.errors)


def test_the_seed_carries_cumulative_vocabulary_and_a_gap(tmp_path: Path) -> None:
    one = _unit(tmp_path, 1, "## words\nhallo = ciao | Hallo, Tom! = Ciao, Tom!\n")
    two = _unit(tmp_path, 2, "## words\nder Name, -n = il nome | Hallo, Name! = Ciao, nome!\n")
    data = bc.build([one, two])
    assert data["units"][1]["known"] == "hallo"
    word = data["words"][1]
    assert word["de"] == "der Name, die Namen" and word["art"] == "der"
    assert word["gap"] == "Hallo, ___!"
    assert word["ans"] == "Name"


@pytest.mark.skipif(not (REPO / "catalog" / "jenny.corso-tedesco" / "payload" / "data"
                         / "units.jsonl").is_file(), reason="programme not built yet")
def test_the_real_programme_passes_and_matches_the_app_data() -> None:
    src = REPO / "course-src" / "de-a1"
    units = [bc.parse_unit(p) for p in sorted(src.glob("u[0-9][0-9].md"))]
    names = {t.lower() for t in bc.WORD_RE.findall((src / "names.txt").read_text(encoding="utf-8"))}
    report = bc.check(units, names)
    assert report.errors == []
    data = REPO / "catalog" / "jenny.corso-tedesco" / "payload" / "data"
    for folder, built in ((data, bc.build(units)), (data / "lang" / "it", bc.build_language(units))):
        for name, rows in built.items():
            on_disk = [json.loads(line) for line in (folder / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()]
            assert on_disk == json.loads(json.dumps(rows)), \
                f"{folder.name}/{name}.jsonl is stale: run tools/build_course.py"
    # Ogni altro set copre tutto quel che copre l'italiano.
    reference = bc.build_language(units)
    for folder in (data / "lang").iterdir():
        assert bc.check_language(reference, bc.read_language(folder), folder.name) == []


def test_the_programme_has_no_language_of_the_learner_and_the_set_gives_it_back(tmp_path: Path) -> None:
    """Il tedesco una volta, l'italiano in un set: unite, le righe di prima, coi campi
    ``tr``/``ex_tr`` al posto di ``it``/``exit``."""
    sys.path.insert(0, str(REPO))
    from jenny.apps.languages import merge

    one = _unit(tmp_path, 1, "## words\nhallo = ciao | Hallo, Tom! = Ciao, Tom!\n\n"
                "## dialogue\nA: Hallo, Tom! = Ciao, Tom!\n\n"
                "## text: T\nHallo, Tom! Hallo{ciao}.\n? D = a | b | c\n")
    base, it = bc.build([one]), bc.build_language([one])
    flat = json.dumps(base, ensure_ascii=False)
    assert "ciao" not in flat and "{" not in base["texts"][0]["de"]
    unit = merge(base["units"][0], it["units"][0])
    assert unit["dialogue"] == [{"who": "A", "de": "Hallo, Tom!", "tr": "Ciao, Tom!"}]
    assert unit["goal"] == "g" and unit["new"] == "hallo = ciao"
    assert merge(base["words"][0], it["words"][0])["ex_tr"] == "Ciao, Tom!"
    text = merge(base["texts"][0], it["texts"][0])
    assert text["glosses"] == {"Hallo": "ciao"} and text["qs"][0]["ok"] == "a"


def test_a_language_set_with_a_hole_is_refused(tmp_path: Path) -> None:
    one = _unit(tmp_path, 1, "## words\nhallo = ciao | Hallo, Tom! = Ciao, Tom!\n\n"
                "## dialogue\nA: Hallo, Tom! = Ciao, Tom!\nB: Hallo! = Ciao!\n")
    it = bc.build_language([one])
    en = json.loads(json.dumps(it))
    assert bc.check_language(it, en, "en") == []
    en["units"][0]["dialogue"].pop()
    en["words"][0]["tr"] = " "
    en["words"].append({"id": "w-nope", "tr": "x"})
    errors = bc.check_language(it, en, "en")
    assert "lang/en/units:u01.dialogue: 2 voci attese" in errors
    assert "lang/en/words:w-hallo.tr: vuoto" in errors
    assert "lang/en/words: w-nope non è del corso" in errors


def test_a_word_missing_from_its_units_texts_is_an_error(tmp_path: Path) -> None:
    one = _unit(tmp_path, 1, "## words\nhallo = ciao | Hallo, Tom! = Ciao, Tom!\n"
                "ein bisschen = un po' | Ein bisschen, Tom! = Un po', Tom!\n\n"
                "## dialogue\nA: Hallo, Tom! = Ciao, Tom!\n")
    errors, later = bc.exposure([one])
    assert errors == ["u01: «ein bisschen» non compare né nel dialogo né nelle letture"]
    assert later["w-hallo"] == 0


def test_coverage_reads_a_reference_list_with_stems_and_expressions(tmp_path: Path) -> None:
    one = _unit(tmp_path, 1, "## words\nalles [alle allen] = tutto | Alles gut. = Tutto bene.\n"
                "sein (bin, ist) = essere | Ich bin. = Sono.\naus = da | Aus! = Fuori!\n")
    ref = tmp_path / "ref.tsv"
    ref.write_text("tipo\tvoce\tarticolo\tplurale\nmain\tall-\t\t\nmain\taus sein\t\t\n"
                   "main\tdürfen\t\t\ngroup\tbraun\t\t\n", encoding="utf-8")
    totals, missing = bc.coverage([one], ref)
    assert totals == {"main": (2, 3), "group": (0, 1)}
    assert missing == {"main": ["dürfen"], "group": ["braun"]}
