"""Watch this page: the notebook that watches pages Jenny visits herself.

The user saves a link and what to watch for in words ("tell me when it drops
under 300 euros"). Jenny translates it once into a small rule (op + target);
the app only keeps that rule and judges every check from it. The checks are
opened by ``wants`` moments (one or two a day, all watches in the same turn):
Jenny visits each URL with her own web tools and saves what she saw with
``record_check``. A hit is told to the user; the board shows the counts.
"""
import re
import unicodedata
from datetime import date, timedelta

OPS = ("below", "contains", "disappeared", "changed")
STATUS = ("ok", "hit", "error")
DEFAULT_TIMES = ["09:00", "19:00"]

TEXTS = {
    "no_url": {"it": "Serve il link completo da controllare.",
               "en": "`url` is empty: pass the full https link to watch."},
    "bad_url": {"it": "Il link deve cominciare con http:// o https://.",
                "en": "`url` must start with http:// or https://."},
    "no_ask": {"it": "Dimmi anche cosa guardare.",
               "en": "`ask` is empty: pass what to watch for, in the user's words."},
    "dup": {"it": "Questa pagina è già controllata.",
            "en": "That page is already watched: change it with `watch_update`."},
    "no_watch": {"it": "Questo controllo non c'è più.",
                 "en": "There is no such watch: read `watches.query` for its id."},
    "bad_rule": {"it": "La regola è una fra: below, contains, disappeared, changed.",
                 "en": "`rule_op` is one of: below, contains, disappeared, changed."},
    "no_target": {"it": "Manca il valore della regola: il prezzo o il testo.",
                  "en": "Pass `rule_target`: the number for below, the text for contains and disappeared."},
    "bad_target": {"it": "Il prezzo non si legge: scrivilo come numero.",
                   "en": "`rule_target` for below must read as a number."},
    "no_price": {"it": "Prezzo non trovato nella pagina.",
                 "en": "No price in `observed`: look at the page again and pass the price you see, or `status` error when the page cannot be read."},
    "bad_status": {"it": "Lo stato è uno fra: ok, hit, error.",
                   "en": "`status` is one of: ok, hit, error."},
    "bad_times": {"it": "Gli orari si scrivono HH:MM, da uno a quattro.",
                  "en": "`times` is one to four hours, each written as HH:MM."},
    "gone": {"it": "Questo controllo non c'è più.",
             "en": "There is no such watch: read `watches.query` for its id."},
}


def _text(ctx, key, user=True):
    texts = TEXTS[key]
    return (texts.get(ctx.language) if user else None) or texts["en"]


def _no(ctx, key):
    by = (ctx.event or {}).get("by")
    return ctx.Refuse(_text(ctx, key, user=by in ("screen", "notebook")))


def _key(text):
    text = unicodedata.normalize("NFD", str(text).casefold())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join(text.split())


def _clean(text, limit):
    return " ".join(str(text or "").split())[:limit]


def _rows(ctx, name):
    return [{k: v for k, v in r.items() if k != "notebook"}
            for r in ctx.data(name).all()]


def _today(ctx):
    return ctx.local[:10]


def _norm_url(url):
    url = _clean(url, 2000)
    if not re.match(r"(?i)^https?://[^/\s]+\.[^/\s]{2,}", url):
        return None
    return url


def _url_key(url):
    return _clean(url, 2000).casefold().rstrip("/")


def _parse_number(text):
    """First number that reads as a price, or None. Heuristic, no locale."""
    for raw in re.findall(r"\d[\d.\s]*[,.]\d{1,2}|\d[\d.\s]*", str(text)):
        num = raw.replace(" ", "")
        if "," in num and "." in num:
            num = num.replace(".", "").replace(",", ".")
        elif "," in num:
            num = num.replace(",", ".")
        elif num.count(".") > 1:
            num = num.replace(".", "")
        elif num.count(".") == 1:
            head, tail = num.split(".")
            num = head + tail if len(tail) == 3 and head != "0" else head + "." + tail
        try:
            return float(num)
        except ValueError:
            continue
    return None


