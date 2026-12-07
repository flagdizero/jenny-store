"""Il Viaggio come app che conduce il quaderno, dalla prima domanda al ritorno.

Gira dentro il runtime vero di Jenny (``JENNY_SRC``): le funzioni si chiamano dalla stessa
porta che usa lei, la guida è quella che leggerebbe a ogni turno. E i conti si confrontano
coi nove viaggi salvati dal motore di prima (``tests/golden/viaggio``): le stesse
scritture, rifatte con le funzioni dell'app, devono lasciare gli stessi dati, le stesse
somme, la stessa tappa e le stesse attese (momenti e posti), passo per passo.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from tools.bottega import jenny as jenny_src

SRC = Path(__file__).resolve().parents[1] / "catalog/jenny.viaggio/payload"
GOLDEN = Path(__file__).resolve().parent / "golden" / "viaggio"
NB = "lisbona"
APP = "viaggio"
TZ = "Europe/Rome"

executor = jenny_src.module("jenny.apps.executor")
tell = jenny_src.module("jenny.apps.tell")
voice = jenny_src.module("jenny.apps.voice")
functions = jenny_src.module("jenny.apps.functions")
wants = jenny_src.module("jenny.apps.wants")
places_book = jenny_src.module("jenny.places.book")
place = jenny_src.module("jenny.board.place")
paths = jenny_src.module("jenny.config.paths")
helpers = jenny_src.module("jenny.utils.helpers")
manifest_mod = jenny_src.module("jenny.apps.manifest")


def _lib():
    """Il ``lib`` dell'app, caricato con un nome suo: i test ne leggono le tabelle e ne
    usano i conti per guardare i dati come li guarda l'app."""
    name = "viaggio_lib"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            name, SRC / "lib" / "__init__.py", submodule_search_locations=[str(SRC / "lib")])
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return {part: importlib.import_module(f"{name}.{part}")
            for part in ("shape", "book", "moments", "path")}


LIB = _lib()
shape, book_mod, moments, trip_path = LIB["shape"], LIB["book"], LIB["moments"], LIB["path"]


class _Bus:
    def __init__(self) -> None:
        self.sent: list = []

    async def publish_inbound(self, msg) -> None:
        self.sent.append(msg)


class _Clock:
    """L'orologio delle funzioni dell'app, spostabile: un viaggio vive di date."""

    def __init__(self) -> None:
        self.now = datetime(2027, 1, 10, 9, 0, tzinfo=ZoneInfo(TZ))

    def __call__(self) -> datetime:
        return self.now

    def set(self, text: str) -> None:
        self.now = datetime.fromisoformat(text).replace(tzinfo=ZoneInfo(TZ))


async def _locate(name: str, near: str | None = None) -> dict:
    """Una mappa finta e ferma, la stessa dei viaggi salvati: ogni nome ha il suo punto."""
    digest = hashlib.sha256(f"{name}|{near or ''}".lower().encode()).digest()
    lat = 35 + digest[0] / 255 * 15 + digest[1] / 25500
    lng = -9 + digest[2] / 255 * 30 + digest[3] / 25500
    return {"lat": round(lat, 5), "lng": round(lng, 5), "name": name, "address": "",
            "kind": "", "tz": TZ}


@pytest.fixture
def ws(tmp_path: Path, monkeypatch):
    try:
        before = paths.get_workspace_path()
    except RuntimeError:  # nessun workspace prima di questo test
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
    places_book.bind(locate=_locate)
    try:
        yield workspace, bus, clock
    finally:
        voice.bind()
        places_book.bind()
        if before is not None:
            paths.set_workspace_dir(str(before))


async def _jenny(workspace: Path, fn: str, **args):
    out = await executor.call_function(workspace, APP, fn, args, notebook=NB,
                                       by=executor.BY_JENNY)
    return out["result"]


async def _button(workspace: Path, fn: str, **args):
    return (await executor.call_function(workspace, APP, fn, args, notebook=NB))["result"]


async def _go_to(workspace: Path, phase: str, copy: str | None = None):
    """Una tappa scelta a mano sul foglio del percorso: la chiama il quaderno."""
    args = {"phase": phase, **({} if copy is None else {"copy": copy})}
    return (await executor.call_function(workspace, APP, "go_to", args, notebook=NB,
                                         by=executor.BY_NOTEBOOK))["result"]


async def _turn(workspace: Path) -> None:
    """La fine di un turno della chat: l'app rifà guida e attese sull'ora di adesso."""
    await functions.refresh(workspace, APP, force=True, notebook=NB, event="turn")


async def _event(workspace: Path, kind: str, event: dict):
    """Un momento che scatta, o un arrivo: il nocciolo chiama la funzione che lo ascolta."""
    app = manifest_mod.find_app(workspace, APP)
    fn = next(f for f in app.manifest.functions if kind in (f.on or ()))
    outcome = await functions.call(workspace, app, fn, {}, notebook=NB, unattended=True,
                                   event={"kind": kind, **event})
    assert outcome.status == "ok", outcome.error
    await functions.save(workspace, app, outcome, notebook=NB)
    return outcome


def _data(workspace: Path) -> Path:
    return workspace / "wikis" / NB / "apps" / APP / "data"


