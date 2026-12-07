"""Study together: one notebook per subject or exam, run by the app.

Three steps that stay open, kept in the card (``stage``): load the material, study one
topic at a time, review the cards on schedule. The user can pick any step on the path
sheet; the app moves on by itself where the data says so (``_settle``): a material filed
with topics opens the study, the last topic studied opens the review (or the load), the
daily review time with cards due opens the review, the last due card answered goes back.
Files stay in the notebook chat; the app keeps text only. Missed cards come back
tomorrow, known ones after longer gaps (``lib/review.py``, same rules as the screen).
"""
import unicodedata
from datetime import date, timedelta

from lib.review import is_due, next_due, streak

STAGES = ("load", "study", "review")
KINDS = ("pdf", "notes", "photo", "text")
OPEN = "to-study"
TIME = "18:30"

NAMES = {"load": "Load", "study": "Study", "review": "Review"}
PHASE_NAMES = {
    "load": {"it": "Carica", "en": "Load"},
    "study": {"it": "Studia", "en": "Study"},
    "review": {"it": "Ripassa", "en": "Review"},
}
SHOWS = {"load": ["materials", "topics"], "study": ["topics", "materials", "exam"],
         "review": ["due", "exam", "topics"]}
# What the user reads without going through Jenny: the screen's and the path's refusals,
# the board's lines. Jenny reads the English ones.
TEXTS = {
    "unknown": {"it": "Questa tappa non c'è.", "en": "There is no such step."},
    "here": {"it": "Il quaderno è già qui.", "en": "The notebook is already here."},
    "no_subject": {"it": "Manca la materia.",
                   "en": "`subject` is empty: pass the subject as the user said it."},
    "exam_format": {"it": "La data dell'esame si scrive AAAA-MM-GG.",
                    "en": "`exam` must be written as YYYY-MM-DD."},
    "exam_past": {"it": "La data dell'esame è già passata: mettine una che deve venire, "
                        "o lasciala vuota.",
                  "en": "`exam` is in the past: pass a coming date, or empty to clear it."},
    "time_format": {"it": "L'ora si scrive HH:MM.", "en": "`time` must be written as HH:MM."},
    "no_material": {"it": "Servono il titolo e il riassunto.",
                    "en": "Pass the `title`, the `kind` and the `summary` you wrote."},
    "kind": {"it": "Il tipo è uno fra: pdf, appunti, foto, testo.",
             "en": "`kind` is one of: pdf, notes, photo, text."},
    "material_gone": {"it": "Questo materiale non c'è più.",
                      "en": "There is no such material: read `materials.query` for its id."},
    "material_twice": {"it": "Un materiale con questo titolo e questo tipo c'è già.",
                       "en": "Another material already has this title and kind."},
    "no_topic": {"it": "Questo argomento non c'è.",
                 "en": "There is no such topic: file it first with `add_material`."},
    "no_summary": {"it": "Manca il riassunto.",
                   "en": "`summary` is empty: pass the summary of the topic."},
    "no_card": {"it": "Servono la domanda e la risposta attesa.",
                "en": "Pass the `front` (question) and the `back` (expected answer)."},
    "card_twice": {"it": "Questa domanda c'è già per questo argomento.",
                   "en": "This question is already written for this topic."},
    "card_gone": {"it": "Questa domanda non c'è più.",
                  "en": "There is no such card: read `cards.query` for its id."},
    "no_exam": {"it": "Nessuna data d'esame.", "en": "No exam date."},
    "exam_ago": {"it": "L'esame era %d giorni fa.", "en": "Exam was %d days ago."},
    "exam_today": {"it": "L'esame è oggi.", "en": "Exam is today."},
    "exam_in": {"it": "Esame fra %d giorni (%s).", "en": "Exam in %d days (%s)."},
    "nothing_due": {"it": "Niente da ripassare oggi.", "en": "Nothing due today."},
    "step": {"it": "%d di %d argomenti, %d da ripassare",
             "en": "%d of %d topics, %d due"},
}


def _text(ctx, key, user=True):
    texts = TEXTS[key]
    return (texts.get(ctx.language) if user else None) or texts["en"]


def _no(ctx, key):
    """A refusal: the screen and the path sheet show it to the user, Jenny reads English."""
    by = (ctx.event or {}).get("by")
    return ctx.Refuse(_text(ctx, key, user=by in ("screen", "notebook")))


def _key(text):
    """``Cells`` and ``cells `` are the same topic."""
    text = unicodedata.normalize("NFD", str(text).casefold())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join(text.split())


def _clean(text, limit):
    return " ".join(str(text or "").split())[:limit]


def _rows(ctx, name):
    # The core adds ``notebook`` to every row read: not data of this app.
    return [{k: v for k, v in r.items() if k != "notebook"} for r in ctx.data(name).all()]


