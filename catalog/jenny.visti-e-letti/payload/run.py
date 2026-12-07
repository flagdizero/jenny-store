"""«Visti e letti»: l'app conduce il quaderno dei film, delle serie e dei libri.

Due tappe, tenute nella scheda (``card``): conoscersi (qualche titolo amato, e se si vuole il
consiglio della settimana) e il diario, che resta aperto. Lo scaffale (``titles``) lo scrive
Jenny con ``log`` mentre se ne parla, o l'utente dallo schermo. Una volta alla settimana,
al suo giorno e alla sua ora, l'app sveglia Jenny con quel che l'utente ha amato e quel che
no: Jenny sceglie un titolo solo e lo registra con ``suggest`` (``picks``).
"""
import unicodedata
from datetime import date, timedelta

STAGES = ("tastes", "diary")
KINDS = ("film", "series", "book")
CLOSED = ("done", "dropped")
OPEN = ("want", "going")
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
DAY, TIME = 4, "18:00"

NAMES = {"tastes": "Your taste", "diary": "The diary"}
PHASE_NAMES = {
    "tastes": {"it": "I tuoi gusti", "en": "Your taste"},
    "diary": {"it": "Il diario", "en": "The diary"},
}
SHOWS = {"tastes": ["diario"], "diary": ["diario", "consiglio", "lista"]}
# Quel che l'utente legge senza passare da Jenny: i no dello schermo e del percorso, la schedina.
TEXTS = {
    "unknown": {"it": "Questa tappa non c'è.", "en": "There is no such step."},
    "here": {"it": "Il quaderno è già qui.", "en": "The notebook is already here."},
    "gone": {"it": "Questo titolo non c'è più.", "en": "This title is no longer there."},
    "twice": {"it": "Questo titolo c'è già.", "en": "This title is already there."},
    "no_title": {"it": "Manca il titolo.", "en": "The title is missing."},
    "no_mark": {"it": "Il voto si dà a un titolo finito o lasciato.",
                "en": "A mark goes on a title you finished or dropped."},
    "no_pick": {"it": "Nessun consiglio in attesa.", "en": "No pick is waiting."},
    "next": {"it": "Il prossimo: %s alle %s.", "en": "The next one: %s at %s."},
    "off": {"it": "Nessun consiglio in programma: chiedilo a Jenny quando vuoi.",
            "en": "No pick planned: ask Jenny for one whenever you like."},
    "days": {"it": ("lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"),
             "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
                    "Sunday")},
}


def _text(ctx, key):
    texts = TEXTS[key]
    return texts.get(ctx.language) or texts["en"]


def _no(ctx, key):
    return ctx.Refuse(_text(ctx, key))


def _key(text):
    """«Il Padrino» e «il padrino » sono lo stesso titolo."""
    text = unicodedata.normalize("NFD", str(text).casefold())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join(text.split())


def _clean(text, limit):
    return " ".join(str(text or "").split())[:limit]


def _rows(ctx, name):
    # Il nocciolo aggiunge ``notebook`` a ogni riga letta: non è un dato dell'app.
    return [{k: v for k, v in r.items() if k != "notebook"} for r in ctx.data(name).all()]


def _card(ctx):
    got = ctx.data("card").get("card") or {}
    card = {k: v for k, v in got.items() if k not in ("id", "ts", "notebook")}
    card.setdefault("stage", "tastes")
    return card


def _same(rows, title, kind):
    key = _key(title)
    return next((r for r in rows if r.get("kind") == kind and _key(r.get("title", "")) == key),
                None)


def _open_pick(picks):
    """Il consiglio che aspetta una risposta: solo l'ultimo conta."""
    return picks[-1] if picks and not picks[-1].get("answer") else None