def _rows(workspace: Path, name: str) -> list[dict]:
    path = _data(workspace) / f"{name}.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _wants(workspace: Path) -> list[dict]:
    app = manifest_mod.find_app(workspace, APP)
    home = wants._home(workspace, app, NB)
    return wants.read(home)["wants"]


class _Ctx:
    """Quanto basta di ``ctx`` per rileggere i dati dai file come li legge l'app."""

    def __init__(self, workspace: Path) -> None:
        self.workspace = workspace

    def data(self, name: str):
        rows = _rows(self.workspace, name)

        class _Coll:
            def all(self):  # noqa: A003
                return rows

        return _Coll()


def _book(workspace: Path):
    return book_mod.Book.load(_Ctx(workspace))


def _guide(workspace: Path) -> str:
    return "\n".join(tell.tell_lines(workspace, NB))


ALL = {"where": ["Lisbon"], "people": 2, "who": "two sisters", "nights": 2, "when": "mid March",
       "likes": ["food", "walks"], "budget": 600}
DAYS = [{"town": "Lisbon", "sleep_in": "Lisbon", "see": ["Alfama", "Belem Tower"]},
        {"town": "Lisbon", "sleep_in": "Lisbon", "see": ["Sintra"]}]
OUT = {"by": "plane", "from_place": "Rome Fiumicino", "to_place": "Lisbon Airport",
       "departure": "2027-03-12T08:00", "arrival": "2027-03-12T10:30", "number": "TP831",
       "price": 120}
BACK = {"by": "plane", "from_place": "Lisbon Airport", "to_place": "Rome Fiumicino",
        "departure": "2027-03-14T18:00", "arrival": "2027-03-14T22:00", "price": 130}


async def _booked(workspace: Path) -> None:
    """Un viaggio a Lisbona fino alle prenotazioni fatte: due notti, tre giorni."""
    await functions.started(workspace, APP, NB)
    await _jenny(workspace, "save_travellers", **ALL)
    await _jenny(workspace, "write_days", days=DAYS)
    await _button(workspace, "confirm_days")
    await _jenny(workspace, "book_trip", leg="outbound", **OUT)
    await _jenny(workspace, "book_trip", leg="return", **BACK)
    await _jenny(workspace, "set_day", item=3, town="Lisbon", see=["LX Factory"])
    await _jenny(workspace, "book_hotel", item=1, address="Rua Augusta 100", price=300,
                 state="done")
    out = await _jenny(workspace, "days_fit")
    assert "trip is now in step \"Getting ready\"" in "\n".join(out["answer"])


def test_the_manifest_loads_and_every_sentence_is_used() -> None:
    app = manifest_mod.load_app(SRC)
    assert not app.broken, app.error
    assert app.manifest.conducts and app.manifest.lives == "notebook"
    code = "".join(p.read_text() for p in [SRC / "run.py", *sorted((SRC / "lib").glob("*.py"))])
    # Alcune frasi hanno il nome composto: una per tappa, una per oggetto.
    made = {"i_" + s["key"] for s in shape.STAGES} | {
        prefix + key for key in shape.OBJECTS for prefix in ("ask_", "rule_", "ask_again_")}
    unused = [key for key in app.manifest.says if f'"{key}"' not in code and key not in made]
    assert unused == [], "una frase che nessuno dice è rimasta nel manifest"
    wanted = {"i_" + s["key"] for s in shape.STAGES}
    assert wanted <= set(app.manifest.says), wanted - set(app.manifest.says)
    for task in shape.TASK:
        assert task in shape.DOES, f"il momento {task} non ha un testo"


async def test_placed_on_a_notebook_it_opens_the_conversation(ws) -> None:
    workspace, bus, _clock = ws
    await functions.started(workspace, APP, NB)
    assert len(bus.sent) == 1 and "ask the first question" in bus.sent[0].content
    lines = tell.tell_lines(workspace, NB)
    assert lines[0] == "[App «Trip» (`viaggio`), which runs this notebook — not the user]"
    assert lines[1] == "- Trip, step 1 of 9: \"Planning\"."
    assert 'Next: ask the user for "Where are you going?". Ask only that, one question.' \
        in "\n".join(lines)


async def test_one_answer_at_a_time_then_the_step_closes_by_itself(ws) -> None:
    workspace, _bus, _clock = ws
    out = await _jenny(workspace, "save_travellers", where=["Lisbon"])
    assert out["answer"][0] == "Saved."
    assert 'Next: ask the user for "How many of you?"' in "\n".join(out["answer"])
    assert out["answer"][-1].startswith("Now reply to the user")
    assert out["state"]["step"] == "Planning" and out["state"]["n"] == 1
    rest = {k: v for k, v in ALL.items() if k != "where"}
    out = await _jenny(workspace, "save_travellers", **rest)
    text = "\n".join(out["answer"])
    assert 'That closed the step: the trip is now in step "Itinerary".' in text
    assert "The list does not exist yet" in text and "internal step" in text
    assert "Now reply to the user" not in text, "prima c'è un passo che fa da sola"
    assert out["state"]["n"] == 2


