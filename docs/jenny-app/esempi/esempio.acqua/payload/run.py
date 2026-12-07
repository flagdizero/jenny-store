"""I bicchieri di oggi. Il giorno si scrive nel record con l'orologio dell'utente
(``ctx.local``): ``ts`` è in UTC, e vicino alla mezzanotte darebbe il giorno sbagliato."""
GOAL = 8


def _state(glasses, day):
    return {"state": {"today": len(glasses.find(day=day)), "goal": GOAL}}


def one_more(ctx):
    glasses, day = ctx.data("glasses"), ctx.local[:10]
    glasses.add(day=day)
    return _state(glasses, day)


def one_less(ctx):
    glasses, day = ctx.data("glasses"), ctx.local[:10]
    mine = glasses.find(day=day)
    if not mine:
        raise ctx.Refuse("No glass today to take back.")
    glasses.delete(mine[-1]["id"])
    return _state(glasses, day)


def count(ctx):
    return _state(ctx.data("glasses"), ctx.local[:10])
