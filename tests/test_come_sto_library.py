"""Il contratto delle pagine di «Come sto», in codice: ``tools/come_sto_library.py``."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools import come_sto_library as lib

GOOD = """---
kind: condition
words: can't sleep, awake at 3, my head switches on in bed
see: {see}
---

# Insomnia

## What it is
Trouble falling or staying asleep, with tiredness in the day, for weeks or months.

## How people say it
"At three I'm awake thinking."

## Not to confuse / myths
Sleep apnoea, restless legs, low mood. Not everyone needs eight hours.

## Questions that open it up
- What happens when you go to bed?

## Meanwhile
A fixed wake-up time, get up if you cannot sleep, the bed only for sleep. If it gets dark,
read `references/method/crisis.md`.

## When to see someone, and who
The family doctor first; a psychologist trained in CBT for insomnia.

## Sources
NHS: Insomnia · NICE CKS: Insomnia
"""


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n" * max(0, lib.MIN_BYTES - len(text)), encoding="utf-8")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    base = tmp_path / "library"
    _write(base, "conditions/sleep/insomnia.md", GOOD.format(see="references/library/conditions/sleep/apnoea.md"))
    _write(base, "conditions/sleep/apnoea.md",
           GOOD.format(see="references/library/conditions/sleep/insomnia.md").replace("# Insomnia", "# Sleep apnoea"))
    return base


def _errors(root: Path) -> list[str]:
    return [e for e in lib.check(root)[1] if not e.startswith("(setup)")]


def test_a_good_library_passes(root: Path) -> None:
    pages, errors = lib.check(root)
    assert len(pages) == 2 and _errors(root) == []


@pytest.mark.parametrize("rel,expected", [
    ("conditions/insomnia.md", "pages go directly in conditions/<family>/"),
    ("conditions/dreams/insomnia.md", "unknown conditions folder"),
    ("recipes/insomnia.md", "unknown folder"),
    ("conditions/sleep/Insomnia.md", "file name"),
])
def test_the_folder_is_checked(tmp_path: Path, rel: str, expected: str) -> None:
    _write(tmp_path, rel, GOOD.format(see=""))
    assert any(expected in e for e in _errors(tmp_path))


@pytest.mark.parametrize("change,expected", [
    (("kind: condition", "kind: label"), "kind must be 'condition'"),
    (("## Meanwhile", "## In the meantime"), "missing or out of order: ## Meanwhile"),
    (("The family doctor first", "Call +39 333 1234567 first"), "a phone number"),
    (("NHS: Insomnia", "https://www.nhs.uk/insomnia"), "a URL"),
    (("NHS: Insomnia", "write to help@example.org"), "an e-mail"),
    (("`references/method/crisis.md`", "../../../method/crisis.md"), "write the whole path"),
    (("NHS: Insomnia", "see `tools/safety-plan`"), "write the whole path"),
    (("NHS: Insomnia", "see `references/library/tools/safety-plan.md`"), "is not a page"),
    (("library/conditions/sleep/apnoea.md", "library/conditions/sleep/nightmares.md"),
     "not a page"),
    (("see: references/library/conditions/sleep/apnoea.md", "see: conditions/sleep/apnoea"),
     "write the whole path"),
])
def test_each_rule(root: Path, change, expected: str) -> None:
    path = root / "conditions/sleep/insomnia.md"
    path.write_text(path.read_text(encoding="utf-8").replace(*change), encoding="utf-8")
    assert any(expected in e for e in _errors(root)), _errors(root)


def test_a_page_too_short_or_too_long(root: Path) -> None:
    path = root / "conditions/sleep/insomnia.md"
    path.write_text(GOOD.format(see="") + "x" * lib.MAX_BYTES, encoding="utf-8")
    assert any("bytes" in e for e in _errors(root))


def test_install_writes_the_index_and_respects_the_limit(root: Path, tmp_path: Path,
                                                         monkeypatch) -> None:
    monkeypatch.setattr(lib, "_max_files", lambda: 400)
    monkeypatch.setattr(lib, "check", _checked)  # senza JENNY_SRC il controllo d'italiano manca
    part = tmp_path / "part"
    (part / "payload" / "references" / "method").mkdir(parents=True)
    (part / "payload" / "SKILL.md").write_text("x", encoding="utf-8")
    old = part / "payload" / "references" / "library" / "old.md"
    old.parent.mkdir(parents=True)
    old.write_text("gone", encoding="utf-8")
    total = lib.install(root, part)
    library = part / "payload" / "references" / "library"
    assert not old.exists()
    assert (library / "conditions/sleep/insomnia.md").is_file()
    index = (library / "INDEX.md").read_text(encoding="utf-8")
    assert "- `references/library/conditions/sleep/`: apnoea, insomnia\n" in index
    assert "## Conditions, by family" in index and "## Danger now" not in index
    words = (library / "WORDS.md").read_text(encoding="utf-8")
    assert "`references/library/conditions/sleep/insomnia.md` Insomnia - can't sleep" in words
    assert total == 1 + 2 + 2  # SKILL.md, due pagine, la mappa e le parole
    monkeypatch.setattr(lib, "_max_files", lambda: 4)
    with pytest.raises(SystemExit):
        lib.install(root, part)


_real_check = lib.check


def _checked(root: Path):
    pages, errors = _real_check(root)
    return pages, [e for e in errors if not e.startswith("(setup)")]
