"""La guida del viaggio: quel che Jenny sa già di un posto prima di arrivarci.

Un posto si spiega all'arrivo, un percorso si dice quando è ora di muoversi: se la ricerca
la si fa in quel momento, il messaggio arriva tardi, e all'estero (in roaming, con la rete
che va e viene) è proprio la ricerca a saltare. Quindi si cerca prima:

- una volta, a casa, quel che non cambia in settimane: la storia di un posto, come ci si
  arriva, come si va dall'aeroporto all'albergo, cosa c'è intorno all'albergo
  (``story`` e ``practical``, preparati nei giorni prima di partire: :func:`missing`);
- la sera prima, quel che cambia di giorno in giorno: gli orari e le chiusure di domani,
  gli eventi, il tempo, gli scioperi (``day``, con la data a cui vale).

Dal vivo resta solo quel che cambia di ora in ora: il gate e i ritardi del volo.

Una voce per posto, nella collezione ``guide``, con la chiave del posto
(``moments.spot_key``): la scrive solo Jenny, con ``save_guide``. Niente qui sa di
``ctx``: le voci le carica :meth:`Book.load`.
"""

from datetime import date, timedelta

from . import moments
from .shape import FIRST_HOTEL, STAGE

COLLECTION = "guide"
STORY_MAX, PRACTICAL_MAX, DAY_MAX = 700, 700, 500
PREPARE_AT_ONCE = 6  # quanti posti in un turno di preparazione: il resto, al giro dopo
# I momenti in cui Jenny prepara anche le note di domani: la sera di ogni giorno, e la
# vigilia della partenza per il primo.
REFRESH_AT = ("evening", "recap")
# Le sveglie: se la sera prima le note di oggi non si sono potute preparare (la ricerca
# non ha risposto, o la sera non c'è stata), le si cerca adesso, e Jenny dice di averlo fatto.
MORNING = ("wake_up", "day_wake", "ret_wake")

# A cosa serve la voce di un posto, detto a Jenny quando la prepara.
ROLES = {
    "see": "a place to see: its story and one curious fact; how to get in, the ticket, "
           "the usual opening hours",
    "arrival": "where the user arrives: how to get from here to the hotel ({hotel}), "
               "with the means, the price and the last runs",
    "hotel": "the hotel: what is around it, and where to eat nearby",
    "departure": "where the user leaves from: how to get here from the hotel, and how long "
                 "before departure to be there",
}


def _flat(value):
    return " ".join(str(value or "").lower().split())


def _hotel_of(book, on_day):
    """La voce dell'albergo dove si dorme la notte di *on_day* (``YYYY-MM-DD``)."""
    for item in book.items("hotels"):
        f = item["fields"]
        if f.get("address") and str(f.get("from_day") or "") <= on_day \
                < str(f.get("to_day") or ""):
            return f
    return None


def wanted(book):
    """Ogni posto che la guida deve avere, nell'ordine del viaggio:
    ``{chiave: {"place", "near", "roles", "days", "hotel"}}``. Un posto può servire a più
    cose (l'aeroporto dove si arriva è spesso quello da cui si riparte) e in più giorni:
    *roles* e *days* le dicono tutte."""
    out = {}

    def add(name, near, role, on_day=None, **more):
        if not isinstance(name, str) or not name.strip():
            return
        key = moments.spot_key((name, near))
        want = out.setdefault(key, {"place": name.strip(), "near": near, "roles": [],
                                    "days": []})
        if role not in want["roles"]:
            want["roles"].append(role)
        if on_day and on_day not in want["days"]:
            want["days"].append(on_day)
        want.update(more)

    first = book.record(FIRST_HOTEL).get("address")
    outbound, back = book.fields("outbound"), book.fields("return")
    add(outbound.get("to_place"), None, "arrival", str(outbound.get("arrival") or "")[:10]
        or None, hotel=first or "not booked yet")
    for item in book.items("hotels"):
        f = item["fields"]
        add(f.get("address"), f.get("town"), "hotel", f.get("from_day"))
    for day in book.items("days"):
        when = day["fields"].get("date")
        for name in day["fields"].get("see") or []:
            add(name, book.near(("@", "see"), day), "see", when)
    add(back.get("from_place"), None, "departure", str(back.get("departure") or "")[:10]
        or None)
    return out


def asked(want):
    """A cosa serve la voce di un posto, detto a Jenny che la prepara."""
    return "; and ".join(ROLES[r].format(hotel=want.get("hotel") or "not booked yet")
                         for r in want["roles"])


def missing(book):
    """I posti che la guida non ha ancora (storia o parte pratica), nell'ordine."""
    out = []
    for key, want in wanted(book).items():
        have = book.guide.get(key) or {}
        if not have.get("practical") or ("see" in want["roles"] and not have.get("story")):
            out.append(want)
    return out


def match(book, name):
    """La chiave del posto del viaggio che *name* nomina, o ``None``."""
    want = _flat(name)
    if not want:
        return None
    hits = [key for key, w in wanted(book).items() if _flat(w["place"]) == want]
    if not hits:
        hits = [key for key, w in wanted(book).items()
                if _flat(w["place"]).split(",")[0] == want.split(",")[0]]
    return hits[0] if len(hits) == 1 else None


def shown(book, key, on_day=None):
    """Una voce come la legge Jenny: il posto, quel che sa, e quando l'ha controllato.
    Le note di un giorno entrano solo per *on_day* (o per tutti i giorni a venire)."""
    have = book.guide.get(key) or {}
    want = wanted(book).get(key) or {}
    out = {"place": want.get("place") or have.get("place")}
    for name in ("story", "practical"):
        if have.get(name):
            out[name] = have[name]
    if have.get("checked"):
        out["checked"] = have["checked"]
    days = have.get("days") or {}
    for when in sorted(days):
        if (on_day and when == on_day) or (not on_day and when >= book.now.date().isoformat()):
            out.setdefault("for_the_day", {})[when] = days[when]
    return out


