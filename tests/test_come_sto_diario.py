"""Il conto della seduta nel diario di «Come sto» (``lib/diary.py``), senza Jenny.

L'app lo rifà a ogni turno del quaderno (``"on": ["turn"]``) e dice a Jenny dove sta la
seduta: a 15 scambi chiedere se fermarsi, a 30 chiudere, una al giorno. Qui il suo codice
con un ``ctx`` finto: i dati del quaderno e i turni.
"""

from __future__ import annotations

import runpy
from datetime import datetime, timedelta, timezone
from pathlib import Path

RUN = (Path(__file__).resolve().parents[1]
       / "catalog/jenny.come-sto/payload/lib/diary.py")
NOW = datetime(2026, 12, 3, 21, 30, tzinfo=timezone.utc)


class Ctx:
    def __init__(self, starts=(), ends=(), turns=0, now=NOW):
        self.now = now.isoformat()
        self._data = {"session-starts": [{"ts": t.isoformat()} for t in starts],
                      "session-ends": [{"ts": t.isoformat()} for t in ends]}
        self._turns = [{"at": (now - timedelta(seconds=10 * (turns - i))).isoformat()}
                       for i in range(turns)]

    def data(self, collection):
        return self._data.get(collection, [])

    def events(self, kind, since=None):
        start = datetime.fromisoformat(since) if since else None
        return [t for t in self._turns
                if kind == "turn" and (start is None or datetime.fromisoformat(t["at"]) > start)]


session = runpy.run_path(str(RUN))["session"]
OPEN = NOW - timedelta(minutes=20)


def test_no_session_says_nothing() -> None:
    assert session(Ctx()) == ("", -1)


def test_the_count_and_the_two_cues() -> None:
    text, n = session(Ctx(starts=[OPEN], turns=7))
    assert n == 7 and "exchange 7 of 30" in text
    text, n = session(Ctx(starts=[OPEN], turns=15))
    assert n == 15 and "ask now, once" in text
    text, n = session(Ctx(starts=[OPEN], turns=16))
    assert n == 16 and "exchange 16 of 30" in text, "a 16 non si richiede"
    text, n = session(Ctx(starts=[OPEN], turns=30))
    assert n == 30 and "close it now" in text and "tomorrow" in text


def test_one_a_day_and_a_forgotten_one_expires() -> None:
    closed = session(Ctx(starts=[OPEN], ends=[OPEN + timedelta(minutes=10)], turns=4))
    assert closed[1] == -1 and "Today's session is done" in closed[0]
    stale = session(Ctx(starts=[NOW - timedelta(hours=4)], turns=40))
    assert stale[1] == -1, "una seduta mai chiusa da ore non è più aperta"
    yesterday = session(Ctx(starts=[NOW - timedelta(days=1)],
                            ends=[NOW - timedelta(days=1) + timedelta(minutes=30)]))
    assert yesterday == ("", -1), "il giorno dopo si può di nuovo"


def test_the_numbers_are_exactly_the_declared_state() -> None:
    """Lo stato ha al più otto campi: quel che ``numbers`` torna è quel che ``app.json`` dichiara."""
    import json

    manifest = json.loads((RUN.parents[1] / "app.json").read_text(encoding="utf-8"))
    fields = manifest["state"]["fields"]
    assert len(fields) <= 8 and fields["session"]["type"] == "text"
    numbers = runpy.run_path(str(RUN))["numbers"]
    ctx = Ctx(starts=[OPEN], turns=3)
    ctx._data.update({"checkins": [{"ts": OPEN.isoformat(), "mood": 6, "energy": 4, "sleep": 7}]})
    out = numbers(ctx)
    assert set(out) == set(fields)
    assert out["mood"] == 6 and "exchange 3 of 30" in out["session"]
