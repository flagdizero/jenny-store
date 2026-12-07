"""«Come sto» come app che conduce il quaderno: le sei tappe, il check-in della sera, il
«guardarsi indietro» alla sua data, i questionari contati dall'app, la seduta.

Gira dentro il runtime vero di Jenny (``JENNY_SRC``), dalla stessa porta che usa lei.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from tools.bottega import jenny as jenny_src

SRC = Path(__file__).resolve().parents[1] / "catalog/jenny.come-sto/payload"
NB = "come-sto"
APP = "come-sto"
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
    voice.bind(bus=_Bus())
    try:
        yield workspace, clock
    finally:
        voice.bind()
        if before is not None:
            paths.set_workspace_dir(str(before))


async def _jenny(workspace: Path, fn: str, **args):
    out = await executor.call_function(workspace, APP, fn, args, notebook=NB,
                                       by=executor.BY_JENNY)
    return out["result"]


async def _refused(workspace: Path, fn: str, **args) -> str:
    try:
        out = await executor.call_function(workspace, APP, fn, args, notebook=NB,
                                           by=executor.BY_JENNY)
    except Exception as exc:  # noqa: BLE001 - il rifiuto arriva come errore dell'esecutore
        return str(exc)
    return json.dumps(out)


async def _turn(workspace: Path) -> None:
    await functions.refresh(workspace, APP, force=True, notebook=NB, event="turn")


async def _wake(workspace: Path, which: str):
    app = manifest_mod.find_app(workspace, APP)
    fn = next(f for f in app.manifest.functions if "wake" in (f.on or ()))
    outcome = await functions.call(workspace, app, fn, {}, notebook=NB, unattended=True,
                                   event={"kind": "wake", "id": which})
    assert outcome.status == "ok", outcome.error
    await functions.save(workspace, app, outcome, notebook=NB)
    return outcome


def _card(workspace: Path) -> dict:
    path = workspace / "wikis" / NB / "apps" / APP / "data" / "card.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return next(r for r in reversed(rows) if r.get("id") == "card")


def _wants(workspace: Path) -> dict:
    app = manifest_mod.find_app(workspace, APP)
    return {w["id"]: w for w in wants.read(wants._home(workspace, app, NB))["wants"]}


def _guide(workspace: Path) -> str:
    return "\n".join(tell.tell_lines(workspace, NB))


async def _to_the_way(workspace: Path) -> None:
    await _jenny(workspace, "save", brings="I sleep badly", different="to rest",
                 checkin=True, checkin_time="21:30")
    await _jenny(workspace, "save", see_someone="not now")


async def test_the_first_step_closes_only_with_all_its_answers(ws) -> None:
    workspace, _clock = ws
    await _jenny(workspace, "where_are_we")
    assert "what brings them here" in _guide(workspace)
    out = await _jenny(workspace, "save", brings="I sleep badly", different="to rest")
    assert _card(workspace)["stage"] == "start"
    assert "evening check-in" in json.dumps(out)
    out = await _jenny(workspace, "save", checkin=True)
    assert _card(workspace)["stage"] == "start", "col sì manca ancora l'ora"
    assert "HH:MM" in json.dumps(out)
    out = await _jenny(workspace, "save", checkin_time="21:30")
    assert _card(workspace)["stage"] == "understand"
    assert "Understanding" in json.dumps(out)
    assert _wants(workspace)["checkin"]["at"] == "2027-01-10T21:30"
    assert "I sleep badly" in _guide(workspace)


async def test_a_field_of_another_step_and_a_bad_date_are_refused(ws) -> None:
    workspace, _clock = ws
    assert "you write only" in await _refused(workspace, "save", take_away="calm")
    await _to_the_way(workspace)
    assert _card(workspace)["stage"] == "way", "un «non ora» salta chi può aiutare"
    assert "YYYY-MM-DD" in await _refused(workspace, "save", look_back="in a month")


async def test_who_could_help_only_with_a_yes(ws) -> None:
    workspace, _clock = ws
    await _jenny(workspace, "save", brings="a", different="b", checkin=False)
    await _jenny(workspace, "save", see_someone="yes, let's see who")
    assert _card(workspace)["stage"] == "who"
    await _jenny(workspace, "save", who="family doctor", where="Studio Rossi", went="I know who")
    assert _card(workspace)["stage"] == "way"
    assert "checkin" not in _wants(workspace)


async def test_the_look_back_opens_on_its_day_and_another_stretch_goes_back(ws) -> None:
    workspace, clock = ws
    await _to_the_way(workspace)
    await _jenny(workspace, "save", look_back="2027-02-07", fixed_session=False)
    assert _wants(workspace)["lookback"]["at"] == "2027-02-07T10:00"
    assert _card(workspace)["stage"] == "way"
    clock.set("2027-02-07T10:00")
    outcome = await _wake(workspace, "lookback")
    assert _card(workspace)["stage"] == "lookback"
    assert "look back together" in (outcome.say or "")
    await _jenny(workspace, "save", go_on="another stretch")
    card = _card(workspace)
    assert card["stage"] == "way" and "look_back" not in card
    await _jenny(workspace, "save", look_back="2027-02-08")
    clock.set("2027-02-08T08:00")
    await _turn(workspace)
    assert _card(workspace)["stage"] == "lookback", "anche un turno, quel giorno, la apre"
    await _jenny(workspace, "save", go_on="close here")
    await _jenny(workspace, "save", take_away="I can ask", if_back="call Anna")
    assert _card(workspace)["stage"] == "done" and _wants(workspace) == {}
    assert "closed" in await _refused(workspace, "save", take_away="x")


async def test_the_evening_asks_only_when_today_has_no_check_in(ws) -> None:
    workspace, clock = ws
    # Le righe portano l'ora vera del nocciolo: qui l'orologio dell'app è quello vero.
    clock.now = datetime.now(ZoneInfo(TZ)).replace(hour=21, minute=30)
    await _to_the_way(workspace)
    outcome = await _wake(workspace, "checkin")
    assert "evening check-in" in (outcome.say or "")
    tomorrow = (clock.now + timedelta(days=1)).strftime("%Y-%m-%dT21:30")
    assert _wants(workspace)["checkin"]["at"] == tomorrow
    await _jenny(workspace, "checkin", mood=6, energy=4, sleep=7)
    assert not (await _wake(workspace, "checkin")).say


async def test_the_app_scores_the_questionnaire_and_counts_the_session(ws) -> None:
    workspace, clock = ws
    clock.now = datetime.now(ZoneInfo(TZ))
    out = await _jenny(workspace, "save_phq8", answers=[1, 2, 1, 0, 3, 1, 0, 2])
    assert "PHQ-8 10 · moderate" in json.dumps(out, ensure_ascii=False)
    out = await _jenny(workspace, "session_start")
    assert "Session open now" in json.dumps(out)
    # Le righe hanno l'ora al secondo: la seduta, qui, è cominciata dieci minuti fa.
    starts = workspace / "wikis" / NB / "apps" / APP / "data" / "session-starts.jsonl"
    row = json.loads(starts.read_text(encoding="utf-8").splitlines()[-1])
    row["ts"] = (datetime.now(ZoneInfo("UTC")) - timedelta(minutes=10)).isoformat(
        timespec="seconds")
    starts.write_text(json.dumps(row) + "\n", encoding="utf-8")
    await _jenny(workspace, "session_end")
    assert "Today's session is done" in await _refused(workspace, "session_start")


def test_the_manifest_says_only_what_the_code_names() -> None:
    manifest = json.loads((SRC / "app.json").read_text(encoding="utf-8"))
    code = (SRC / "run.py").read_text(encoding="utf-8")
    assert len(manifest["state"]["fields"]) <= 8
    for name in manifest["functions"]:
        assert f"def {name}(ctx" in code, name
    screen = (SRC / "app" / "index.html").read_text(encoding="utf-8")
    assert "jenny.action('readings')" not in screen


async def _notebook(workspace: Path, phase: str):
    """Una tappa scelta a mano sul foglio del percorso: la chiama il quaderno."""
    return (await executor.call_function(workspace, APP, "go_to", {"phase": phase},
                                         notebook=NB, by=executor.BY_NOTEBOOK))["result"]


def _path(workspace: Path) -> dict:
    path_state = jenny_src.module("jenny.apps.path_state")
    data_home = jenny_src.module("jenny.apps.data_home")
    manifest = jenny_src.module("jenny.apps.manifest")
    app = manifest.find_app(workspace, APP)
    home = data_home.readings_dir(workspace, app, NB)
    return {"path": path_state.read_path(home), "show": path_state.shown(app.manifest, home)}


async def test_the_path_follows_the_card_and_going_back_reopens_the_choice(ws) -> None:
    workspace, _clock = ws
    await _to_the_way(workspace)
    seen = _path(workspace)
    assert seen["path"]["now"] == {"id": "way"}
    assert [p["id"] for p in seen["path"]["phases"]][0] == "start"
    assert seen["show"] == ["oggi", "questionari"]
    # Indietro a «Capire»: la scelta su chi può aiutare si rifà.
    await _notebook(workspace, "understand")
    card = _card(workspace)
    assert card["stage"] == "understand" and "see_someone" not in card
    assert _path(workspace)["path"]["now"] == {"id": "understand"}
    # L'inizio non si rifà, e la tappa di adesso non si sceglie.
    for phase in ("start", "understand"):
        with pytest.raises(executor.AppFunctionError) as refused:
            await _notebook(workspace, phase)
        assert refused.value.status == 422
    # Jenny non sposta il percorso: il nocciolo glielo rifiuta prima dell'app.
    with pytest.raises(executor.AppFunctionError) as jenny_tried:
        await _jenny(workspace, "go_to", phase="way")
    assert jenny_tried.value.status == 403