def today(book):
    """Le voci della tappa di adesso: per i messaggi di oggi, senza cercare niente."""
    stage = book.run["stage"]
    if stage not in ("leaving", "arrived", "day", "return"):
        return []
    on = book.now.date().isoformat()
    keys = []
    want = wanted(book)
    if stage in ("leaving", "arrived"):
        keys += [k for k, w in want.items() if "arrival" in w["roles"]]
        first = book.record(FIRST_HOTEL)
        if first.get("address"):
            keys.append(moments.spot_key((first["address"], first.get("town"))))
    elif stage == "day":
        day = moments.day_item(book)
        on = str((day or {}).get("fields", {}).get("date") or on)
        keys += [k for k, w in want.items() if "see" in w["roles"] and on in w["days"]]
        hotel = _hotel_of(book, on)
        if hotel:
            keys.append(moments.spot_key((hotel["address"], hotel.get("town"))))
    else:
        keys += [k for k, w in want.items()
                 if ("see" in w["roles"] and on in w["days"]) or "departure" in w["roles"]]
    return [shown(book, k, on) for k in dict.fromkeys(keys)
            if k in want and book.guide.get(k)]


def tomorrow(book):
    """I posti di domani (la data e i nomi), per le note che si preparano la sera prima.
    Il primo giorno lo prepara la vigilia della partenza; l'ultimo, la sera prima del
    ritorno."""
    stage = STAGE.get(book.run["stage"])
    if stage is None:
        return None, []
    if stage["key"] == "eve":
        on = str(book.fields("outbound").get("arrival") or "")[:10]
    else:
        on = (book.now.date() + timedelta(days=1)).isoformat()
    if not on:
        return None, []
    return on, [w["place"] for w in _on_day(book, on).values()]


def unchecked(book):
    """I posti di oggi senza le note di oggi (la data e i nomi): una sveglia li cerca."""
    stage = STAGE.get(book.run["stage"])
    if stage is None:
        return None, []
    if stage["key"] == "leaving":
        on = str(book.fields("outbound").get("arrival") or "")[:10]
    else:
        on = book.now.date().isoformat()
    if not on:
        return None, []
    return on, [w["place"] for key, w in _on_day(book, on).items()
                if on not in ((book.guide.get(key) or {}).get("days") or {})]


def _on_day(book, on):
    """I posti dove si va il giorno *on*: quelli da vedere, e gli aeroporti e le stazioni."""
    return {key: w for key, w in wanted(book).items()
            if on in w["days"] and set(w["roles"]) & {"see", "departure", "arrival"}}


def check(book, raw):
    """Le voci di una scrittura di ``save_guide``: ``([(chiave, voce)], errori)``."""
    if not isinstance(raw, list) or not raw:
        return [], ["entries must be a non-empty list"]
    out, errs = [], []
    trip_days = {str(d["fields"].get("date")) for d in book.items("days")
                 if d["fields"].get("date")}
    for n, item in enumerate(raw, 1):
        where = "entry %d" % n
        if not isinstance(item, dict):
            errs.append("%s: must be an object" % where)
            continue
        key = match(book, item.get("place"))
        if key is None:
            errs.append('%s: "%s" is not a place of this trip (the places are: %s)' % (
                where, item.get("place"),
                ", ".join('"%s"' % w["place"] for w in wanted(book).values())))
            continue
        entry_out = {}
        for name, cap in (("story", STORY_MAX), ("practical", PRACTICAL_MAX)):
            value = item.get(name)
            if value in (None, ""):
                continue
            if not isinstance(value, str):
                errs.append("%s: %s must be a text" % (where, name))
            elif len(value) > cap:
                errs.append("%s: %s is %d characters, at most %d: shorten it" % (
                    where, name, len(value), cap))
            else:
                entry_out[name] = " ".join(value.split())
        notes, on = item.get("day_notes"), item.get("for_day")
        if notes not in (None, ""):
            try:
                date.fromisoformat(str(on))
            except ValueError:
                errs.append('%s: day_notes need for_day, a date of the trip "YYYY-MM-DD"'
                            % where)
                on = None
            if on is not None and str(on) not in trip_days:
                errs.append("%s: for_day %s is not a day of this trip" % (where, on))
            elif on is not None and not isinstance(notes, str):
                errs.append("%s: day_notes must be a text" % where)
            elif on is not None and len(notes) > DAY_MAX:
                errs.append("%s: day_notes is %d characters, at most %d: shorten it" % (
                    where, len(notes), DAY_MAX))
            elif on is not None:
                entry_out["day"] = (str(on), " ".join(notes.split()))
        if not entry_out:
            errs.append("%s: nothing to save (story, practical or day_notes)" % where)
            continue
        out.append((key, entry_out))
    return out, errs


def apply(book, writes):
    """Mette le voci nella guida. Una storia o una parte pratica nuova rifà la data del
    controllo; le note di un giorno restano per quel giorno, e quelle passate si tolgono."""
    today_iso = book.now.date().isoformat()
    want = wanted(book)
    for key, new in writes:
        have = dict(book.guide.get(key) or {})
        have["place"] = want[key]["place"]
        if "story" in new or "practical" in new:
            have.update({k: v for k, v in new.items() if k in ("story", "practical")})
            have["checked"] = today_iso
        if "day" in new:
            on, text = new["day"]
            days = {d: t for d, t in (have.get("days") or {}).items() if d >= today_iso}
            days[on] = text
            have["days"] = days
        book.guide[key] = have
