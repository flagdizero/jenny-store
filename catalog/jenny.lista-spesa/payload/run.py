"""La lista della spesa: aggiungere senza doppioni, e ricordare tutto quel che si compra."""

import unicodedata


def _key(text):
    """Lo stesso nome scritto in modo diverso («Pomodori», «pomodori ») è la stessa cosa."""
    text = unicodedata.normalize("NFD", str(text).casefold())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join(text.split())


def add(ctx, what, qty=None):
    what = " ".join(str(what).split())
    if not what:
        raise ctx.Refuse("`what` is empty: pass the thing to buy.")
    qty = " ".join(str(qty or "").split())
    key = _key(what)

    items = ctx.data("items")
    same = next((i for i in items.all() if _key(i.get("what", "")) == key), None)
    if same and not same.get("done"):
        # Lo legge anche l'utente, sotto il campo dello schermo: nella sua lingua.
        if ctx.language == "it":
            raise ctx.Refuse(f"«{same['what']}» è già in lista.")
        raise ctx.Refuse(f"«{same['what']}» is already on the list.")
    if same:
        fields = {"done": False}
        if qty:
            fields["qty"] = qty
        record = items.update(same["id"], **fields)
    else:
        record = items.add(what=what, qty=qty, done=False)

    known = ctx.data("known")
    seen = next((k for k in known.all() if _key(k.get("what", "")) == key), None)
    if seen:
        known.update(seen["id"], what=what, times=int(seen.get("times") or 0) + 1)
    else:
        known.add(what=what, times=1)
    return {"record": record}


def clear_bought(ctx):
    items = ctx.data("items")
    gone = [i["id"] for i in items.all() if i.get("done")]
    for item_id in gone:
        items.delete(item_id)
    return {"cleared": len(gone)}