def _card(ctx):
    got = ctx.data("card").get("card") or {}
    card = {k: v for k, v in got.items() if k not in ("id", "ts", "notebook")}
    card.setdefault("stage", "load")
    card.setdefault("daily", True)
    card.setdefault("time", TIME)
    return card


def _topic(rows, name):
    return next((r for r in rows if _key(r.get("name", "")) == _key(name)), None)


def _today(ctx):
    return ctx.local[:10]


def _due(ctx):
    """The cards due today, oldest first."""
    today = _today(ctx)
    return sorted([c for c in _rows(ctx, "cards") if is_due(today, c.get("due"))],
                  key=lambda c: (c.get("due") or "", c.get("ts") or ""))


def _exam_in(card, today):
    try:
        return (date.fromisoformat(card["exam"]) - date.fromisoformat(today)).days
    except (KeyError, ValueError):
        return None


def _exam_line(ctx, card, user=True):
    n = _exam_in(card, _today(ctx)) if card.get("exam") else None
    if n is None:
        return _text(ctx, "no_exam", user)
    if n < 0:
        return _text(ctx, "exam_ago", user) % -n
    if n == 0:
        return _text(ctx, "exam_today", user)
    return _text(ctx, "exam_in", user) % (n, card["exam"])


def _next_review(ctx, card, after=None):
    """Next daily review on the user's clock; ``None`` when switched off."""
    if not card.get("daily", True):
        return None
    today, clock = date.fromisoformat(ctx.local[:10]), ctx.local[11:16]
    at = card.get("time") or TIME
    day = today if clock < at else today + timedelta(days=1)
    moment = "%sT%s" % (day.isoformat(), at)
    if after and moment <= after[:16]:
        moment = "%sT%s" % ((day + timedelta(days=1)).isoformat(), at)
    return moment


def _settle(ctx, card, why):
    """Moves the step where the data says, after ``why`` (what just happened).

    Only these moments move it, so a step the user picked by hand stays until one of them.
    Returns whether the card changed: the caller saves it.
    """
    topics = _rows(ctx, "topics")
    todo = any(t.get("status") == OPEN for t in topics)
    due = bool(_due(ctx))
    to = None
    if why == "filed" and todo:
        to = "study"
    elif why == "studied" and not todo:
        to = "review" if due else "load"
    elif why == "answered" and card["stage"] == "review" and not due:
        to = "study" if todo else "load"
    elif why == "wake" and due:
        to = "review"
    if to and to != card["stage"]:
        card["stage"] = to
        ctx.data("card").set("card", card)
        return True
    return False


def _state(ctx, card):
    today = _today(ctx)
    topics = _rows(ctx, "topics")
    due = _due(ctx)
    answers = _rows(ctx, "answers")
    run = streak(today, [a.get("at") for a in answers if a.get("ok") and a.get("at")])
    fronts = " · ".join(c.get("front", "") for c in due[:3])
    return {"due": len(due),
            "topics_done": sum(1 for t in topics if t.get("status") == "studied"),
            "topics_total": len(topics),
            "streak": run,
            "exam": _exam_line(ctx, card)[:240],
            "next": (fronts or _text(ctx, "nothing_due"))[:240]}


def _guide(ctx, card, state):
    stage = card["stage"]
    line = stage
    if stage == "review" and not state["due"]:
        line = "no_cards"
    elif stage == "study" and state["topics_done"] == state["topics_total"]:
        line = "all_studied" if state["topics_total"] else "load"
    return ["rules", line, {"id": "progress", "with": {
        "done": state["topics_done"], "total": state["topics_total"],
        "due": state["due"], "streak": state["streak"],
        "exam": _exam_line(ctx, card, user=False)}}]


def _path(ctx, card, state):
    step = TEXTS["step"]
    return {"status": "active", "now": {"id": card["stage"]},
            "phases": [{"id": key, "name": PHASE_NAMES[key],
                        "components": SHOWS[key], "reachable": True} for key in STAGES],
            "step": {lang: text % (state["topics_done"], state["topics_total"], state["due"])
                     for lang, text in step.items()}}


def _close(ctx, card=None, after=None, **extra):
    card = card or _card(ctx)
    state = _state(ctx, card)
    wants = []
    moment = _next_review(ctx, card, after)
    if moment:
        wants.append({"id": "review", "at": moment, "label": "Today's review"})
    return {"state": state, "guide": _guide(ctx, card, state),
            "wants": wants, "path": _path(ctx, card, state),
            "show": list(SHOWS[card["stage"]]), **extra}


# ── what Jenny and the screen call ─────────────────────────────────────