async def test_a_step_left_behind_is_asked_again_twice_at_most(ws) -> None:
    """Jenny ha chiuso la scheda e non ha scritto i giorni: a fine turno l'app la sveglia,
    senza far ripetere l'utente; dopo due volte aspetta il prossimo messaggio."""
    workspace, bus, _clock = ws
    await _turn(workspace)
    assert bus.sent == [], "mentre si fanno le domande non c'è niente da richiedere"
    await _jenny(workspace, "save_travellers", **ALL)
    for _ in range(4):
        await _turn(workspace)
    assert len(bus.sent) == 2 and "internal step of the trip is still to do" in bus.sent[0].content
    await _jenny(workspace, "write_days", days=DAYS)
    await _turn(workspace)
    assert len(bus.sent) == 2, "coi giorni scritti non c'è più niente da richiedere"


async def test_the_days_wait_for_the_users_confirm_button(ws) -> None:
    workspace, bus, _clock = ws
    await _jenny(workspace, "save_travellers", **ALL)
    out = await _jenny(workspace, "write_days", days=DAYS)
    assert "presses the Confirm button" in "\n".join(out["answer"])
    with pytest.raises(executor.AppFunctionError, match="not when you call this"):
        await _jenny(workspace, "confirm_days")
    assert out["state"]["n"] == 2
    out = await _button(workspace, "confirm_days")
    assert out["state"]["step"] == "Bookings"
    assert len(bus.sent) == 1 and "pressed Confirm on the itinerary" in bus.sent[0].content
    assert 'Trip, step 3 of 9: "Bookings".' in _guide(workspace)


async def test_a_wrong_write_is_refused_with_what_to_do(ws) -> None:
    workspace, _bus, _clock = ws
    with pytest.raises(executor.AppFunctionError, match="belongs to another step"):
        await _jenny(workspace, "write_todo", items=[{"what": "Passport"}])
    with pytest.raises(executor.AppFunctionError, match="whole number above zero"):
        await _jenny(workspace, "save_travellers", nights=0)
    await _jenny(workspace, "save_travellers", **ALL)
    with pytest.raises(executor.AppFunctionError, match="There is no day 9|no item 9"):
        await _jenny(workspace, "set_day", item=9, town="Porto")
    await _jenny(workspace, "write_days", days=DAYS)
    await _jenny(workspace, "set_day", item=2, see=["Sintra", "Cascais"])
    assert [d["see"] for d in sorted(_rows(workspace, "days"), key=lambda d: d["n"])][1] == \
        ["Sintra", "Cascais"]
    with pytest.raises(executor.AppFunctionError, match="must be (exactly )?one of"):
        await _jenny(workspace, "book_trip", leg="outbound", by="rocket")


async def test_what_is_put_off_stays_on_a_list(ws) -> None:
    workspace, _bus, _clock = ws
    await _jenny(workspace, "to_decide", what="Dinner on the first night", by="2027-03-10")
    await _jenny(workspace, "to_decide", what="Rent a car?")
    assert '"what": "Rent a car?"' in _guide(workspace)
    await _jenny(workspace, "decided", item=2, state="skipped")
    text = _guide(workspace)
    assert "Rent a car?" not in text and "Dinner on the first night" in text
    due = [w for w in _wants(workspace) if w["id"].startswith("p:")]
    assert [w["at"] for w in due] == ["2027-03-09T10:00"], "si richiama la mattina della vigilia"


async def test_the_bookings_make_dates_stays_and_sums(ws) -> None:
    """Jenny scrive i biglietti; le date dei giorni, il giorno di partenza, l'albergo per
    tratto e i conti li fa il codice."""
    workspace, _bus, _clock = ws
    await functions.started(workspace, APP, NB)
    await _jenny(workspace, "save_travellers", **ALL)
    await _jenny(workspace, "write_days", days=DAYS)
    await _button(workspace, "confirm_days")
    await _jenny(workspace, "book_trip", leg="outbound", **OUT)
    out = await _jenny(workspace, "book_trip", leg="return", **BACK)
    text = "\n".join(out["answer"])
    assert "The app added item 3 at the end of the days" in text and "internal step" in text
    days = sorted(_rows(workspace, "days"), key=lambda d: d["n"])
    assert [d.get("date") for d in days] == ["2027-03-12", "2027-03-13", "2027-03-14"]
    assert days[2].get("closing") is True
    out = await _jenny(workspace, "set_day", item=3, town="Lisbon", sleep_in="Lisbon")
    assert "REJECTED" in out["answer"][0] and "must stay empty" in out["answer"][0]
    out = await _jenny(workspace, "set_day", item=3, town="Lisbon", see=["LX Factory"])
    text = "\n".join(out["answer"])
    assert "To work on now: the hotels" in text and '"from_day": "2027-03-12"' in text
    hotel = _rows(workspace, "hotels")[0]
    assert (hotel["town"], hotel["from_day"], hotel["to_day"]) == \
        ("Lisbon", "2027-03-12", "2027-03-14")
    out = await _jenny(workspace, "book_hotel", item=1, address="Rua Augusta 100", price=300,
                       state="done")
    text = "\n".join(out["answer"])
    assert "«Costs» › Total = 800" in text and "Left of the budget per person = 200" in text
    assert "These days contain a move with a real time" in text


