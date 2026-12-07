"""«Come sto»: l'app conduce il quaderno, dalla prima domanda al saluto.

Sei tappe, tenute nella scheda (``card``): cosa ti porta qui, capire, chi può aiutare, la
strada, guardarsi indietro, il saluto. La scheda la scrive Jenny con ``save``; l'app decide
quando si passa oltre, ricorda il check-in della sera se manca, apre il «guardarsi
indietro» alla sua data e conta gli scambi della seduta. I numeri sono in ``lib/diary.py``.
"""
from datetime import date, timedelta

from lib import diary

STAGES = ("start", "understand", "who", "way", "lookback", "goodbye")
YES_NO = ("yes", "no")
SEE = ("yes, let's see who", "not now")
WENT = ("I know who", "not now")
GO_ON = ("another stretch", "close here")
# Cosa si scrive in ogni tappa: (campo, cos'è, valori ammessi, obbligatorio per passare).
FIELDS = {
    "start": (("brings", "what brings them here", None, True),
              ("different", "what they would like to be different", None, True),
              ("checkin", "whether they want the short evening check-in", YES_NO, True),
              ("checkin_time", "at what time, HH:MM", "time", False)),
    "understand": (("readings", "the readings of the situation, one line each", None, False),
                   ("see_someone", "whether to look at who could help", SEE, False)),
    "who": (("who", "who to see", None, False), ("where", "where, a place on a map", None, False),
            ("went", "how it went", WENT, False)),
    "way": (("look_back", "the date of the next look back, YYYY-MM-DD", "date", True),
            ("fixed_session", "whether they want a fixed session", YES_NO, True),
            ("fixed_when", "when the fixed session is", None, False),
            ("readings", "the readings, kept up to date", None, False)),
    "lookback": (("readings", "the readings, updated", None, False),
                 ("go_on", "how they want to go on", GO_ON, False)),
    "goodbye": (("take_away", "what they take away, in their words", None, True),
                ("if_back", "what they will do if it comes back", None, True),
                ("checkin", "whether the evening check-in stays", YES_NO, False)),
}
NAMES = {"start": "What brings you", "understand": "Understanding", "who": "Who could help",
         "way": "The way", "lookback": "Looking back", "goodbye": "Goodbye"}
LOOK_BACK_AT = "10:00"

# Il percorso che il quaderno mostra all'utente: le tappe per nome (le legge la casa, non
# Jenny), le schedine di ogni tappa, e quel che si riapre tornando a una tappa a mano.
PHASE_NAMES = {
    "start": {"it": "Cosa ti porta", "en": "What brings you"},
    "understand": {"it": "Capire", "en": "Understanding"},
    "who": {"it": "Chi può aiutare", "en": "Who could help"},
    "way": {"it": "La strada", "en": "The way"},
    "lookback": {"it": "Guardarsi indietro", "en": "Looking back"},
    "goodbye": {"it": "Il saluto", "en": "Goodbye"},
}
SHOWS = {"start": ["oggi"], "understand": ["oggi", "questionari"],
         "who": ["oggi", "questionari"], "way": ["oggi", "questionari"],
         "lookback": ["oggi", "questionari"], "goodbye": ["oggi", "questionari"],
         "done": ["oggi"]}
# Tornando a una tappa, la scelta che la chiude si rifà: se no la tappa si chiuderebbe
# subito, con la risposta di prima.
REOPENS = {"understand": "see_someone", "who": "went", "way": "look_back",
           "lookback": "go_on"}
REFUSE = {
    "unknown": {"it": "Questa tappa non c'è.", "en": "There is no such step."},
    "here": {"it": "Il quaderno è già qui.", "en": "The notebook is already here."},
    "start": {"it": "L'inizio è fatto: si riparte da «Capire».",
              "en": "The start is done: go back to «Understanding»."},
    "done": {"it": "Il percorso è chiuso: il quaderno resta, e puoi parlare quando vuoi.",
             "en": "The path is closed: the notebook stays, and you can talk whenever you like."},
}
NUMBERS_IN = ("understand", "way", "lookback")


def _card(ctx):
    got = ctx.data("card")
    card = {k: v for k, v in (got.get("card") or {}).items() if k not in ("id", "ts", "notebook")}
    card.setdefault("stage", "start")
    return card


def _missing(card):
    return [what for key, what, _kind, needed in FIELDS.get(card["stage"], ())
            if needed and card.get(key) in (None, "")]