def _next_pick(ctx, card, after=None):
    """Il prossimo momento del consiglio, sull'orologio dell'utente; ``None`` se non lo vuole.

    Oggi, se è il giorno e l'ora non è passata; sennò la settimana dopo. Dal momento che è
    appena scattato (``after``) si va sempre a quello dopo.
    """
    if card.get("weekly") != "yes":
        return None
    today, clock = date.fromisoformat(ctx.local[:10]), ctx.local[11:16]
    day, at = card.get("day", DAY), card.get("time", TIME)
    ahead = (day - today.weekday()) % 7
    if ahead == 0 and clock >= at:
        ahead = 7
    moment = "%sT%s" % ((today + timedelta(days=ahead)).isoformat(), at)
    if after and moment <= after[:16]:
        moment = "%sT%s" % ((today + timedelta(days=ahead + 7)).isoformat(), at)
    return moment


def _weekly(card, moment):
    """La riga per Jenny: se e quando arriva il consiglio."""
    if card.get("weekly") == "yes":
        return "every %s at %s, the next on %s" % (
            DAYS[card.get("day", DAY)], card.get("time", TIME), moment[:10])
    return "off" if card.get("weekly") == "no" else "not asked yet"


def _line(row):
    out = "%s (%s" % (row.get("title", ""), row.get("kind", ""))
    if row.get("rating") is not None:
        out += ", %s/5 stars" % row["rating"]
    elif row.get("status") == "dropped":
        out += ", dropped"
    return out + ")"


def _closed(titles):
    """I titoli finiti o lasciati, dal più recente."""
    rows = [r for r in titles if r.get("status") in CLOSED]
    return sorted(rows, key=lambda r: (r.get("when") or "", r.get("ts") or ""), reverse=True)


def _state(ctx, card, titles, picks, moment):
    pick = _open_pick(picks)
    if pick:
        note = "«%s» · %s" % (pick.get("title", ""), pick.get("why", ""))
    elif moment:
        day = _text(ctx, "days")[date.fromisoformat(moment[:10]).weekday()]
        note = _text(ctx, "next") % (day, moment[11:16])
    else:
        note = _text(ctx, "off")
    return {"done": sum(1 for r in titles if r.get("status") in CLOSED),
            "want": sum(1 for r in titles if r.get("status") in OPEN),
            "pick": note[:240]}


def _guide(card, state, titles, picks, moment):
    stage = card["stage"]
    lines = ["rules", stage]
    if stage == "diary" and "weekly" not in card:
        lines.append("offer_weekly")
    lines.append({"id": "shelf", "with": {
        "done": state["done"], "want": state["want"],
        "latest": [_line(r) for r in _closed(titles)[:3]] or "nothing yet",
        "taste": card.get("taste") or "not written yet",
        "weekly": _weekly(card, moment)}})
    pick = _open_pick(picks)
    if pick:
        lines.append({"id": "open_pick", "with": {"pick": "%s (%s)" % (
            pick.get("title", ""), pick.get("kind", ""))}})
    return lines


def _path(card):
    stage = card["stage"]
    return {"status": "active", "now": {"id": stage},
            "phases": [{"id": key, "name": PHASE_NAMES[key], "components": SHOWS[key],
                        "reachable": key != stage} for key in STAGES]}


def _close(ctx, card=None, after=None, **extra):
    card = card or _card(ctx)
    titles, picks = _rows(ctx, "titles"), _rows(ctx, "picks")
    moment = _next_pick(ctx, card, after)
    state = _state(ctx, card, titles, picks, moment)
    wants = []
    if moment:
        wants.append({"id": "pick", "at": moment,
                      "label": {"it": "Il consiglio della settimana"}.get(
                          ctx.language, "The pick of the week")})
    return {"state": state, "guide": _guide(card, state, titles, picks, moment),
            "wants": wants, "path": _path(card), "show": list(SHOWS[card["stage"]]), **extra}


# ── quel che chiamano Jenny e lo schermo ────────────────────────────────────