async def test_the_moments_are_chosen_by_jenny_and_judged_by_the_app(ws) -> None:
    workspace, _bus, clock = ws
    await _booked(workspace)
    await _jenny(workspace, "write_todo", items=[{"what": "Passport"}])
    out = await _jenny(workspace, "set_todo", item=1, state="done")
    text = "\n".join(out["answer"])
    assert 'now in step "Check-in"' in text and "asks nothing before" in text
    assert '"task": "check_in"' in text, "il piano si chiede nella stessa risposta"
    with pytest.raises(executor.AppFunctionError, match="is in the past"):
        await _jenny(workspace, "plan_moments",
                     entries=[{"task": "check_in", "at": "2027-01-01T10:00"}])
    out = await _jenny(workspace, "plan_moments",
                       entries=[{"task": "check_in", "at": "2027-03-10T09:00"}])
    assert "Scheduled" in out["answer"][0] and "1 d 23 h before" in out["answer"][1]
    ids = {w["id"]: w for w in _wants(workspace)}
    assert ids["t:checkin:check_in"]["at"] == "2027-03-10T09:00"
    assert ids["x:checkin:1"]["at"] == "2027-03-11T14:00", "18 ore prima del volo"
    # Il momento viene: Jenny parla, e siccome è un momento che torna il prossimo si richiede.
    clock.set("2027-03-10T09:00")
    outcome = await _event(workspace, "wake", {"id": "t:checkin:check_in",
                                               "at": "2027-03-10T09:00"})
    assert "Remind the user to check in online" in outcome.say
    assert "need a new time" in _guide(workspace)
    out = await _jenny(workspace, "check_in", done=True)
    assert 'now in step "The day before leaving"' in "\n".join(out["answer"])


async def test_the_day_of_leaving_runs_on_time_and_place(ws) -> None:
    workspace, bus, clock = ws
    await _booked(workspace)
    clock.set("2027-03-12T00:00")
    await _go_to(workspace, "leaving")
    assert "moved the trip by hand" in bus.sent[-1].content
    await wants.look(workspace, APP, NB)
    await _turn(workspace)
    ids = {w["id"]: w for w in _wants(workspace)}
    assert ids["x:leaving:0"]["place"] == "Lisbon Airport"
    assert ids["x:leaving:1"] == {"id": "x:leaving:1", "at": "2027-03-12T11:30", "zone": TZ,
                                  "label": "→ Just arrived"}
    assert ids["t:leaving:jet_lag"]["place"] == "Rome Fiumicino"
    assert ids["t:leaving:gate"]["at"] == "2027-03-12T05:00", "tre ore prima, poi ogni mezz'ora"
    with pytest.raises(executor.AppFunctionError) as refused:
        await _jenny(workspace, "plan_moments", entries=[
            {"task": "wake_up", "at": "2027-03-12T06:30"},
            {"task": "to_departure", "at": "2027-03-12T05:40"}])
    assert "at least 180 minutes before «Outbound › Departure»" in str(refused.value)
    assert "must be later than task wake_up" in str(refused.value)
    await _jenny(workspace, "plan_moments", entries=[
        {"task": "wake_up", "at": "2027-03-12T04:30"},
        {"task": "to_departure", "at": "2027-03-12T05:10"}])
    ids = {w["id"]: w for w in _wants(workspace)}
    assert ids["t:leaving:wake_up"]["at"] == "2027-03-12T04:30"
    # Il volo si sposta: i momenti scelti per quello di prima tornano da scegliere.
    out = await _jenny(workspace, "book_trip", leg="outbound", departure="2027-03-12T09:30",
                       arrival="2027-03-12T12:00")
    assert "These days contain a move with a real time" in "\n".join(out["answer"])
    out = await _jenny(workspace, "days_fit")  # prima i giorni sugli orari nuovi, poi i momenti
    assert "need a new time" in "\n".join(out["answer"])
    assert "t:leaving:wake_up" not in {w["id"] for w in _wants(workspace)}


async def test_an_arrival_moves_the_trip_and_says_what_was_due_there(ws) -> None:
    workspace, _bus, clock = ws
    await _booked(workspace)
    clock.set("2027-03-12T09:00")
    await _go_to(workspace, "leaving")
    outcome = await _event(workspace, "arrive", {"id": "t:leaving:jet_lag",
                                                 "place": "Rome Fiumicino", "also": []})
    assert "they are at \"Rome Fiumicino\"" in outcome.say and "jet lag" in outcome.say
    assert "t:leaving:jet_lag" not in {w["id"] for w in _wants(workspace)}
    clock.set("2027-03-12T10:40")
    outcome = await _event(workspace, "arrive", {"id": "x:leaving:0", "place": "Lisbon Airport",
                                                 "also": [], "said": True})
    assert 'the trip is now in step "Just arrived"' in outcome.say
    assert "Greet the user in the local language." in outcome.say
    run = next(r for r in _rows(workspace, "trip") if r["id"] == "run")
    assert run["stage"] == "arrived" and run["last"]["said"] is True
    # La fine del giorno porta al primo giorno del viaggio; lì i posti da vedere aspettano.
    clock.set("2027-03-13T00:00")
    outcome = await _event(workspace, "wake", {"id": "x:arrived:1", "at": "2027-03-13T00:00"})
    assert 'now it is step "A day of the trip"' in outcome.say
    run = next(r for r in _rows(workspace, "trip") if r["id"] == "run")
    assert (run["stage"], run["copy"]) == ("day", 1), "il giorno di oggi, non il primo"
    assert {w["place"] for w in _wants(workspace) if w["id"].startswith("t:day-1:explain")} \
        == {"Sintra"}


