"""«Study together» come app che conduce il quaderno: i materiali senza doppioni, le tappe
che si muovono da sole, il ripasso a intervalli, l'esame, le cancellazioni a cascata.

Gira dentro il runtime vero di Jenny (``JENNY_SRC``), dalla stessa porta che usa lei.
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from tools.bottega import jenny as jenny_src

SRC = Path(__file__).resolve().parents[1] / "catalog/jenny.study-together/payload"
NB = "studio"
APP = "study-together"
TZ = "Europe/Rome"

executor = jenny_src.module("jenny.apps.executor")
tell = jenny_src.module("jenny.apps.tell")
voice = jenny_src.module("jenny.apps.voice")
functions = jenny_src.module("jenny.apps.functions")
wants = jenny_src.module("jenny.apps.wants")
place = jenny_src.module("jenny.board.place")
paths = jenny_src.module("jenny.config.paths")
helpers = jenny_src.module("jenny.utils.helpers")
manifest_mod = jenny_src.module("jenny.apps.manifest")


class _Bus:
    def __init__(self) -> None:
        self.sent: list = []

    async def publish_inbound(self, msg) -> None:
        self.sent.append(msg)


class _Clock:
    def __init__(self) -> None:
        self.now = datetime(2027, 1, 10, 9, 0, tzinfo=ZoneInfo(TZ))

    def __call__(self) -> datetime:
        return self.now

    def set(self, text: str) -> None:
        self.now = datetime.fromisoformat(text).replace(tzinfo=ZoneInfo(TZ))


@pytest.fixture
def ws(tmp_path: Path, monkeypatch):
    try:
        before = paths.get_workspace_path()
    except RuntimeError:
        before = None
    workspace = tmp_path / "workspace"
    root = workspace / "wikis" / NB
    (root / "wiki").mkdir(parents=True)
    (root / "raw" / "journal").mkdir(parents=True)
    shutil.copytree(SRC, workspace / "apps" / APP, ignore=shutil.ignore_patterns("__pycache__"))
    helpers.sync_workspace_templates(workspace, silent=True)
    paths.set_workspace_dir(str(workspace))
    monkeypatch.setattr("jenny.board.cron_link.notebook_root",
                        lambda name: root if name == NB else None)
    monkeypatch.setattr("jenny.board.cron_link.user_timezone", lambda: TZ)
    clock = _Clock()
    monkeypatch.setattr(functions, "clock", clock)
    place.place_app(root, APP, workspace=workspace)
    bus = _Bus()
    voice.bind(bus=bus)
    wants.bind(None)
    try:
        yield workspace, bus, clock
    finally:
        voice.bind()
        if before is not None:
            paths.set_workspace_dir(str(before))


async def _jenny(workspace: Path, fn: str, **args):
    out = await executor.call_function(workspace, APP, fn, args, notebook=NB,
                                       by=executor.BY_JENNY)
    return out["result"]


async def _screen(workspace: Path, fn: str, **args):
    return (await executor.call_function(workspace, APP, fn, args, notebook=NB))["result"]


async def _refused(workspace: Path, fn: str, **args) -> str:
    with pytest.raises(executor.AppFunctionError) as refused:
        await _jenny(workspace, fn, **args)
    return str(refused.value)


async def _wake(workspace: Path, at: str):
    app = manifest_mod.find_app(workspace, APP)
    fn = next(f for f in app.manifest.functions if "wake" in (f.on or ()))
    outcome = await functions.call(workspace, app, fn, {}, notebook=NB, unattended=True,
                                   event={"kind": "wake", "id": "review", "at": at})
    assert outcome.status == "ok", outcome.error
    await functions.save(workspace, app, outcome, notebook=NB)
    return outcome


def _rows(workspace: Path, name: str) -> list[dict]:
    """Le righe vive di una collezione: l'ultima scritta per ogni id."""
    path = workspace / "wikis" / NB / "apps" / APP / "data" / f"{name}.jsonl"
    if not path.exists():
        return []
    rows: dict = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line:
            row = json.loads(line)
            rows[row["id"]] = row
    return list(rows.values())


def _wants(workspace: Path) -> dict:
    app = manifest_mod.find_app(workspace, APP)
    return {w["id"]: w for w in wants.read(wants._home(workspace, app, NB))["wants"]}


def _path(workspace: Path) -> dict:
    path_state = jenny_src.module("jenny.apps.path_state")
    data_home = jenny_src.module("jenny.apps.data_home")
    app = manifest_mod.find_app(workspace, APP)
    home = data_home.readings_dir(workspace, app, NB)
    return {"path": path_state.read_path(home), "show": path_state.shown(app.manifest, home)}


def _guide(workspace: Path) -> str:
    return "\n".join(tell.tell_lines(workspace, NB))


def _stage(workspace: Path) -> str:
    return _path(workspace)["path"]["now"]["id"]