def log(ctx, title, kind, status=None, rating=None, review=None, by=None, year=None,
        when=None, record=None):
    by_jenny = ctx.event is None
    title = _clean(title, 200)
    if not title:
        raise ctx.Refuse("`title` is empty: pass the title.") if by_jenny else _no(ctx, "no_title")
    rows = _rows(ctx, "titles")
    twin = _same(rows, title, kind)
    if record:  # lo schermo cambia proprio quella riga, anche nel titolo
        same = next((r for r in rows if r["id"] == record), None)
        if not same:
            raise _no(ctx, "gone")
        if twin and twin["id"] != record:
            raise _no(ctx, "twice")
    else:
        same = twin

    fields = {"title": title, "kind": kind}
    if review is not None and (record or str(review).strip()):
        fields["review"] = str(review).strip()[:4000]
    if by is not None and (record or _clean(by, 120)):
        fields["by"] = _clean(by, 120)
    if year is not None:
        fields["year"] = year
    if status is None:
        was = (same or {}).get("status")
        if rating is not None:  # un voto: l'ha finito (o l'aveva lasciato)
            status = "dropped" if was == "dropped" else "done"
        elif fields.get("review"):  # due parole su un titolo nuovo: l'ha visto
            status = was or "done"
        else:
            status = was or "want"
    if rating is not None:
        if status not in CLOSED:
            raise ctx.Refuse("A mark goes on a title that is `done` or `dropped`: this one is "
                             "`%s`." % status) if by_jenny else _no(ctx, "no_mark")
        fields["rating"] = rating
        fields["stars"] = "★" * rating + "☆" * (5 - rating)
    fields["status"] = status
    if status in CLOSED:
        if when:
            try:
                fields["when"] = date.fromisoformat(str(when).strip()).isoformat()
            except ValueError:
                raise ctx.Refuse("`when` must be written as YYYY-MM-DD.") from None
        elif not (same or {}).get("when"):
            fields["when"] = ctx.local[:10]

    titles = ctx.data("titles")
    row = titles.update(same["id"], **fields) if same else titles.add(**fields)
    row = {k: v for k, v in (row or {**(same or {}), **fields}).items() if k != "notebook"}

    # Il consiglio in attesa, se è questo titolo, è stato accolto.
    picks = _rows(ctx, "picks")
    pick = _open_pick(picks)
    if pick and pick.get("kind") == kind and _key(pick.get("title", "")) == _key(title):
        ctx.data("picks").update(pick["id"], answer="yes")

    answer = [{"id": "logged", "with": {"what": _line(row) + " " + status}}]
    if status in CLOSED and row.get("rating") is None:
        answer.append("ask_mark")
    return {**_close(ctx), "record": row, "answer": answer}


def set_prefs(ctx, taste=None, weekly=None, day=None, time=None):
    card = _card(ctx)
    moved = False
    if taste is not None and str(taste).strip():
        card["taste"] = str(taste).strip()[:1200]
        moved = True
    when = weekly is not None or day is not None or time is not None
    if day is not None:
        card["day"] = DAYS.index(day)
    if time is not None:
        try:  # niente strptime: nel recinto delle app non c'è
            hour, minute = (int(part) for part in str(time).strip().split(":"))
            if not (0 <= hour < 24 and 0 <= minute < 60):
                raise ValueError(time)
        except ValueError:
            raise ctx.Refuse("`time` must be written as HH:MM.") from None
        card["time"] = "%02d:%02d" % (hour, minute)
    if weekly is not None:
        card["weekly"] = "yes" if weekly else "no"
        if weekly:
            card.setdefault("day", DAY)
            card.setdefault("time", TIME)
    if not (moved or when):
        raise ctx.Refuse("Nothing to save: pass `taste`, `weekly`, `day` or `time`.")
    crossed = card["stage"] == "tastes" and "weekly" in card
    if crossed:
        card["stage"] = "diary"
    ctx.data("card").set("card", card)
    out = _close(ctx, card)
    answer = ["saved"]
    if when:
        answer.append({"id": "weekly_set", "with": {
            "weekly": _weekly(card, _next_pick(ctx, card))}})
    if crossed:
        answer += ["crossed", "diary"]
    return {**out, "answer": answer}


