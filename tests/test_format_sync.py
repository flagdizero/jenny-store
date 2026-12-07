"""La copia del formato ``.jenny`` è quella di Jenny (``format_sync.py`` dice perché c'è)."""

from __future__ import annotations

import importlib
import sys

import pytest

from tools.bottega import format_sync, jenny, jenny_keys


@pytest.fixture
def jenny_src():
    try:
        return jenny.src()
    except SystemExit:
        pytest.skip("JENNY_SRC is not a Jenny checkout with the store")


def test_the_format_copy_is_jennys(jenny_src) -> None:
    want = format_sync.render((jenny_src / format_sync.SOURCE_REL).read_text(encoding="utf-8"))
    assert format_sync.COPY.read_text(encoding="utf-8") == want, (
        "Jenny's package format changed: run `python -m tools.bottega sync-format`")


def test_the_notebook_name_rule_is_jennys(jenny_src) -> None:
    sys.path.insert(0, str(jenny_src))
    try:
        keys = importlib.import_module("jenny.session.keys")
    finally:
        sys.path.remove(str(jenny_src))
    assert keys._PROJECT_NAME_RE.pattern == jenny_keys._PROJECT_NAME_RE.pattern
    for name in ("Piante", "a..b", ".x", "x" * 64, "x" * 65, "Tedesco-1", ""):
        assert keys.is_valid_project_name(name) == jenny_keys.is_valid_project_name(name), name


def test_the_build_needs_no_jenny_checkout() -> None:
    """Chi verifica la vetrina non ha Jenny accanto: la build non la importa."""
    text = format_sync.COPY.read_text(encoding="utf-8")
    assert "from jenny.session" not in text
    # L'unico import di Jenny rimasto è in ``Package.outdated``, che la build non chiama.
    assert text.count("from jenny.") == 1 and "from jenny.apps.manifest" in text
