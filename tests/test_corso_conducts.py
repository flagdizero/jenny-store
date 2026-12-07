"""Il corso di tedesco conduce il suo quaderno: le tappe, la guida, il promemoria.

L'app gira nel nocciolo vero: le funzioni si chiamano dalla porta che usa Jenny, lo schermo
dalla sua, e quel che l'app dice a Jenny si legge dove lo leggerebbe lei.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pytest

from tools.bottega import jenny as jenny_src

executor = jenny_src.module("jenny.apps.executor")
functions = jenny_src.module("jenny.apps.functions")
tell = jenny_src.module("jenny.apps.tell")
voice = jenny_src.module("jenny.apps.voice")
wants = jenny_src.module("jenny.apps.wants")
manifest_mod = jenny_src.module("jenny.apps.manifest")
choose_language = jenny_src.module("jenny.apps.data_home").choose_language
place = jenny_src.module("jenny.board.place")
paths = jenny_src.module("jenny.config.paths")
helpers = jenny_src.module("jenny.utils.helpers")

SRC = Path(__file__).resolve().parents[1] / "catalog" / "jenny.corso-tedesco" / "payload"
NB, APP, TZ = "Tedesco", "corso-tedesco", "Europe/Rome"


class _Clock:
    def __init__(self) -> None:
        self.now = datetime(2027, 3, 10, 9, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        return self.now


class _Bus:
    def __init__(self) -> None:
        self.sent: list = []

    async def publish_inbound(self, msg) -> None:
        self.sent.append(msg)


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
    # Nessuno scheduler: un test di prima (il contenitore) può averne lasciato legato uno
    # col database già chiuso, e le attese del corso ci scriverebbero dentro.
    wants.bind(None)
    try:
        yield workspace, bus, clock
    finally:
        voice.bind()
        if before is not None:
            paths.set_workspace_dir(str(before))


async def _jenny(workspace: Path, fn: str, **args) -> dict:
    out = await executor.call_function(workspace, APP, fn, args, notebook=NB,
                                       by=executor.BY_JENNY)
    return out["result"]


async def _screen(workspace: Path, fn: str, *, wait: bool = True, **args) -> dict:
    """Un tocco sullo schermo. Il ricalcolo parte un attimo dopo, una volta per raffica:
    *wait* lo aspetta."""
    out = await executor.call_function(workspace, APP, fn, args, notebook=NB)
    if wait:
        await functions.settle(workspace, APP, NB)
    return out.get("result", out)


def _app(workspace: Path):
    return manifest_mod.find_app(workspace, APP)


def _guide(workspace: Path) -> str:
    return "\n".join(tell.tell_lines(workspace, NB))


def _wants(workspace: Path) -> list[dict]:
    return wants.read(wants._home(workspace, _app(workspace), NB))["wants"]


def _said(bus: _Bus) -> str:
    return "\n".join(str(m.content) for m in bus.sent)


async def _through_lesson_one(workspace: Path) -> None:
    """Quel che fa l'utente sullo schermo per la lezione 1: parole studiate, letture fatte."""
    unit = (await _jenny(workspace, "unit", n=1))["unit"]
    for word in unit["words"]:
        await _screen(workspace, "progress.set", wait=False, id=word, rb=1, rd="2027-03-11", pb=0,
                      pd="2027-03-11", lapses=0, seen="2027-03-10", at="")
    for text in unit["texts"]:
        await _screen(workspace, "reads.add", wait=False, text=text, score=3, total=3)
    await functions.settle(workspace, APP, NB)


async def test_the_course_opens_by_asking_why(ws) -> None:
    workspace, bus, _clock = ws
    await functions.started(workspace, APP, NB)
    assert "German course" in _said(bus) and '"Italian"' in _said(bus)
    guide = _guide(workspace)
    assert "why they want to learn German" in guide and "minutes a day" in guide
    assert _wants(workspace) == []


async def test_the_goal_then_the_start_then_the_first_lesson(ws) -> None:
    workspace, bus, _clock = ws
    await functions.started(workspace, APP, NB)
    out = await _jenny(workspace, "set_goal", why="A job in Munich")
    assert out["answer"][-1] == 'Still to ask: ["how many minutes a day"].'
    out = await _jenny(workspace, "set_goal", minutes=15)
    assert "chooses where to start" in json.dumps(out["answer"])
    bus.sent.clear()
    # L'utente sceglie «da zero» sullo schermo: il corso passa alla lezione 1, e lo dice.
    await _screen(workspace, "placement.add", upto=0)
    assert "lesson 1" in _said(bus)
    guide = _guide(workspace)
    assert "You are the German teacher for lesson 1" in guide and "Lesson 1 of 33" in guide
    # Il promemoria di ogni sera, sull'orologio dell'utente (le 9 UTC sono le 10 a Roma).
    assert [(w["id"], w["at"]) for w in _wants(workspace)] == [("review", "2027-03-10T18:30")]


async def test_a_lesson_is_done_with_its_four_steps_and_the_next_one_comes(ws) -> None:
    workspace, bus, _clock = ws
    await functions.started(workspace, APP, NB)
    await _jenny(workspace, "set_goal", why="A job in Munich", minutes=15)
    await _screen(workspace, "placement.add", upto=0)
    out = await _jenny(workspace, "open_unit", n=1)
    assert "Lesson 1 is open" in json.dumps(out["answer"])
    await _through_lesson_one(workspace)
    assert "role-play" not in _guide(workspace) or "scena" in _guide(workspace)
    out = await _jenny(workspace, "trial", n=1, ok=True, note="Good, watch the word order")
    said = json.dumps(out["answer"])
    assert "lesson 1 is complete" in said and "teacher for lesson 2" in said
    state = functions.read_readings(wants._home(workspace, _app(workspace), NB))[-1]
    assert (state["unit_n"], state["passed_through"]) == (2, 1)