# ── gli stessi viaggi del motore di prima ────────────────────────────────────

OBJECT = {"Travellers": "travellers", "To decide": "decide", "Days": "days",
          "Outbound": "outbound", "Return": "return", "Hotels": "hotels",
          "Transfers": "transfers", "Costs": "costs", "To sort out": "todo",
          "Check-in": "checkin"}
STAGE_OF = {"x62": "planning", "x63": "itinerary", "x64": "bookings", "x66": "ready",
            "x68": "checkin", "x70": "eve", "x73": "leaving", "x77": "arrived", "x79": "day",
            "x83": "return"}
TASK_OF = {"x65": "next_open", "x67": "check_in", "x69": "recap", "x54": "wake_up",
           "x55": "to_departure", "x71": "gate", "x72": "jet_lag", "x74": "greet",
           "x75": "to_hotel", "x76": "at_hotel", "x56": "day_wake", "x57": "go",
           "x78": "explain", "x58": "evening", "x59": "ret_wake", "x60": "ret_go",
           "x80": "ret_explain", "x61": "ret_departure", "x81": "ret_gate",
           "x82": "welcome_back"}

# Quel che l'app fa diversamente dal motore di prima, col motivo: (registro, passo).
DIFFERENT = {
    ("scritture-sbagliate", 3): "one place given as text instead of a list of one is taken "
                                "as that list: refusing it cost a turn for nothing",
}
# Le scritture che con le funzioni dell'app non si possono nemmeno dire.
UNSAYABLE = "no function of the app writes that: the wrong write cannot be made at all"


def _trips() -> list[str]:
    return sorted(p.stem for p in GOLDEN.glob("*.json"))


def _keys(obj: str, fields: dict | None) -> dict:
    return {shape.by_label(obj, label)["key"]: value for label, value in (fields or {}).items()}


def _together(writes: list[dict]) -> list[dict]:
    """Più giorni scritti nello stesso colpo restano un colpo solo (``set_days``)."""
    days = [w for w in writes if w.get("object") == "Days" and "item" in w]
    if len(days) < 2:
        return writes
    rest = [w for w in writes if w not in days]
    return [{"object": "Days", "several": days}, *rest]


async def _replay(workspace: Path, write: dict) -> dict | None:
    """Una scrittura del motore di prima, detta con la funzione dell'app che le corrisponde.
    Torna ``None`` per quelle che l'app non ha modo di dire."""
    obj = OBJECT.get(write.get("object"))
    if obj is None:
        return None
    fields = _keys(obj, write.get("fields"))
    state = {"state": write["state"]} if write.get("state") else {}

    def items() -> list[dict]:
        return [{**_keys(obj, raw.get("fields")),
                 **({"state": raw["state"]} if raw.get("state") else {})}
                for raw in write["items"]]

    if obj == "travellers":
        return await _jenny(workspace, "save_travellers", **fields,
                            **({"note": write["note"]} if write.get("note") else {}))
    if obj in ("outbound", "return"):
        return await _jenny(workspace, "book_trip", leg=obj, **fields)
    if obj == "checkin":
        return await _jenny(workspace, "check_in", **fields)
    if obj == "decide":
        if "add" in write:
            return await _jenny(workspace, "to_decide", **_keys(obj, write["add"]["fields"]))
        return await _jenny(workspace, "decided", item=write["item"], **fields, **state)
    if obj == "days":
        if "items" in write:
            return await _jenny(workspace, "write_days", days=items())
        if "several" in write:
            return await _jenny(workspace, "set_days", days=[
                {"item": one["item"], **_keys(obj, one.get("fields"))}
                for one in write["several"]])
        return await _jenny(workspace, "set_day", item=write["item"], **fields)
    if obj == "hotels":
        if "items" in write:
            return None
        # I campi che scrive il codice (città, dal, al) l'app non li prende nemmeno.
        fields = {k: v for k, v in fields.items() if k in ("address", "price")}
        if not fields and not state:
            return {"answer": ["nothing of the user's to write"]}
        return await _jenny(workspace, "book_hotel", item=write["item"], **fields, **state)
    if obj == "transfers":
        if "items" in write:
            return await _jenny(workspace, "write_transfers", transfers=items())
        return await _jenny(workspace, "set_transfer", item=write["item"], **fields, **state)
    if obj == "todo":
        if "items" in write:
            return await _jenny(workspace, "write_todo", items=items())
        return await _jenny(workspace, "set_todo", item=write["item"], **fields, **state)
    return None


def _view(book, key: str) -> dict:
    """Un oggetto come lo mostrava il motore di prima: i campi con le etichette."""
    obj = shape.OBJECTS[key]
    if obj["kind"] == shape.FORM:
        return {"fields": book.labelled(key, book.fields(key)), "note": book.d[key]["note"]}
    return {"items": [
        {"n": i + 1, "fields": book.labelled(key, item["fields"]),
         **({} if obj["confirm"] else {"state": item["state"]}),
         **({"added by the app": True} if item.get("closing") else {})}
        for i, item in enumerate(book.items(key))]}


