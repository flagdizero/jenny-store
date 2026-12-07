"""I numeri del diario dai dati grezzi del quaderno: i punteggi dei questionari, umore ed
energia di oggi, e dove sta la seduta. Nessuna rete, nessun punteggio scritto da altri.
Le stesse regole sono ripetute in ``app/index.html`` solo per mostrare lo storico."""
from datetime import datetime, timedelta

# La seduta: il modello non conta i turni, li conta questo codice a ogni turno del quaderno.
ASK_AT = 15        # a questo scambio Jenny chiede, una volta, se fermarsi o continuare
CLOSE_AT = 30      # qui si chiude comunque: «ci sentiamo domani»
PER_DAY = 1        # sedute al giorno; dopo, «domani»
STALE_HOURS = 3    # una seduta aperta e mai chiusa da più di tanto non è più aperta

BANDS = {
    "phq8": ((4, "none"), (9, "mild"), (14, "moderate"), (19, "moderately severe"), (24, "severe")),
    "gad7": ((4, "minimal"), (9, "mild"), (14, "moderate"), (21, "severe")),
}
NAMES = {"phq8": "PHQ-8", "gad7": "GAD-7", "asrs6": "ASRS-6", "pcptsd5": "PC-PTSD-5"}


def _when(row):
    try:
        return datetime.fromisoformat(str(row.get("ts", "")).replace("Z", "+00:00"))
    except ValueError:
        return None


def _local_day(row):
    when = _when(row)
    return when.astimezone().date() if when else None


def _ints(row):
    return [int(a) for a in (row.get("answers") or []) if not isinstance(a, bool)]


def score(test, row):
    """Il punteggio di una compilazione, dalle sole risposte."""
    if test in ("phq8", "gad7"):
        return sum(_ints(row))
    if test == "asrs6":
        ans = _ints(row)
        return sum(1 for i, a in enumerate(ans[:6]) if a >= (2 if i < 3 else 3))
    if row.get("event") is not True:  # pcptsd5: nessun evento, punteggio 0
        return 0
    return sum(1 for a in (row.get("answers") or [])[:5] if a is True)


def band(test, value):
    if test in BANDS:
        return next(name for top, name in BANDS[test] if value <= top)
    return "positive screen" if value >= (4 if test == "asrs6" else 3) else "negative"


def rows(ctx, name):
    """Le righe di una collezione, dalla più vecchia."""
    got = ctx.data(name)
    return list(got.all()) if hasattr(got, "all") else list(got)


def today_value(ctx, field, today):
    """L'ultimo check-in, fra 0 e 10.

    Un giorno senza check-in tiene il valore dell'ultimo: fino al 02/12/2026 ripartiva da 5,
    e il grafico e il «guardarsi indietro» si riempivano di 5 che nessuno aveva dato. Il 5
    resta solo prima del primo check-in. I tasti +/- della bacheca non ci sono più dal
    03/12/2026: la bacheca legge e basta, il check-in si fa nell'app.
    """
    mine = [r for r in rows(ctx, "checkins") if r.get(field) is not None]
    start = mine[-1] if mine else None
    value = int(start[field]) if start else 5
    return max(0, min(10, value))


def _local(row):
    when = _when(row)
    return when.astimezone() if when else None


def session(ctx):
    """Dove sta la seduta di oggi, in una frase per Jenny, e quanti scambi conta.

    Aperta: l'ultimo `session_start` senza un `session_end` dopo, e non più vecchio di
    STALE_HOURS. Gli scambi sono i turni dell'utente nel quaderno dopo l'apertura.
    """
    now = datetime.fromisoformat(ctx.now).astimezone()
    starts = [w for w in (_local(r) for r in rows(ctx, "session-starts")) if w]
    ends = [w for w in (_local(r) for r in rows(ctx, "session-ends")) if w]
    today = now.date()
    held_today = sum(1 for w in starts if w.date() == today)
    start = max(starts) if starts else None
    is_open = (start is not None and not any(e > start for e in ends)
               and now - start < timedelta(hours=STALE_HOURS))
    if not is_open:
        if held_today >= PER_DAY:
            return ("Today's session is done: if they ask for another, the next one is "
                    "tomorrow."), -1
        return "", -1
    since = start.strftime("%H:%M")
    n = len(ctx.events("turn", start.isoformat()))
    if n >= CLOSE_AT:
        return (f"Session at {n} exchanges: close it now with the skill's closing.md, "
                "and say you go on tomorrow."), n
    if n == ASK_AT:
        return (f"Session at exchange {ASK_AT}: ask now, once, whether they want to stop "
                f"here or go on until {CLOSE_AT}."), n
    return f"Session open since {since}, exchange {n} of {CLOSE_AT}.", n


def numbers(ctx):
    """Lo stato del diario: umore ed energia di oggi, l'ultimo punteggio di ogni
    questionario (-1: mai fatto), l'ultimo fatto con la sua fascia, la seduta."""
    today = datetime.fromisoformat(ctx.now).astimezone().date()
    out = {"mood": today_value(ctx, "mood", today), "energy": today_value(ctx, "energy", today)}
    latest = None
    for test in NAMES:
        done = rows(ctx, test)
        if not done:
            out[test] = -1
            continue
        out[test] = score(test, done[-1])
        when = _when(done[-1])
        if when and (latest is None or when >= latest[0]):
            latest = (when, test)
    out["last_test"] = result(latest[1], out[latest[1]]) if latest else "—"
    out["session"], _n = session(ctx)
    return out


def result(test, value):
    return f"{NAMES[test]} {value} · {band(test, value)}"


def checked_in_today(ctx):
    today = datetime.fromisoformat(ctx.now).astimezone().date()
    return any(_local_day(r) == today for r in rows(ctx, "checkins"))