async def test_the_last_step_on_the_screen_wakes_jenny(ws) -> None:
    """La scena prima, le parole e le letture dopo: la lezione si chiude sullo schermo, e
    lì Jenny non c'è — la sveglia l'app."""
    workspace, bus, _clock = ws
    await functions.started(workspace, APP, NB)
    await _jenny(workspace, "set_goal", why="A job in Munich", minutes=15)
    await _screen(workspace, "placement.add", upto=0)
    await _jenny(workspace, "open_unit", n=1)
    await _jenny(workspace, "trial", n=1, ok=True)
    bus.sent.clear()
    await _through_lesson_one(workspace)
    assert "has just completed lesson 1" in _said(bus)
    assert len(bus.sent) == 1


async def test_the_evening_reminder_says_what_is_left_and_comes_back_tomorrow(ws) -> None:
    workspace, bus, clock = ws
    await functions.started(workspace, APP, NB)
    await _jenny(workspace, "set_goal", why="A job in Munich", minutes=15)
    await _screen(workspace, "placement.add", upto=0)
    bus.sent.clear()
    clock.now = datetime(2027, 3, 10, 17, 30, tzinfo=timezone.utc)
    app = _app(workspace)
    fn = next(f for f in app.manifest.functions if "wake" in (f.on or ()))
    outcome = await functions.call(workspace, app, fn, {}, notebook=NB, unattended=True,
                                   event={"kind": "wake", "id": "review",
                                          "at": "2027-03-10T18:30"})
    assert outcome.status == "ok", outcome.error
    await functions.save(workspace, app, outcome, notebook=NB)
    assert "Remind the user" in outcome.say and "Lesson 1" in outcome.say
    assert [w["at"] for w in _wants(workspace)] == ["2027-03-11T18:30"]


async def test_the_course_speaks_the_language_chosen_for_the_notebook(ws) -> None:
    workspace, bus, _clock = ws
    assert choose_language(workspace, _app(workspace), NB, "fr")
    await functions.started(workspace, APP, NB)
    assert '"French"' in _said(bus)
    await _jenny(workspace, "set_goal", why="Un travail à Munich", minutes=10)
    await _screen(workspace, "placement.add", upto=0)
    assert "jeu de rôle" in _guide(workspace)
    assert [w["label"] for w in _wants(workspace)] == ["Allemand : la révision du jour"]


async def test_a_wrong_call_is_refused_with_the_reason(ws) -> None:
    workspace, _bus, _clock = ws
    await functions.started(workspace, APP, NB)
    with pytest.raises(executor.AppFunctionError, match="There is no lesson 99"):
        await _jenny(workspace, "unit", n=99)
    with pytest.raises(executor.AppFunctionError, match="Nothing to save"):
        await _jenny(workspace, "set_goal")


async def _notebook(workspace: Path, phase: str, copy: str | None = None) -> dict:
    """Una tappa scelta a mano sul foglio del percorso: la chiama il quaderno."""
    args = {"phase": phase, **({} if copy is None else {"copy": copy})}
    return (await executor.call_function(workspace, APP, "go_to", args, notebook=NB,
                                         by=executor.BY_NOTEBOOK))["result"]


async def test_the_path_says_the_lesson_and_the_board_shows_its_slips(ws) -> None:
    """Il percorso del quaderno e le schedine li dice l'app, dai dati del corso."""
    from jenny.apps import path_state

    workspace, _bus, _clock = ws
    await functions.started(workspace, APP, NB)
    home = wants._home(workspace, _app(workspace), NB)
    assert path_state.read_path(home)["now"] == {"id": "start"}
    assert path_state.shown(_app(workspace).manifest, home) == []
    await _jenny(workspace, "set_goal", why="A job in Munich", minutes=15)
    await _screen(workspace, "placement.add", upto=0)
    path = path_state.read_path(home)
    assert path["now"] == {"id": "lesson", "copy": "1"}
    assert len(path["phases"][2]["copies"]) == 33
    # Ogni scritta nella sua lingua, il passo compreso (il quaderno è in italiano).
    assert path["step"]["en"].startswith("lesson 1 of 33 · ") and "parole" not in path["step"]["en"]
    assert path["phases"][2]["name"]["id"]
    assert path_state.shown(_app(workspace).manifest, home) == ["oggi", "lezione"]


async def test_a_lesson_picked_ahead_counts_the_ones_before_as_known(ws) -> None:
    workspace, _bus, _clock = ws
    await functions.started(workspace, APP, NB)
    await _jenny(workspace, "set_goal", why="A job in Munich", minutes=15)
    from jenny.apps import path_state

    out = await _notebook(workspace, "lesson", "4")
    assert out["state"]["unit_n"] == 4
    home = wants._home(workspace, _app(workspace), NB)
    assert path_state.read_path(home)["now"] == {"id": "lesson", "copy": "4"}
    # Indietro non si torna, e la tappa di adesso non si sceglie due volte.
    for copy in ("2", "4"):
        with pytest.raises(executor.AppFunctionError) as refused:
            await _notebook(workspace, "lesson", copy)
        assert refused.value.status == 422
    # Jenny non sposta il corso: il nocciolo glielo rifiuta prima dell'app.
    with pytest.raises(executor.AppFunctionError) as jenny_tried:
        await _jenny(workspace, "go_to", phase="lesson", copy="5")
    assert jenny_tried.value.status == 403