def _move(ctx, card):
    """La tappa dopo, se quel che c'è scritto la chiude. Torna il nome della tappa nuova."""
    stage, today = card["stage"], ctx.local[:10]
    to = None
    if stage == "start" and not _missing(card):
        to = "understand"
    elif stage == "understand" and card.get("see_someone") in SEE:
        to = "who" if card["see_someone"] == SEE[0] else "way"
    elif stage == "who" and card.get("went") in WENT:
        to = "way"
    elif stage == "way" and card.get("look_back") and card["look_back"] <= today \
            and not _missing(card):
        to = "lookback"
    elif stage == "lookback" and card.get("go_on") in GO_ON:
        to = "way" if card["go_on"] == GO_ON[0] else "goodbye"
        if to == "way":  # un altro tratto: la data e la scelta si rifanno
            card.pop("look_back", None)
        card.pop("go_on", None)
    elif stage == "goodbye" and not _missing(card):
        to = "done"
    if to:
        card["stage"] = to
    return to


def _guide(ctx, card, numbers):
    if card["stage"] == "done":
        return ["done"]
    stage = card["stage"]
    lines = ["rules", stage]
    written = {k: v for k, v in card.items() if k != "stage" and v not in (None, "")}
    lines.append({"id": "card", "with": {"stage": NAMES[stage], "written": written,
                                         "missing": _missing(card)}})
    if stage in NUMBERS_IN:
        lines.append({"id": "numbers", "with": {"mood": numbers["mood"],
                                                "energy": numbers["energy"],
                                                "test": numbers["last_test"]}})
    if numbers["session"]:
        lines.append({"id": "session", "with": {"where": numbers["session"]}})
    return lines


def _wants(ctx, card):
    if card["stage"] == "done":
        return []
    out, day, clock = [], ctx.local[:10], ctx.local[11:16]
    at = card.get("checkin_time")
    if card.get("checkin") == "yes" and at:
        when = day if clock < at else (date.fromisoformat(day) + timedelta(days=1)).isoformat()
        out.append({"id": "checkin", "at": "%sT%s" % (when, at), "label": "Check-in"})
    if card["stage"] == "way" and card.get("look_back") and card["look_back"] > day:
        out.append({"id": "lookback", "at": "%sT%s" % (card["look_back"], LOOK_BACK_AT),
                    "label": NAMES["lookback"]})
    return out


def _path(card):
    stage = card["stage"]
    done = stage == "done"
    here = "goodbye" if done else stage
    phases = [{"id": key, "name": PHASE_NAMES[key], "components": SHOWS[key],
               "reachable": not done and key not in ("start", here)} for key in STAGES]
    return {"status": "done" if done else "active", "phases": phases, "now": {"id": here}}


def _close(ctx, card=None, **extra):
    card = card or _card(ctx)
    numbers = diary.numbers(ctx)
    return {"state": numbers, "guide": _guide(ctx, card, numbers), "wants": _wants(ctx, card),
            "path": _path(card), "show": list(SHOWS[card["stage"]]), **extra}


def _no(ctx, key):
    texts = REFUSE[key]
    return ctx.Refuse(texts.get(ctx.language) or texts["en"])


def _settle(ctx, card):
    """Scrive la scheda e, se la tappa è cambiata, lo dice."""
    crossed = _move(ctx, card)
    ctx.data("card").set("card", card)
    return crossed


def _check(ctx, key, kind, value):
    if kind is YES_NO and isinstance(value, bool):  # sulla scheda resta la parola
        return "yes" if value else "no"
    if kind in (YES_NO, SEE, WENT, GO_ON):
        if value not in kind:
            raise ctx.Refuse("`%s` must be one of %s." % (key, list(kind)))
        return value
    text = str(value).strip()
    try:
        if kind == "time":  # niente strptime: nel recinto delle app non c'è
            hour, minute = (int(part) for part in text.split(":"))
            if not (0 <= hour < 24 and 0 <= minute < 60):
                raise ValueError(text)
            return "%02d:%02d" % (hour, minute)
        if kind == "date":
            return date.fromisoformat(text).isoformat()
    except ValueError:
        raise ctx.Refuse("`%s` must be written as %s." % (
            key, "HH:MM" if kind == "time" else "YYYY-MM-DD")) from None
    return text


# ── quel che chiama Jenny ───────────────────────────────────────────────────

