# Quante parole sa chi usa questo quaderno: l'ultima risposta su ogni parola.
# Non va in rete. Gira dopo ogni scrittura (``"on": ["write"]``): la schedina segue le risposte.


def count(ctx):
    words = [w["id"] for w in ctx.data("words").all()]
    last = {}
    for a in ctx.data("answers").all():  # dal più vecchio: l'ultima vince
        last[a.get("word")] = bool(a.get("known"))
    known = sum(1 for w in words if last.get(w))
    return {"state": {"known": known, "total": len(words), "left": len(words) - known}}