def _derive_rule(ask, rule_op=None, rule_target=None):
    """The user's words become a small rule, once. Explicit op wins."""
    low = _key(ask or "")
    if rule_op is not None:
        if rule_op not in OPS:
            return None, None, "bad_rule"
        if rule_op in ("contains", "disappeared") and not _clean(rule_target, 500):
            return None, None, "no_target"
        if rule_op == "below":
            target = _parse_number(rule_target or "")
            if target is None:
                return None, None, "bad_target"
            return "below", str(target), None
        return rule_op, _clean(rule_target, 500), None
    if any(w in low for w in ("sparisce", "sparito", "scompare", "non c'e piu",
                              "esaurito", "finisce", "disappears", "gone",
                              "sold out", "out of stock")):
        return None, None, "no_target"
    if any(w in low for w in ("contiene", "compare", "appare", "esce",
                              "contains", "appears", "shows")):
        return None, None, "no_target"
    price = _parse_number(rule_target or ask or "")
    if price is not None and any(w in low for w in ("sotto", "meno di", "inferiore",
                                                   "scende", "scendere", "calo",
                                                   "under", "below", "drops",
                                                   "less than", "<", "€", "euro")):
        return "below", str(price), None
    return "changed", "", None


def _judge(op, target, observed, last_seen):
    """Hit or not, from the rule and what Jenny saw. None means: look again."""
    seen = _clean(observed, 500)
    if op == "below":
        price = _parse_number(seen)
        if price is None:
            return None
        return "hit" if price < float(target) else "ok"
    low, want = seen.casefold(), (target or "").casefold()
    if op == "contains":
        return "hit" if want and want in low else "ok"
    if op == "disappeared":
        return "hit" if want and want not in low else "ok"
    return "hit" if last_seen and seen != last_seen else "ok"


def _prefs(ctx):
    got = ctx.data("prefs").get("prefs") or {}
    times = got.get("times") or list(DEFAULT_TIMES)
    return [t for t in times if isinstance(t, str)][:4] or list(DEFAULT_TIMES)


def _wants(ctx, after=None):
    watches = _rows(ctx, "watches")
    if not watches:
        return []
    try:
        today = date.fromisoformat(ctx.local[:10])
    except ValueError:
        return []
    clock = ctx.local[11:16]
    out = []
    for i, at in enumerate(sorted(set(_prefs(ctx)))):
        moment = "%sT%s" % (today.isoformat(), at)
        if clock >= at:
            moment = "%sT%s" % ((today + timedelta(days=1)).isoformat(), at)
        if after and moment <= after[:16]:
            moment = "%sT%s" % ((date.fromisoformat(moment[:10]) + timedelta(days=1)).isoformat(), at)
        out.append({"id": "check_%d" % (i + 1), "at": moment,
                    "label": "Check the watched pages"})
    return sorted(out, key=lambda w: w["at"])


def _state(ctx):
    watches = _rows(ctx, "watches")
    hits = [w for w in watches if w.get("status") == "hit"]
    last = sorted((w.get("last_check") or "" for w in watches), reverse=True)
    return {"active": len(watches), "hits": len(hits),
            "last_run": (last[0][:16].replace("T", " ") if last and last[0] else "—")}


def _tell(state):
    if not state["active"]:
        return "No watched pages."
    if state["hits"]:
        return "%d watched, %d hit." % (state["active"], state["hits"])
    return "%d watched, no hits." % state["active"]


def _close(ctx, after=None, **extra):
    state = _state(ctx)
    return {"state": state, "tell": _tell(state)[:240],
            "wants": _wants(ctx, after), **extra}


# ── what Jenny and the screen call ─────────────────────────────────────

def watch_add(ctx, url, ask, name=None, rule_op=None, rule_target=None):
    link = _norm_url(url or "")
    if not _clean(url, 2000):
        raise _no(ctx, "no_url")
    if link is None:
        raise _no(ctx, "bad_url")
    if not _clean(ask, 500):
        raise _no(ctx, "no_ask")
    if any(_url_key(w.get("url", "")) == _url_key(link) for w in _rows(ctx, "watches")):
        raise _no(ctx, "dup")
    op, target, problem = _derive_rule(ask, rule_op, rule_target)
    if problem:
        raise _no(ctx, problem)
    title = _clean(name, 80) or _clean(ask, 80)
    ctx.data("watches").add(url=link, ask=_clean(ask, 500), name=title,
                            rule_op=op, rule_target=target or "",
                            last_seen="", last_check="", status="ok")
    return {**_close(ctx), "answer": ["saved"]}