def set_subject(ctx, subject):
    subject = _clean(subject, 120)
    if not subject:
        raise _no(ctx, "no_subject")
    card = _card(ctx)
    card["subject"] = subject
    ctx.data("card").set("card", card)
    out = _close(ctx, card)
    return {**out, "answer": ["saved", *out["guide"]]}


def set_exam(ctx, exam=None):
    card = _card(ctx)
    exam = _clean(exam, 10)
    if exam:
        try:
            day = date.fromisoformat(exam).isoformat()
        except ValueError:
            raise _no(ctx, "exam_format") from None
        # The date already saved can be passed again once it is gone (the screen does).
        if day < _today(ctx) and day != card.get("exam"):
            raise _no(ctx, "exam_past")
        card["exam"] = day
    else:
        card.pop("exam", None)
    ctx.data("card").set("card", card)
    out = _close(ctx, card)
    n = _exam_in(card, _today(ctx)) if card.get("exam") else None
    if n is None:
        return {**out, "answer": ["exam_off"]}
    if n < 0:  # the date gone by, saved again as it was
        return {**out, "answer": ["saved"]}
    return {**out, "answer": [{"id": "exam_set", "with": {"exam": card["exam"], "n": n}}]}


def set_time(ctx, daily=None, time=None):
    card = _card(ctx)
    if time is not None:
        try:  # no strptime in the apps' sandbox: read it by hand
            hour, minute = (int(part) for part in str(time).strip().split(":"))
            if not (0 <= hour < 24 and 0 <= minute < 60):
                raise ValueError(time)
        except ValueError:
            raise _no(ctx, "time_format") from None
        card["time"] = "%02d:%02d" % (hour, minute)
    if daily is not None:
        card["daily"] = bool(daily)
    ctx.data("card").set("card", card)
    out = _close(ctx, card)
    return {**out, "answer": [{"id": "time_set", "with": {
        "daily": "on" if card["daily"] else "off", "time": card["time"]}}]}


def add_material(ctx, title, kind, summary, topics=None, record=None):
    """Files a material, or changes the one with that title and kind (or that ``record``)."""
    title, summary = _clean(title, 200), _clean(summary, 4000)
    if not title or not summary:
        raise _no(ctx, "no_material")
    if kind not in KINDS:
        raise _no(ctx, "kind")
    rows = _rows(ctx, "materials")
    same = [r for r in rows if r.get("kind") == kind and _key(r.get("title", "")) == _key(title)]
    if record:
        row = next((r for r in rows if r.get("id") == record), None)
        if row is None:
            raise _no(ctx, "material_gone")
        if any(r["id"] != record for r in same):
            raise _no(ctx, "material_twice")
    else:
        row = same[0] if same else None
    if row:
        ctx.data("materials").update(row["id"], title=title, kind=kind, summary=summary)
        if row.get("title") != title:  # its topics follow the new title
            for t in _rows(ctx, "topics"):
                if t.get("material") == row.get("title"):
                    ctx.data("topics").update(t["id"], material=title)
    else:
        ctx.data("materials").add(title=title, kind=kind, summary=summary,
                                  added=_today(ctx))
    known = _rows(ctx, "topics")
    new = []
    for raw in (topics or [])[:10]:
        name = _clean(raw, 120)
        if name and _topic(known, name) is None:
            ctx.data("topics").add(name=name, material=title, status=OPEN, summary="")
            known.append({"name": name, "status": OPEN})
            new.append(name)
    card = _card(ctx)
    _settle(ctx, card, "filed")
    out = _close(ctx, card)
    what = "%s (%s, %d new topics)" % (title, kind, len(new))
    if row:
        what = "%s, changed" % what
    return {**out, "answer": [{"id": "logged", "with": {"what": what}}, *out["guide"][1:2]]}


def remove_material(ctx, record):
    """Takes a material off: its topics not studied yet and without questions go too."""
    row = next((r for r in _rows(ctx, "materials") if r.get("id") == record), None)
    if row is None:
        raise _no(ctx, "material_gone")
    ctx.data("materials").delete(row["id"])
    asked = {_key(c.get("topic", "")) for c in _rows(ctx, "cards")}
    gone = 0
    for t in _rows(ctx, "topics"):
        if (t.get("material") == row.get("title") and t.get("status") == OPEN
                and _key(t.get("name", "")) not in asked):
            ctx.data("topics").delete(t["id"])
            gone += 1
    out = _close(ctx)
    what = "%s taken off, with %d topics not studied yet" % (row.get("title", ""), gone)
    return {**out, "answer": [{"id": "logged", "with": {"what": what}}]}


def set_topic_summary(ctx, topic, summary):
    summary = _clean(summary, 2000)
    if not summary:
        raise _no(ctx, "no_summary")
    row = _topic(_rows(ctx, "topics"), topic)
    if row is None:
        raise _no(ctx, "no_topic")
    ctx.data("topics").update(row["id"], summary=summary)
    out = _close(ctx)
    return {**out, "answer": ["saved"]}


