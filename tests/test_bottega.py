"""La CLI della bottega: build, controlli, prezzo, firma, versioni che non cambiano."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from tools.bottega import jenny, keys
from tools.bottega.build import build_all, build_one, pieces
from tools.bottega.check import check
from tools.bottega.index import immutability_problems, load_state, make_index

REPO = Path(__file__).resolve().parents[1]
CATALOG = REPO / "catalog"


@pytest.fixture
def catalog(tmp_path: Path) -> Path:
    out = tmp_path / "catalog"
    shutil.copytree(CATALOG, out)
    return out


def _all_ids() -> set[str]:
    """Ogni pezzo del catalogo, parti comprese."""
    return {json.loads(p.read_text())["id"] for p in CATALOG.rglob("package.json")}


def test_the_build_gives_the_same_bytes_twice() -> None:
    first = {b.id: b.data for b in build_all(CATALOG)}
    second = {b.id: b.data for b in build_all(CATALOG)}
    assert first == second and len(first) == len(_all_ids())


def test_every_piece_passes_its_checks() -> None:
    for folder in pieces(CATALOG):
        report, built = check(folder)
        assert built is not None and report.errors == [], (folder.name, report.errors)


def test_one_file_too_many_fails_the_check(catalog: Path) -> None:
    folder = _new(catalog, "jenny.prova", "skill")
    (folder / "payload" / "notes.txt").write_text("x")
    report, built = check(folder)
    assert built is None and "bad_file" in report.errors[0]


def test_a_host_the_code_calls_must_be_declared(catalog: Path) -> None:
    folder = _new(catalog, "jenny.prova", "app")
    index = folder / "payload" / "app" / "index.html"
    index.write_text(index.read_text() + '<script src="https://evil.example.net/x.js"></script>')
    report, _ = check(folder)
    assert any("evil.example.net" in e for e in report.errors)


@pytest.mark.parametrize("field", ["price", "paid"])
def test_a_piece_takes_no_price(catalog: Path, field: str) -> None:
    # Ogni pezzo è gratis (dal 07/12/2026): un prezzo scritto è un errore, non un'opzione.
    folder = _new(catalog, "jenny.prova", "skill")
    path = folder / "package.json"
    meta = json.loads(path.read_text())
    meta[field] = "0,99 €"
    path.write_text(json.dumps(meta))
    report, _ = check(folder)
    assert any(f'"{field}"' in e for e in report.errors)


def test_languages_need_a_data_set_for_each(catalog: Path) -> None:
    # Senza set per lingua la domanda «in che lingua?» non cambia niente: fuori.
    folder = _new(catalog, "jenny.prova", "app", notebook=True)
    path = folder / "package.json"
    meta = json.loads(path.read_text())
    meta["languages"] = [{"code": "en", "name": "English"}]
    path.write_text(json.dumps(meta))
    report, _ = check(folder)
    assert any("data/lang/en/" in e for e in report.errors), report.errors


def test_the_index_is_signed_and_verifies() -> None:
    pieces = build_all(CATALOG)
    state = {"serial": 0, "versions": {}, "retired": [], "featured": []}
    index = make_index(state, pieces, key="test", serial=1)
    key = keys.load_private(REPO, "test")
    signature = keys.sign(key, index)
    public = keys.load_public(keys.public_path(REPO, "test"))
    assert keys.verify(public, index, signature)
    assert not keys.verify(public, index.replace(b'"serial": 1', b'"serial": 2'), signature)
    body = json.loads(index)
    viaggio = next(p for p in body["packages"] if p["id"] == "jenny.viaggio")
    assert "paid" not in viaggio and "price" not in viaggio and "price" not in viaggio["meta"]
    assert viaggio["meta"]["id"] == "jenny.viaggio" and viaggio["meta"]["format"] == jenny.package().FORMAT


def test_a_published_version_cannot_change_its_bytes(catalog: Path) -> None:
    folder = _new(catalog, "jenny.prova", "skill")
    before = build_one(folder)
    state = {"serial": 3, "versions": {before.id: {before.version: before.sha256}}}
    skill = folder / "payload" / "SKILL.md"
    skill.write_text(skill.read_text() + "\nOne more line.\n")
    after = build_one(folder)
    assert immutability_problems(state, [after])
    assert not immutability_problems(state, [before])


def test_a_retired_piece_leaves_the_shelf() -> None:
    pieces = build_all(CATALOG)
    state = {"retired": [{"id": "jenny.viaggio", "upTo": "1.0", "security": False,
                          "reason": {"en": "replaced"}}], "featured": []}
    body = json.loads(make_index(state, pieces, key="test", serial=2))
    assert "jenny.viaggio" not in {p["id"] for p in body["packages"]}
    assert body["retired"][0]["id"] == "jenny.viaggio"


def test_each_key_has_its_own_register(tmp_path: Path) -> None:
    assert load_state(tmp_path, "test")["serial"] == 0
    assert load_state(tmp_path, "main-2026")["serial"] == 0


def test_a_part_takes_part_of_from_its_folder() -> None:
    by_id = {b.id: b for b in build_all(CATALOG)}
    assert by_id["jenny.conversazione"].meta["part_of"] == "jenny.corso-tedesco"
    assert by_id["jenny.corso-tedesco"].meta["includes"] == ["jenny.conversazione"]


def test_a_part_that_says_another_parent_is_refused(catalog: Path) -> None:
    path = catalog / "jenny.corso-tedesco" / "parts" / "jenny.conversazione" / "package.json"
    meta = json.loads(path.read_text())
    meta["part_of"] = "jenny.viaggio"
    path.write_text(json.dumps(meta))
    report, built = check(path.parent)
    assert built is None and "part_of" in report.errors[0]


def test_includes_must_match_the_parts_folder(catalog: Path) -> None:
    path = catalog / "jenny.corso-tedesco" / "package.json"
    meta = json.loads(path.read_text())
    meta["includes"] = ["jenny.altro"]
    path.write_text(json.dumps(meta))
    report, built = check(catalog / "jenny.corso-tedesco")
    assert built is None and "includes" in report.errors[0]


def test_includes_is_written_from_parts_when_missing(catalog: Path) -> None:
    path = catalog / "jenny.corso-tedesco" / "package.json"
    meta = json.loads(path.read_text())
    del meta["includes"]
    path.write_text(json.dumps(meta))
    built = build_one(catalog / "jenny.corso-tedesco")
    assert built.meta["includes"] == ["jenny.conversazione"]


# ── i controlli di un'app e `bottega new` ─────────────────────────────────


def _new(catalog: Path, pkg_id: str, kind: str, **kw) -> Path:
    from tools.bottega.new import create

    return create(catalog, pkg_id, kind, **kw)


@pytest.mark.parametrize("kind", ["app", "skill"])
def test_a_new_skeleton_passes_the_check(catalog: Path, kind: str) -> None:
    folder = _new(catalog, f"jenny.prova-{kind}", kind)
    report, built = check(folder)
    assert built is not None and report.errors == []


def test_new_never_overwrites(catalog: Path) -> None:
    with pytest.raises(SystemExit):
        _new(catalog, "jenny.viaggio", "app")


def test_new_part_of_lands_in_parts(catalog: Path) -> None:
    folder = _new(catalog, "jenny.quaderno-esercizi", "app", part_of="jenny.corso-tedesco",
                  notebook=True)
    assert folder.parent.name == "parts"
    built = build_one(folder)
    assert built.meta["part_of"] == "jenny.corso-tedesco" and built.outline["lives"] == "notebook"


def _app_json(folder: Path) -> tuple[Path, dict]:
    path = folder / "payload" / "app.json"
    return path, json.loads(path.read_text())


def test_an_app_that_writes_needs_its_components(catalog: Path) -> None:
    folder = _new(catalog, "jenny.prova-note", "app")
    path, app = _app_json(folder)
    app["data"] = {"notes": {"fields": {"text": {"type": "string"}},
                             "ops": {"add": "Add a note"}}}
    path.write_text(json.dumps(app))
    report, _ = check(folder)
    assert any("components" in e for e in report.errors)


def test_a_form_in_the_screen_is_refused(catalog: Path) -> None:
    folder = _new(catalog, "jenny.modulo", "app")
    screen = folder / "payload" / "app" / "index.html"
    screen.write_text(screen.read_text().replace("<main", "<form></form><main"))
    report, _ = check(folder)
    assert any("<form>" in e for e in report.errors)


def test_a_server_without_an_external_view_breaks_the_app(catalog: Path) -> None:
    folder = _new(catalog, "jenny.server", "app")
    path, app = _app_json(folder)
    app["server"] = {"baseUrl": "http://192.168.1.50:8080", "auth": {"secretRef": "x"}}
    path.write_text(json.dumps(app))
    report, _ = check(folder)
    assert any("'server' is only for view.kind" in e for e in report.errors)