def watch_update(ctx, record, url=None, ask=None, name=None,
                 rule_op=None, rule_target=None):
    row = next((r for r in _rows(ctx, "watches") if r.get("id") == record), None)
    if row is None:
        raise _no(ctx, "gone")
    fields = {}
    if url is not None:
        link = _norm_url(url)
        if link is None:
            raise _no(ctx, "bad_url")
        if any(w["id"] != record and _url_key(w.get("url", "")) == _url_key(link)
               for w in _rows(ctx, "watches")):
            raise _no(ctx, "dup")
        fields["url"] = link
    if ask is not None:
        if not _clean(ask, 500):
            raise _no(ctx, "no_ask")
        fields["ask"] = _clean(ask, 500)
    if name is not None:
        fields["name"] = _clean(name, 80) or row.get("name", "")
    op = rule_op if rule_op is not None else row.get("rule_op", "changed")
    target = rule_target if rule_target is not None else row.get("rule_target", "")
    if rule_op is not None or rule_target is not None or ask is not None:
        base = ask if ask is not None else row.get("ask", "")
        if rule_op is None and ask is not None:
            op, target, problem = _derive_rule(base, None, None)
        else:
            op, target, problem = _derive_rule(base, op, target)
        if problem:
            raise _no(ctx, problem)
        fields.update(rule_op=op, rule_target=target or "",
                       last_seen="", last_check="", status="ok")
    if not fields:
        out = _close(ctx)
        return {**out, "answer": ["saved"]}
    ctx.data("watches").update(record, **fields)
    return {**_close(ctx), "answer": ["saved"]}


def watch_delete(ctx, record):
    row = next((r for r in _rows(ctx, "watches") if r.get("id") == record), None)
    if row is None:
        raise _no(ctx, "gone")
    ctx.data("watches").delete(row["id"])
    out = _close(ctx)
    return {**out, "answer": [{"id": "removed",
                               "with": {"what": row.get("name", "")}}]}


def record_check(ctx, record, observed, status=None, note=None):
    row = next((r for r in _rows(ctx, "watches") if r.get("id") == record), None)
    if row is None:
        raise _no(ctx, "gone")
    seen = _clean(observed, 500)
    if status is not None and status not in STATUS:
        raise _no(ctx, "bad_status")
    if status is None:
        judged = _judge(row.get("rule_op", "changed"),
                        row.get("rule_target", ""), seen, row.get("last_seen", ""))
        if judged is None:
            raise _no(ctx, "no_price")
        status = judged
    if status == "error":
        ctx.data("watches").update(row["id"], status="error",
                                   last_check=ctx.now)
    else:
        ctx.data("watches").update(row["id"], status=status,
                                   last_seen=seen, last_check=ctx.now)
    out = _close(ctx)
    if status == "hit":
        return {**out, "answer": [{"id": "hit", "with": {
            "name": row.get("name", ""), "observed": seen[:200]}}]}
    return {**out, "answer": ["saved"]}


def set_schedule(ctx, times):
    clean = []
    for raw in times or []:
        try:
            hour, minute = (int(p) for p in str(raw).strip().split(":"))
            if not (0 <= hour < 24 and 0 <= minute < 60):
                raise ValueError(raw)
        except ValueError:
            raise _no(ctx, "bad_times") from None
        clean.append("%02d:%02d" % (hour, minute))
    if not 1 <= len(clean) <= 4:
        raise _no(ctx, "bad_times")
    ctx.data("prefs").set("prefs", {"times": sorted(set(clean))})
    out = _close(ctx)
    return {**out, "answer": [{"id": "schedule_saved",
                               "with": {"times": ", ".join(sorted(set(clean)))}}]}


# ── what runs alone ────────────────────────────────────────────────────

def start(ctx):
    return _close(ctx, say="hello")


def update(ctx):
    return _close(ctx)


def refresh(ctx):
    return _close(ctx)


def wake(ctx):
    """A check time came: open one turn where Jenny visits every page."""
    event = ctx.event or {}
    out = _close(ctx, after=event.get("at") or ctx.local[:16])
    if not _rows(ctx, "watches"):
        return out
    return {**out, "say": {"id": "check_due"}}
