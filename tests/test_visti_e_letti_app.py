"""«Visti e letti» come app che conduce il quaderno: lo scaffale senza doppioni, le due
tappe, il consiglio della settimana al suo giorno, i titoli che Jenny non può riproporre.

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

SRC = Path(__file__).resolve().parents[1] / "catalog/jenny.visti-e-letti/payload"
NB = "visti"
APP = "visti-e-letti"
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
        self.now = datetime(2027, 1, 10, 9, 0, tzinfo=ZoneInfo(TZ))  # una domenica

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
                                   event={"kind": "wake", "id": "pick", "at": at})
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


async def test_the_start_greets_and_asks_for_their_taste(ws) -> None:
    workspace, bus, _clock = ws
    await functions.started(workspace, APP, NB)
    assert len(bus.sent) == 1 and "loved lately" in bus.sent[0].content
    guide = _guide(workspace)
    assert "First get to know their taste" in guide
    assert "No spoilers" in guide
    assert _wants(workspace) == {}, "nessun consiglio finché l'utente non dice di sì"


async def test_the_shelf_keeps_one_record_per_title(ws) -> None:
    workspace, _bus, _clock = ws
    out = await _jenny(workspace, "log", title="Il Padrino", kind="film", rating=4,
                       review="Un capolavoro, la scena del battesimo")
    assert out["record"]["status"] == "done", "un voto senza stato: l'ha finito"
    assert out["record"]["when"] == "2027-01-10"
    assert "ask once" not in json.dumps(out)
    # Lo stesso titolo scritto in un altro modo cambia quella riga.
    await _jenny(workspace, "log", title="il padrino ", kind="film", rating=5)
    rows = _rows(workspace, "titles")
    assert len(rows) == 1 and rows[0]["rating"] == 5 and rows[0]["stars"] == "★★★★★"
    assert rows[0]["review"].startswith("Un capolavoro"), "la recensione resta"
    # Un libro con lo stesso titolo è un'altra cosa.
    await _jenny(workspace, "log", title="Il padrino", kind="book")
    assert len(_rows(workspace, "titles")) == 2
    assert out["state"] == {"done": 1, "want": 0, "pick": out["state"]["pick"]}


async def test_a_finished_title_without_a_mark_asks_for_it_once(ws) -> None:
    workspace, _bus, _clock = ws
    out = await _jenny(workspace, "log", title="Dune", kind="film", status="done")
    assert "ask once how many stars, from 1 to 5" in json.dumps(out)
    out = await _jenny(workspace, "log", title="Severance", kind="series", status="want")
    assert "ask once" not in json.dumps(out)
    assert "`done` or `dropped`" in await _refused(
        workspace, "log", title="Severance", kind="series", status="want", rating=4)
    assert "YYYY-MM-DD" in await _refused(
        workspace, "log", title="Dune", kind="film", status="done", when="ieri")


async def test_saying_yes_to_the_weekly_pick_opens_the_diary(ws) -> None:
    workspace, _bus, _clock = ws
    await _jenny(workspace, "set_prefs", taste="Loves slow science fiction.")
    assert "First get to know" in _guide(workspace), "il gusto da solo non chiude la tappa"
    assert "Nothing to save" in await _refused(workspace, "set_prefs")
    out = await _jenny(workspace, "set_prefs", weekly=True)
    assert "every friday at 18:00, the next on 2027-01-15" in json.dumps(out)
    assert "the diary is open" in json.dumps(out)
    assert _wants(workspace)["pick"]["at"] == "2027-01-15T18:00"
    guide = _guide(workspace)
    assert "The diary is open" in guide and "slow science fiction" in guide
    # Un altro giorno e un'altra ora spostano il momento.
    await _jenny(workspace, "set_prefs", day="sunday", time="20:30")
    assert _wants(workspace)["pick"]["at"] == "2027-01-10T20:30", "oggi, l'ora non è passata"
    assert "HH:MM" in await _refused(workspace, "set_prefs", time="otto")
    # Un no lo toglie.
    await _jenny(workspace, "set_prefs", weekly=False)
    assert _wants(workspace) == {}


async def test_the_pick_wakes_jenny_with_what_they_loved(ws) -> None:
    workspace, _bus, clock = ws
    await _jenny(workspace, "log", title="Arrival", kind="film", rating=5)
    await _jenny(workspace, "log", title="Tenet", kind="film", rating=2)
    await _jenny(workspace, "log", title="Stoner", kind="book", status="want")
    await _jenny(workspace, "set_prefs", weekly=True, taste="Quiet science fiction.")
    clock.set("2027-01-15T18:00")
    outcome = await _wake(workspace, "2027-01-15T18:00")
    assert "Choose ONE title" in outcome.say
    assert 'They loved: ["Arrival (film, 5/5 stars)"]' in outcome.say
    assert "Tenet (film, 2/5 stars)" in outcome.say
    assert "Stoner (book)" in outcome.say and "Quiet science fiction" in outcome.say
    assert _wants(workspace)["pick"]["at"] == "2027-01-22T18:00", "il prossimo fra una settimana"
    # Anche se il momento scatta un attimo prima, non resta su quello di oggi.
    clock.set("2027-01-22T17:59")
    await _wake(workspace, "2027-01-22T18:00")
    assert _wants(workspace)["pick"]["at"] == "2027-01-29T18:00"


async def test_jenny_cannot_pick_what_they_know_or_pick_twice(ws) -> None:
    workspace, _bus, _clock = ws
    await _jenny(workspace, "log", title="Arrival", kind="film", rating=5)
    await _jenny(workspace, "set_prefs", weekly=True)
    assert "already finished or dropped" in await _refused(
        workspace, "suggest", title="arrival", kind="film", why="Lo amerai")
    out = await _jenny(workspace, "suggest", title="Moon", kind="film", by="Duncan Jones",
                       why="Fantascienza quieta, come Arrival")
    assert "Recorded as your pick" in json.dumps(out)
    assert "«Moon»" in out["state"]["pick"]
    assert "Your pick still waiting for an answer" in _guide(workspace)
    await _jenny(workspace, "suggest", title="Moon", kind="film", why="di nuovo")
    assert len(_rows(workspace, "picks")) == 1, "lo stesso consiglio due volte è uno"
    # Sì: va in lista, e la guida non lo aspetta più.
    out = await _jenny(workspace, "pick_answer", answer="yes")
    assert "on their list now" in json.dumps(out)
    listed = [r for r in _rows(workspace, "titles") if r["title"] == "Moon"]
    assert listed and listed[0]["status"] == "want" and listed[0]["by"] == "Duncan Jones"
    assert "waiting for an answer" not in _guide(workspace)
    assert "no pick waiting" in (await _refused(workspace, "pick_answer", answer="no")).lower()
    assert "already picked this title" in await _refused(
        workspace, "suggest", title="Moon", kind="film", why="ancora")
    # Un no resta scritto, e quel titolo non torna.
    await _jenny(workspace, "suggest", title="Solaris", kind="film", why="Lento e bello")
    out = await _jenny(workspace, "pick_answer", answer="no")
    assert "will not be picked again" in json.dumps(out)
    assert "already picked" in await _refused(
        workspace, "suggest", title="Solaris", kind="film", why="riprova")


async def test_logging_the_pick_counts_as_a_yes(ws) -> None:
    workspace, _bus, _clock = ws
    await _jenny(workspace, "suggest", title="Moon", kind="film", why="Per te")
    await _jenny(workspace, "log", title="Moon", kind="film", rating=4)
    assert _rows(workspace, "picks")[0]["answer"] == "yes"
    assert "waiting for an answer" not in _guide(workspace)


async def test_the_screen_edits_a_title_and_reads_its_refusals_in_italian(ws) -> None:
    workspace, _bus, _clock = ws
    first = (await _screen(workspace, "log", title="Dune", kind="film", status="done"))["record"]
    await _screen(workspace, "log", title="Stoner", kind="book", status="want")
    out = await _screen(workspace, "log", record=first["id"], title="Dune: Parte due",
                        kind="film", status="done", rating=4, review="")
    assert out["record"]["title"] == "Dune: Parte due" and len(_rows(workspace, "titles")) == 2
    with pytest.raises(executor.AppFunctionError) as twice:
        await _screen(workspace, "log", record=first["id"], title="Stoner", kind="book")
    assert "c'è già" in str(twice.value)
    with pytest.raises(executor.AppFunctionError) as mark:
        await _screen(workspace, "log", title="Stoner", kind="book", status="want", rating=3)
    assert "finito o lasciato" in str(mark.value)


async def test_the_path_has_two_steps_and_going_back_asks_again(ws) -> None:
    workspace, bus, _clock = ws
    await _jenny(workspace, "set_prefs", weekly=True)

    async def notebook(phase: str):
        return (await executor.call_function(workspace, APP, "go_to", {"phase": phase},
                                             notebook=NB, by=executor.BY_NOTEBOOK))["result"]

    await notebook("tastes")
    seen = _path(workspace)
    assert seen["path"]["now"] == {"id": "tastes"} and seen["show"] == ["diario"]
    assert _wants(workspace) == {}, "la scelta del consiglio si rifà"
    assert "moved the notebook by hand" in bus.sent[-1].content
    await notebook("diary")
    assert _path(workspace)["show"] == ["diario", "consiglio", "lista"]
    assert "have not been asked about the weekly pick" in _guide(workspace)
    with pytest.raises(executor.AppFunctionError) as here:
        await notebook("diary")
    assert here.value.status == 422
    with pytest.raises(executor.AppFunctionError) as jenny_tried:
        await _jenny(workspace, "go_to", phase="tastes")
    assert jenny_tried.value.status == 403


def test_the_manifest_says_only_what_the_code_names() -> None:
    manifest = json.loads((SRC / "app.json").read_text(encoding="utf-8"))
    code = (SRC / "run.py").read_text(encoding="utf-8")
    for name in manifest["functions"]:
        assert f"def {name}(ctx" in code, name
    named = set(re.findall(r'"([a-z_]+)"', code))
    for phrase in manifest["says"]:
        assert phrase in named or phrase.startswith("answered_"), phrase
    screen = (SRC / "app" / "index.html").read_text(encoding="utf-8")
    called = set(re.findall(r"jenny\.call\('([a-z_.]+)'", screen))
    known = set(manifest["functions"]) | {"state.query"} | {
        f"{c}.{op}" for c, spec in manifest["data"].items() for op in spec["ops"]}
    assert called and called <= known, called - known