async def _file(workspace: Path, title: str = "Cells", topics=("Membrane", "Nucleus")):
    return await _jenny(workspace, "add_material", title=title, kind="pdf",
                        summary="Chapter 4: what a cell is made of.", topics=list(topics))


async def test_the_start_greets_and_asks_for_the_subject(ws) -> None:
    workspace, bus, _clock = ws
    await functions.started(workspace, APP, NB)
    assert len(bus.sent) == 1 and "study room for one subject" in bus.sent[0].content
    assert "Load step" in _guide(workspace)
    assert _wants(workspace)["review"]["at"] == "2027-01-10T18:30"


async def test_filing_twice_changes_the_material_and_opens_the_study(ws) -> None:
    workspace, _bus, _clock = ws
    out = await _file(workspace)
    assert "Cells (pdf, 2 new topics)" in json.dumps(out)
    assert "Study step" in json.dumps(out), "la risposta dice già la tappa nuova"
    assert _stage(workspace) == "study" and "Study step" in _guide(workspace)
    # Lo stesso titolo e tipo cambia quel record e aggiunge solo gli argomenti nuovi.
    out = await _jenny(workspace, "add_material", title="cells ", kind="pdf",
                       summary="Chapter 4, longer.", topics=["membrane", "Mitochondria"])
    assert "1 new topics" in json.dumps(out) and "changed" in json.dumps(out)
    materials = _rows(workspace, "materials")
    assert len(materials) == 1 and materials[0]["summary"] == "Chapter 4, longer."
    assert [t["name"] for t in _rows(workspace, "topics")] == ["Membrane", "Nucleus", "Mitochondria"]
    # Lo stesso titolo come appunti è un'altra cosa.
    await _jenny(workspace, "add_material", title="Cells", kind="notes", summary="My notes.")
    assert len(_rows(workspace, "materials")) == 2


async def test_the_screen_renames_a_material_and_its_topics_follow(ws) -> None:
    workspace, _bus, _clock = ws
    await _file(workspace)
    await _jenny(workspace, "add_material", title="Genetics", kind="notes", summary="Mendel.")
    cells = next(m for m in _rows(workspace, "materials") if m["title"] == "Cells")
    await _screen(workspace, "add_material", record=cells["id"], title="The cell", kind="pdf",
                  summary="Chapter 4.")
    assert {m["title"] for m in _rows(workspace, "materials")} == {"The cell", "Genetics"}
    assert {t["material"] for t in _rows(workspace, "topics")} == {"The cell"}
    with pytest.raises(executor.AppFunctionError) as twice:
        await _screen(workspace, "add_material", record=cells["id"], title="Genetics",
                      kind="notes", summary="x")
    assert "c'è già" in str(twice.value)


async def test_studying_writes_cards_and_the_last_topic_moves_on(ws) -> None:
    workspace, _bus, _clock = ws
    await _file(workspace)
    out = await _jenny(workspace, "add_card", topic="membrane", front="What does it do?",
                       back="Lets things in and out")
    assert out["record"]["topic"] == "Membrane" and out["record"]["due"] == "2027-01-11"
    assert "already written" in await _refused(
        workspace, "add_card", topic="Membrane", front="what does it do? ", back="x")
    assert "file it first" in await _refused(
        workspace, "add_card", topic="Ribosome", front="q", back="a")
    out = await _jenny(workspace, "mark_studied", topic="Membrane")
    assert "1 to go" in json.dumps(out) and _stage(workspace) == "study"
    out = await _jenny(workspace, "mark_studied", topic="Nucleus")
    assert _stage(workspace) == "load", "niente da ripassare oggi: si torna a caricare"
    assert "Load step" in json.dumps(out)


async def test_the_review_time_opens_the_review_and_answers_move_the_cards(ws) -> None:
    workspace, _bus, clock = ws
    await _file(workspace, topics=["Membrane"])
    for front in ("Q1", "Q2"):
        await _jenny(workspace, "add_card", topic="Membrane", front=front, back="A")
    await _jenny(workspace, "set_exam", exam="2027-01-23")
    clock.set("2027-01-11T18:30")
    outcome = await _wake(workspace, "2027-01-11T18:30")
    assert "2 cards due" in outcome.say and "Q1 (Membrane)" in outcome.say
    assert "Exam in 12 days" in outcome.say
    assert _stage(workspace) == "review" and "Review step" in _guide(workspace)
    assert _wants(workspace)["review"]["at"] == "2027-01-12T18:30"
    q1, q2 = sorted(_rows(workspace, "cards"), key=lambda c: c["front"])
    await _jenny(workspace, "answer_card", card=q1["id"], ok=True)
    out = await _jenny(workspace, "answer_card", card=q2["id"], ok=False)
    cards = {c["front"]: c for c in _rows(workspace, "cards")}
    assert (cards["Q1"]["level"], cards["Q1"]["due"]) == (1, "2027-01-13")
    assert (cards["Q2"]["level"], cards["Q2"]["due"]) == (0, "2027-01-12")
    assert _stage(workspace) == "study", "l'ultima carta di oggi: si torna a studiare"
    assert "Study step" in json.dumps(out)
    assert out["state"]["streak"] == 1 and out["state"]["due"] == 0