def _ms(text: str, zone: str | None = None) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=ZoneInfo(zone or TZ)).timestamp()
               * 1000)


def _want_id(key: str) -> str:
    """La chiave di un job del motore di prima → l'id di quel che l'app aspetta."""
    parts = key.split(":")
    if parts[0] == "point":
        return f"p:{parts[2]}:{parts[3]}"
    stage, _, number = parts[1].partition("#")
    where = STAGE_OF[stage] + (f"-{number}" if number else "")
    if parts[0] == "exit":
        return f"x:{where}:{parts[2]}"
    return f"t:{where}:{TASK_OF[parts[2]]}" + (f":{parts[3]}" if len(parts) > 3 else "")


def _same_jobs(theirs: dict, mine: list[dict], now: datetime, where: str) -> None:
    """Le attese dell'app sono i job che voleva il motore: stessi momenti, stessi posti.

    Tre cose sono diverse apposta (la terza: il momento che prepara la guida del viaggio). Un controllo a cadenza («guarda il gate ogni mezz'ora»)
    e un momento di ogni giorno erano job ricorrenti; per l'app sono un momento solo, il
    prossimo, e quando viene lei dà il seguente. E i posti delle tappe a venire stanno
    nell'elenco senza zona (``armed: false``): si cercano sulla mappa in anticipo.
    """
    # La guida del viaggio non c'era nel motore di prima: il suo momento di ogni giorno
    # (prepararla a casa, finché le manca un posto) è in più apposta.
    mine = [w for w in mine if not w["id"].endswith(":prepare_guide")]
    by_id = {w["id"]: w for w in mine}
    ahead = [w for w in mine if w["id"].startswith("l:")]
    assert all(w.get("armed") is False for w in ahead), where
    wanted = {_want_id(key): job for key, job in theirs.items()}
    assert set(by_id) - {w["id"] for w in ahead} == set(wanted), where
    now_ms = int(now.timestamp() * 1000)
    for want_id, job in wanted.items():
        want = by_id[want_id]
        if job["kind"] == "zone":
            assert want["place"] == job["zone_name"], (where, want_id)
            assert want.get("armed") is not False, (where, want_id)
            if job.get("until_ms") is not None:
                assert _ms(want["until"], want.get("zone")) == job["until_ms"], (where, want_id)
            else:
                assert "until" not in want, (where, want_id)
        elif job["kind"] == "every":
            at, stop = _ms(want["at"], want.get("zone")), job["until_ms"]
            assert now_ms < at < stop and (stop - at) % job["every_ms"] == 0, (where, want_id)
            continue
        elif job["kind"] == "cron":
            minute, hour = job["expr"].split()[:2]
            at = datetime.fromisoformat(want["at"])
            assert (at.hour, at.minute) == (int(hour), int(minute)), (where, want_id)
            assert timedelta(0) < at - now.replace(tzinfo=None) <= timedelta(days=1), where
            continue
        else:
            at = _ms(want["at"], want.get("zone"))
            if job["at_ms"] <= now_ms + 2000:
                # Già dovuto: il motore lo metteva due secondi dopo adesso, l'app adesso
                # (e «adesso» non ha un fuso da tenere fermo).
                assert at <= now_ms + 2000, (where, want_id)
                continue
            else:
                assert at == job["at_ms"], (where, want_id)
        assert bool(want.get("zone")) == bool(job.get("fixed")), (where, want_id)


@pytest.mark.parametrize("name", _trips())
async def test_the_same_writes_make_the_same_trip(ws, name: str) -> None:
    """Un viaggio salvato dal motore di prima, rifatto passo per passo con le funzioni
    dell'app: dopo ogni passo i dati, i conti, la tappa, il passo interno e le attese
    sono gli stessi."""
    workspace, _bus, clock = ws
    log = json.loads((GOLDEN / f"{name}.json").read_text(encoding="utf-8"))
    clock.set("2027-01-10T09:00")
    seen: dict = {}
    skipped: set[str] = set()
    for index, entry in enumerate(log):
        where = f"{name} #{index} {entry['do']}"
        do, payload = entry["do"], entry["with"]
        ok, said = True, ""
        if do == "activate":
            await functions.started(workspace, APP, NB)
        elif do == "clock":
            clock.set(payload)
        elif do == "confirm":
            await _button(workspace, "confirm_days")
        elif do == "set_phase":
            await _go_to(workspace, STAGE_OF[payload[0]],
                         None if payload[1] is None else str(payload[1] + 1))
        elif do == "write" and not payload:
            await _jenny(workspace, "days_fit")
        elif do == "write":
            for write in _together(payload):
                try:
                    out = await _replay(workspace, write)
                except executor.AppFunctionError as exc:
                    ok = False
                    said = str(exc)
                    continue
                if out is None:
                    if entry["ok"]:
                        skipped.add(OBJECT.get(write.get("object"), "?"))  # i conti: li fa il codice
                    else:
                        ok = False  # UNSAYABLE
                elif str(out["answer"][0]).startswith("REJECTED"):
                    ok = False
                    said = out["answer"][0]
            if (name, index) in DIFFERENT:
                assert ok and not entry["ok"], where
                continue
            assert ok == entry["ok"], f"{where}: {said}"
        # Il posto di ogni attesa si cerca sulla mappa, come faceva il motore prima di
        # volere i suoi job, e l'app rifà le attese sull'ora di adesso.
        await wants.look(workspace, APP, NB)
        await _turn(workspace)
        after = entry["after"]
        seen.update(after["objects"])
        book = _book(workspace)
        run = book.run
        assert run["status"] == {"active": "active", "done": "done"}[after["status"]], where
        assert (run["stage"], run["copy"]) == (STAGE_OF.get(after["phase"]), after["copy"]), where
        for label, theirs in seen.items():
            key = OBJECT[label]
            mine = _view(book, key)
            if (name, 3) in DIFFERENT and name == "scritture-sbagliate" and key == "days":
                continue  # i giorni presi al passo 3 restano diversi finché non si riscrivono
            assert mine == theirs, f"{where}: {label}"
        sums = book.sums_lines()
        assert ("- " + "\n- ".join(sums) if sums else "") == after["sums"], where
        assert (run["step"] or {}).get("kind") == after["step"], where
        assert run["plans"] == after["plans"], where
        _same_jobs(after["jobs"], _wants(workspace), clock.now, where)
    assert skipped <= {"costs"}, f"{UNSAYABLE}: {skipped}"