def remove_topic(ctx, topic):
    """Takes a topic off, with its questions."""
    row = _topic(_rows(ctx, "topics"), topic)
    if row is None:
        raise _no(ctx, "no_topic")
    ctx.data("topics").delete(row["id"])
    cards = [c for c in _rows(ctx, "cards") if _key(c.get("topic", "")) == _key(row["name"])]
    for c in cards:
        ctx.data("cards").delete(c["id"])
    out = _close(ctx)
    what = "%s taken off, with %d questions" % (row["name"], len(cards))
    return {**out, "answer": [{"id": "logged", "with": {"what": what}}]}


def add_card(ctx, topic, front, back):
    row = _topic(_rows(ctx, "topics"), topic)
    if row is None:
        raise _no(ctx, "no_topic")
    front, back = _clean(front, 500), _clean(back, 1000)
    if not front or not back:
        raise _no(ctx, "no_card")
    twin = next((c for c in _rows(ctx, "cards") if _key(c.get("topic", "")) == _key(row["name"])
                 and _key(c.get("front", "")) == _key(front)), None)
    if twin:
        raise _no(ctx, "card_twice")
    tomorrow = (date.fromisoformat(_today(ctx)) + timedelta(days=1)).isoformat()
    made = ctx.data("cards").add(topic=row["name"], front=front, back=back,
                                 level=0, due=tomorrow)
    out = _close(ctx)
    return {**out, "record": {k: v for k, v in (made or {}).items() if k != "notebook"},
            "answer": [{"id": "logged",
                        "with": {"what": "%s: %s" % (row["name"], front)}}]}


def mark_studied(ctx, topic):
    row = _topic(_rows(ctx, "topics"), topic)
    if row is None:
        raise _no(ctx, "no_topic")
    ctx.data("topics").update(row["id"], status="studied")
    card = _card(ctx)
    _settle(ctx, card, "studied")
    out = _close(ctx, card)
    left = sum(1 for r in _rows(ctx, "topics") if r.get("status") == OPEN)
    return {**out, "answer": [{"id": "studied", "with": {"topic": row["name"], "left": left}},
                              *out["guide"][1:2]]}


def answer_card(ctx, card, ok):
    row = next((r for r in _rows(ctx, "cards") if r.get("id") == card), None)
    if row is None:
        raise _no(ctx, "card_gone")
    today = _today(ctx)
    if is_due(today, row.get("due")) or not ok:
        # A card asked before its day (a quiz on a topic) climbs only on its day;
        # a miss counts whenever it happens.
        level, due = next_due(today, int(row.get("level") or 0), bool(ok))
        ctx.data("cards").update(row["id"], level=level, due=due)
    ctx.data("answers").add(card=row["id"], ok=bool(ok), at=today)
    notebook = _card(ctx)
    moved = _settle(ctx, notebook, "answered")
    out = _close(ctx, notebook)
    answer = ["saved", *out["guide"][1:2]] if moved else ["saved"]
    return {**out, "answer": answer}


def where_are_we(ctx):
    out = _close(ctx)
    return {**out, "answer": out["guide"]}


# ── what the notebook calls ────────────────────────────────────────────

def go_to(ctx, phase, copy=None):
    """The user picks a step on the path sheet. Every step stays reachable."""
    card = _card(ctx)
    if phase not in STAGES:
        raise _no(ctx, "unknown")
    if phase == card["stage"]:
        raise _no(ctx, "here")
    card["stage"] = phase
    ctx.data("card").set("card", card)
    return _close(ctx, card, say={"id": "moved_by_hand", "with": {"to": NAMES[phase]}})


# ── what runs alone ────────────────────────────────────────────────────

def start(ctx):
    return _close(ctx, say="hello")


def update(ctx):
    return _close(ctx)


def refresh(ctx):
    return _close(ctx)


def wake(ctx):
    """Review time: with cards due, the notebook opens the review and Jenny asks them."""
    event = ctx.event or {}
    card = _card(ctx)
    if event.get("id") != "review" or not card.get("daily", True):
        return _close(ctx, card, after=event.get("at") or ctx.local[:16])
    _settle(ctx, card, "wake")
    out = _close(ctx, card, after=event.get("at") or ctx.local[:16])
    due = _due(ctx)
    if not due:  # nothing to ask: no message
        return out
    titles = ["%s (%s)" % (c.get("front", ""), c.get("topic", "")) for c in due[:8]]
    state = out["state"]
    out["say"] = {"id": "reminder", "with": {
        "due": state["due"], "titles": " ".join(titles),
        "done": state["topics_done"], "total": state["topics_total"],
        "exam": _exam_line(ctx, card, user=False)}}
    return out