async def test_a_card_known_before_its_day_keeps_its_day(ws) -> None:
    workspace, _bus, _clock = ws
    await _file(workspace, topics=["Membrane"])
    made = (await _jenny(workspace, "add_card", topic="Membrane", front="Q", back="A"))["record"]
    await _jenny(workspace, "answer_card", card=made["id"], ok=True)
    row = _rows(workspace, "cards")[0]
    assert (row["level"], row["due"]) == (0, "2027-01-11")
    assert len(_rows(workspace, "answers")) == 1, "la risposta resta scritta"


async def test_a_quiet_evening_sends_nothing(ws) -> None:
    workspace, _bus, clock = ws
    clock.set("2027-01-10T18:30")
    outcome = await _wake(workspace, "2027-01-10T18:30")
    assert not outcome.say
    assert _wants(workspace)["review"]["at"] == "2027-01-11T18:30"


async def test_the_exam_date_and_the_settings(ws) -> None:
    workspace, _bus, clock = ws
    assert "YYYY-MM-DD" in await _refused(workspace, "set_exam", exam="presto")
    assert "in the past" in await _refused(workspace, "set_exam", exam="2027-01-01")
    out = await _jenny(workspace, "set_exam", exam="2027-01-20")
    assert "10 days left" in json.dumps(out)
    # Passata la data, la si può risalvare com'è (lo schermo lo fa) ma non metterne un'altra.
    clock.set("2027-01-25T09:00")
    await _jenny(workspace, "set_exam", exam="2027-01-20")
    assert "in the past" in await _refused(workspace, "set_exam", exam="2027-01-21")
    out = await _jenny(workspace, "set_exam", exam="")
    assert "countdown is off" in json.dumps(out)
    assert "HH:MM" in await _refused(workspace, "set_time", time="sera")
    await _jenny(workspace, "set_time", daily=False)
    assert _wants(workspace) == {}
    await _jenny(workspace, "set_time", daily=True, time="7:05")
    assert _wants(workspace)["review"]["at"] == "2027-01-26T07:05"


async def test_taking_off_a_topic_or_a_material_takes_what_hangs_on_it(ws) -> None:
    workspace, _bus, _clock = ws
    await _file(workspace, topics=["Membrane", "Nucleus", "Ribosome"])
    await _jenny(workspace, "add_card", topic="Membrane", front="Q", back="A")
    await _jenny(workspace, "mark_studied", topic="Nucleus")
    await _jenny(workspace, "remove_topic", topic="membrane")
    assert _rows(workspace, "cards") == []
    material = _rows(workspace, "materials")[0]
    out = await _screen(workspace, "remove_material", record=material["id"])
    assert "1 topics not studied yet" in json.dumps(out)
    assert [t["name"] for t in _rows(workspace, "topics")] == ["Nucleus"], "studiato: resta"


async def test_the_path_has_three_steps_and_jenny_cannot_move_it(ws) -> None:
    workspace, bus, _clock = ws

    async def notebook(phase: str):
        return (await executor.call_function(workspace, APP, "go_to", {"phase": phase},
                                             notebook=NB, by=executor.BY_NOTEBOOK))["result"]

    await notebook("review")
    seen = _path(workspace)
    assert seen["path"]["now"] == {"id": "review"} and seen["show"] == ["due", "exam", "topics"]
    assert [p["id"] for p in seen["path"]["phases"]] == ["load", "study", "review"]
    assert 'moved by hand to "Review"' in bus.sent[-1].content
    assert "nothing due today" in _guide(workspace)
    with pytest.raises(executor.AppFunctionError) as here:
        await notebook("review")
    assert here.value.status == 422
    with pytest.raises(executor.AppFunctionError) as jenny_tried:
        await _jenny(workspace, "go_to", phase="load")
    assert jenny_tried.value.status == 403


def test_the_manifest_says_only_what_the_code_names() -> None:
    manifest = json.loads((SRC / "app.json").read_text(encoding="utf-8"))
    code = (SRC / "run.py").read_text(encoding="utf-8")
    for name in manifest["functions"]:
        assert f"def {name}(ctx" in code, name
    named = set(re.findall(r'"([a-z_]+)"', code))
    stages = {"load", "study", "review"}
    for phrase in manifest["says"]:
        assert phrase in named or phrase in stages, phrase
    screen = (SRC / "app" / "index.html").read_text(encoding="utf-8")
    called = set(re.findall(r"jenny\.call\('([a-z_.]+)'", screen))
    known = set(manifest["functions"]) | {"state.query"} | {
        f"{c}.{op}" for c, spec in manifest["data"].items() for op in spec["ops"]}
    assert called and called <= known, called - known