def test_the_screen_and_the_notes_name_only_what_the_app_has() -> None:
    """Lo schermo chiama, e ``AGENT.md`` nomina, solo funzioni e collezioni dichiarate:
    un nome cambiato in ``app.json`` e dimenticato qui sarebbe un tasto che non fa niente."""
    import re

    manifest = json.loads((SRC / "app.json").read_text(encoding="utf-8"))
    screen = (SRC / "app" / "index.html").read_text(encoding="utf-8")
    called = set(re.findall(r"jenny\.call\(\s*'([a-z_]+)'", screen))
    assert called == {"confirm_days"}, "la tappa si cambia dal quaderno, non dallo schermo"
    assert called <= set(manifest["functions"])
    listed = re.search(r"\[('[a-z]+'(?:,\s*)?)+\]\s*\.map\(\(name\) => jenny\.call\(name \+ "
                       r"'\.query'\)", screen)
    assert listed is not None
    for name in re.findall(r"'([a-z]+)'", listed.group(0).split("]")[0]):
        assert "query" in manifest["data"][name]["ops"], name
    assert re.findall(r"const STAGES = \[([^\]]+)\]", screen)[0].replace("\n", "").replace(
        " ", "").replace("'", "").split(",") == [s["key"] for s in shape.STAGES]
    notes = (SRC / "AGENT.md").read_text(encoding="utf-8")
    named = set(re.findall(r"`([a-z_]+)`", notes)) - {"use_app"}
    assert named and named <= set(manifest["functions"]), named - set(manifest["functions"])


async def test_the_path_follows_the_trip_and_the_slips_of_past_stages_stay(ws) -> None:
    """Il percorso del quaderno e le schedine della bacheca li dice l'app: la schedina della
    tappa per prima, e quelle delle tappe già passate restano."""
    from jenny.apps import path_state
    from jenny.apps.data_home import readings_dir

    workspace, _bus, clock = ws
    await _booked(workspace)
    app = manifest_mod.find_app(workspace, APP)
    home = readings_dir(workspace, app, NB)
    path = path_state.read_path(home)
    assert [p["id"] for p in path["phases"]] == [s["key"] for s in shape.STAGES]
    assert path["phases"][0]["name"] == {"it": "Chi parte", "en": "Who travels"}
    assert path["now"]["id"] == _book(workspace).run["stage"]
    assert path_state.shown(app.manifest, home) == trip_path.show(_book(workspace))
    clock.set("2027-03-13T09:00")
    await _go_to(workspace, "day", "2")
    path = path_state.read_path(home)
    assert path["now"] == {"id": "day", "copy": "2"}
    assert "day 2 of" in str(path["step"])
    assert path_state.shown(app.manifest, home) == [
        "oggi", "prenotazioni", "preparativi", "itinerario", "chi"]
    passages = path_state.read_passages(home)
    assert passages[-1]["to"] == {"id": "day", "copy": "2"} and passages[-1]["by"] == "notebook"


async def test_only_the_notebook_moves_the_trip_and_a_no_is_for_the_user(ws) -> None:
    workspace, _bus, _clock = ws
    await _booked(workspace)
    with pytest.raises(executor.AppFunctionError) as jenny_tried:
        await _jenny(workspace, "go_to", phase="leaving")
    assert jenny_tried.value.status == 403
    here = _book(workspace).run["stage"]
    with pytest.raises(executor.AppFunctionError) as refused:
        await _go_to(workspace, here)
    assert refused.value.status == 422
    assert trip_path.REFUSE["here"]["it"] in str(refused.value) \
        or trip_path.REFUSE["here"]["en"] in str(refused.value)



# ── la guida del viaggio: si cerca a casa, si racconta sul posto ─────────────

SINTRA_STORY = "Summer town of the kings of Portugal; Pena Palace was built on a ruined monastery."
AIRPORT_WAY = "Aerobus 1 to Rossio, 4 EUR, every 20 minutes until 23:00."