def suggest(ctx, title, kind, why, by=None):
    title, why = _clean(title, 200), _clean(why, 600)
    if not title or not why:
        raise ctx.Refuse("Pass the `title` and `why` it is for them.")
    known = _same(_rows(ctx, "titles"), title, kind)
    if known and known.get("status") in CLOSED:
        raise ctx.Refuse("They have already finished or dropped this title: choose another.")
    picks = _rows(ctx, "picks")
    before = _same(picks, title, kind)
    waiting = _open_pick(picks)
    if before and not (waiting and before["id"] == waiting["id"]):
        raise ctx.Refuse("You already picked this title once: choose another.")
    if not before:
        row = {"title": title, "kind": kind, "why": why, "on": ctx.local[:10], "answer": ""}
        if _clean(by, 120):
            row["by"] = _clean(by, 120)
        ctx.data("picks").add(**row)
    return {**_close(ctx), "answer": ["picked"]}


def pick_answer(ctx, answer):
    picks = _rows(ctx, "picks")
    pick = _open_pick(picks)
    if not pick:
        raise ctx.Refuse("There is no pick waiting for an answer.") if ctx.event is None \
            else _no(ctx, "no_pick")
    ctx.data("picks").update(pick["id"], answer=answer)
    if answer == "yes" and not _same(_rows(ctx, "titles"), pick.get("title", ""), pick["kind"]):
        row = {"title": pick["title"], "kind": pick["kind"], "status": "want"}
        if pick.get("by"):
            row["by"] = pick["by"]
        ctx.data("titles").add(**row)
    return {**_close(ctx), "answer": ["answered_" + answer]}


def where_are_we(ctx):
    out = _close(ctx)
    return {**out, "answer": out["guide"]}


# ── quel che chiama il quaderno ─────────────────────────────────────────────

def go_to(ctx, phase, copy=None):
    """L'utente sceglie una tappa sul foglio del percorso. Tornando ai gusti la scelta del
    consiglio della settimana si rifà; andando al diario senza averla fatta, Jenny la chiede
    lì."""
    card = _card(ctx)
    if phase not in STAGES:
        raise _no(ctx, "unknown")
    if phase == card["stage"]:
        raise _no(ctx, "here")
    card["stage"] = phase
    if phase == "tastes":
        card.pop("weekly", None)
    ctx.data("card").set("card", card)
    return _close(ctx, card, say={"id": "moved_by_hand", "with": {"to": NAMES[phase]}})


# ── quel che parte da solo ──────────────────────────────────────────────────

def start(ctx):
    return _close(ctx, say="hello")


def update(ctx):
    return _close(ctx)


def refresh(ctx):
    return _close(ctx)


def wake(ctx):
    """Il momento del consiglio: Jenny si sveglia con quel che serve per scegliere, e il
    prossimo momento è fra una settimana."""
    event = ctx.event or {}
    card = _card(ctx)
    out = _close(ctx, card, after=event.get("at") or ctx.local[:16])
    if event.get("id") != "pick" or card.get("weekly") != "yes":
        return out
    titles, picks = _rows(ctx, "titles"), _rows(ctx, "picks")
    closed = _closed(titles)
    loved = [_line(r) for r in closed if (r.get("rating") or 0) >= 4][:12]
    disliked = [_line(r) for r in closed
                if r.get("status") == "dropped" or (r.get("rating") or 5) <= 2][:8]
    wanted = [_line(r) for r in reversed(titles) if r.get("status") in OPEN][:12]
    out["say"] = {"id": "pick_time", "with": {
        "loved": loved or "nothing marked 8 or more yet",
        "disliked": disliked or "nothing yet",
        "wanted": wanted or "nothing",
        "picked": [p.get("title", "") for p in picks][-40:] or "nothing yet",
        "taste": card.get("taste") or "not written yet"}}
    return out