def save(ctx, **given):
    card = _card(ctx)
    if card["stage"] == "done":
        raise ctx.Refuse("The path is closed: the notebook stays, and they can talk whenever "
                         "they like.")
    known = {key: kind for key, _what, kind, _needed in FIELDS[card["stage"]]}
    given = {k: v for k, v in given.items() if v is not None}
    if not given:
        raise ctx.Refuse("Nothing to save: pass what the user just said. In this step: %s."
                         % ", ".join(known))
    other = sorted(set(given) - set(known))
    if other:
        raise ctx.Refuse("In the step \"%s\" you write only: %s (not %s)."
                         % (NAMES[card["stage"]], ", ".join(known), ", ".join(other)))
    for key, value in given.items():
        card[key] = _check(ctx, key, known[key], value)
    if card.get("checkin") == "yes" and not card.get("checkin_time") and "checkin" in given:
        ctx.data("card").set("card", card)
        out = _close(ctx, card)
        return {**out, "answer": ["saved", "ask_time"]}
    crossed = _settle(ctx, card)
    out = _close(ctx, card)
    answer = ["saved"]
    if crossed:
        answer.append({"id": "crossed", "with": {"to": NAMES.get(crossed, "closed")}})
    return {**out, "answer": [*answer, *out["guide"][1:]]}


def checkin(ctx, mood, energy, sleep=None, word=None):
    row = {"mood": mood, "energy": energy}
    if sleep is not None:
        row["sleep"] = sleep
    if word:
        row["word"] = str(word)[:40]
    ctx.data("checkins").add(row)
    return {**_close(ctx), "answer": ["saved"]}


def _questionnaire(ctx, test, row):
    ctx.data(test).add(row)
    value = diary.score(test, row)
    return {**_close(ctx), "answer": [{"id": "scored", "with": {
        "result": diary.result(test, value)}}]}


def save_phq8(ctx, answers):
    return _questionnaire(ctx, "phq8", {"answers": answers})


def save_gad7(ctx, answers):
    return _questionnaire(ctx, "gad7", {"answers": answers})


def save_asrs6(ctx, answers):
    return _questionnaire(ctx, "asrs6", {"answers": answers})


def save_pcptsd5(ctx, event, answers=None):
    return _questionnaire(ctx, "pcptsd5", {"event": event, "answers": answers or []})


def session_start(ctx):
    text, _n = diary.session(ctx)
    if text.startswith("Today's session is done"):
        raise ctx.Refuse(text)
    if text:  # già aperta: dove siamo
        return {**_close(ctx), "answer": [{"id": "session", "with": {"where": text}}]}
    # La riga appena scritta il conto la vede dal prossimo giro (``refresh``, alla scrittura).
    ctx.data("session-starts").add({})
    return {**_close(ctx), "answer": [{"id": "session_opened", "with": {
        "ask_at": diary.ASK_AT, "close_at": diary.CLOSE_AT}}]}


def session_end(ctx):
    ctx.data("session-ends").add({})
    return {**_close(ctx), "answer": ["saved"]}


def where_are_we(ctx):
    out = _close(ctx)
    return {**out, "answer": out["guide"]}


# ── quel che chiama il quaderno ─────────────────────────────────────────────

def go_to(ctx, phase, copy=None):
    """L'utente sceglie una tappa sul foglio del percorso. Si torna indietro (la scelta che
    chiude quella tappa si rifà) o si va avanti (Jenny chiede quel che manca); l'inizio non
    si rifà, e un percorso chiuso resta chiuso."""
    card = _card(ctx)
    if phase not in PHASE_NAMES:
        raise _no(ctx, "unknown")
    if card["stage"] == "done":
        raise _no(ctx, "done")
    if phase == card["stage"]:
        raise _no(ctx, "here")
    if phase == "start":
        raise _no(ctx, "start")
    card["stage"] = phase
    if phase in REOPENS:
        card.pop(REOPENS[phase], None)
    ctx.data("card").set("card", card)
    return _close(ctx, card, say={"id": "moved_by_hand", "with": {"to": NAMES[phase]}})


# ── quel che parte da solo ──────────────────────────────────────────────────

def start(ctx):
    return _close(ctx, say="hello")


def update(ctx):
    return _close(ctx)


def refresh(ctx):
    """A ogni turno del quaderno, dopo ogni scrittura e ogni ora: i numeri, la seduta, e la
    tappa che una data può aver chiuso."""
    card = _card(ctx)
    before = card["stage"]
    if _move(ctx, card):
        ctx.data("card").set("card", card)
    out = _close(ctx, card)
    if card["stage"] == "lookback" and before == "way" and (ctx.event or {}).get("kind") != "turn":
        out["say"] = "lookback_opens"
    return out


def wake(ctx):
    card = _card(ctx)
    which = (ctx.event or {}).get("id")
    crossed = _move(ctx, card)
    if crossed:
        ctx.data("card").set("card", card)
    out = _close(ctx, card)
    if which == "lookback" and card["stage"] == "lookback":
        out["say"] = "lookback_opens"
    elif which == "checkin" and card["stage"] != "done" and not diary.checked_in_today(ctx):
        out["say"] = "evening"
    return out