async def test_the_guide_is_prepared_at_home_and_told_on_arrival(ws) -> None:
    workspace, _bus, clock = ws
    await _booked(workspace)
    ids = {w["id"]: w for w in _wants(workspace)}
    assert ids["t:ready:prepare_guide"]["at"] == "2027-01-10T18:00"
    clock.set("2027-01-10T18:00")
    outcome = await _event(workspace, "wake", {"id": "t:ready:prepare_guide",
                                               "at": "2027-01-10T18:00"})
    for name in ("Lisbon Airport", "Rua Augusta 100", "Alfama", "Sintra", "LX Factory"):
        assert f'"{name}"' in outcome.say, name
    # L'aeroporto dove si arriva è quello da cui si riparte: una voce, a due cose.
    assert "how to get from here to the hotel (Rua Augusta 100)" in outcome.say
    assert "where the user leaves from" in outcome.say
    with pytest.raises(executor.AppFunctionError) as refused:
        await _jenny(workspace, "save_guide", entries=[{"place": "Eiffel Tower",
                                                        "practical": "x"}])
    assert "is not a place of this trip" in str(refused.value)
    with pytest.raises(executor.AppFunctionError) as refused:
        await _jenny(workspace, "save_guide", entries=[{"place": "Sintra", "story": "x" * 900}])
    assert "shorten it" in str(refused.value)
    out = await _jenny(workspace, "save_guide", entries=[
        {"place": "Lisbon Airport", "practical": AIRPORT_WAY},
        {"place": "Rua Augusta 100", "practical": "Cervejaria Trindade, 300 m."},
        {"place": "Alfama", "story": "The oldest quarter.", "practical": "Tram 28."},
        {"place": "Belem Tower", "story": "1519 fort.", "practical": "10-17:30, 8 EUR."},
        {"place": "sintra", "story": SINTRA_STORY, "practical": "Train from Rossio."}])
    assert "Still missing from the guide" in "\n".join(out["answer"])
    assert '"LX Factory"' in "\n".join(out["answer"])
    assert "t:ready:prepare_guide" in {w["id"] for w in _wants(workspace)}
    await _jenny(workspace, "save_guide", entries=[
        {"place": "LX Factory", "story": "A 1846 textile mill.", "practical": "Tram 15."}])
    assert "t:ready:prepare_guide" not in {w["id"] for w in _wants(workspace)}
    outcome = await _event(workspace, "wake", {"id": "t:ready:prepare_guide",
                                               "at": "2027-01-11T18:00"})
    assert not outcome.say, "la guida ha tutto: il momento passa senza svegliare Jenny"
    # Sul posto: arrivati all'aeroporto, la strada per l'albergo è già pronta.
    clock.set("2027-03-12T10:40")
    await _go_to(workspace, "leaving")
    outcome = await _event(workspace, "arrive", {"id": "x:leaving:0", "place": "Lisbon Airport",
                                                 "also": [], "said": True})
    assert AIRPORT_WAY in outcome.say and "Use it instead of looking things up" in outcome.say
    # Il secondo giorno, a Sintra: la storia c'è, e non si cerca di nuovo.
    clock.set("2027-03-13T00:00")
    await _event(workspace, "wake", {"id": "x:arrived:1", "at": "2027-03-13T00:00"})
    await _turn(workspace)
    lines = _guide(workspace)
    assert "The trip guide for today" in lines and SINTRA_STORY in lines
    assert "Cervejaria Trindade" in lines, "l'albergo di quella notte"
    # La sera prima non c'è stata: la sveglia cerca le note di oggi, e lo dice.
    clock.set("2027-03-13T09:00")
    outcome = await _event(workspace, "wake", {"id": "t:day-1:day_wake",
                                               "at": "2027-03-13T09:00"})
    assert "could not be checked the evening before: [\"Sintra\"]" in outcome.say
    assert '`for_day` "2027-03-13"' in outcome.say
    clock.set("2027-03-13T11:00")
    outcome = await _event(workspace, "arrive", {"id": "t:day-1:explain:0", "place": "Sintra",
                                                 "also": []})
    assert SINTRA_STORY in outcome.say and "do not look it up again" in outcome.say
    # La sera prima dell'ultimo giorno: le note di domani, una ricerca per posto.
    clock.set("2027-03-13T21:00")
    outcome = await _event(workspace, "wake", {"id": "t:day-1:evening",
                                               "at": "2027-03-13T21:00"})
    assert "prepare tomorrow (\"2027-03-14\")" in outcome.say
    assert '"LX Factory"' in outcome.say and '"Lisbon Airport"' in outcome.say
    assert "never say that nothing changes for it" in outcome.say
    with pytest.raises(executor.AppFunctionError) as refused:
        await _jenny(workspace, "save_guide", entries=[
            {"place": "LX Factory", "day_notes": "Open.", "for_day": "2027-04-01"}])
    assert "is not a day of this trip" in str(refused.value)
    await _jenny(workspace, "save_guide", entries=[
        {"place": "LX Factory", "day_notes": "Sunday market until 19:00.",
         "for_day": "2027-03-14"}])
    guide_rows = {r["id"]: r for r in _rows(workspace, "guide")}
    assert guide_rows["lx factory @ lisbon"]["days"] == {"2027-03-14": "Sunday market until 19:00."}
    assert guide_rows["sintra @ lisbon"]["checked"] == "2027-01-10"
