# 13. Momenti e luoghi

Un'app di quaderno può **aspettare** qualcosa: un momento (il check-in delle 21:30, il giorno del
«guardarsi indietro», la sveglia del volo) o l'utente in un posto (l'aeroporto, l'albergo). Non
mette una sveglia: ogni volta che una sua funzione gira, torna **`wants`, l'elenco intero** di
quel che aspetta adesso, e il nocciolo porta i promemoria a quell'elenco.

Quando il momento arriva, o l'utente arriva nel posto, gira **il codice dell'app**, non il
modello: un'app può aspettare cento momenti senza costare un token. Jenny si sveglia solo se la
funzione torna `say`.

Vale solo per un'app con `"lives": "notebook"`.

## `wants`: sempre l'elenco intero

```python
def _wants(ctx, card):
    if card["stage"] == "done":
        return []
    out, day, clock = [], ctx.local[:10], ctx.local[11:16]
    at = card.get("checkin_time")
    if card.get("checkin") == "yes" and at:
        when = day if clock < at else (date.fromisoformat(day) + timedelta(days=1)).isoformat()
        out.append({"id": "checkin", "at": "%sT%s" % (when, at), "label": "Check-in"})
    return out


def _close(ctx, card=None, **extra):
    card = card or _card(ctx)
    return {"state": ..., "guide": ..., "wants": _wants(ctx, card), **extra}
```

(da «Come sto», ridotto)

- **Ogni volta l'elenco intero**, non un'aggiunta: il nocciolo lo confronta coi promemoria che ci
  sono e crea, sposta, toglie. Una voce che manca dall'elenco non si aspetta più; `"wants": []`
  toglie tutto.
- Per questo conviene calcolarlo **in un posto solo** (`_close`) e tornarlo da ogni funzione: una
  data corretta, un turno annullato, un aggiornamento dell'app rifanno il conto e i promemoria
  tornano quelli giusti.
- Senza la chiave `wants` nel ritorno l'elenco resta com'era.
- Al più **60** voci. L'elenco sta nel quaderno, in `data/wants.json` dell'app.

Una voce:

| Campo | Regola |
|---|---|
| `id` | il nome che l'app le dà: torna in `ctx.event["id"]`. Minuscole, cifre e `_ . : -`, fino a 64 caratteri |
| `label` | quel che l'utente legge sulla notifica e fra i promemoria (al più 80 caratteri) |
| `at` | **un momento**: `YYYY-MM-DDTHH:MM`, sull'orologio dell'utente |
| `zone` | con `at` (o `until`): l'ora è di quel fuso (`"Europe/Lisbon"`) e non segue il telefono |
| `ring` | con `at`: suona anche di notte |
| `place` | **un posto**: il nome com'è su una mappa (al più 120 caratteri) |
| `near` | con `place`: la città dove cercarlo («Rua Augusta 100» da sola può essere ovunque) |
| `until` | con `place`: dopo quest'ora (`YYYY-MM-DDTHH:MM`) non si aspetta più |
| `armed` | con `place`: `false` cerca il posto e lo mostra, ma non lo aspetta ancora (un posto di dopodomani) |

Ogni voce ha **o** `at` **o** `place`. Ogni tipo vuole la sua funzione: un momento una con
`"on": ["wake"]`, un posto una con `"on": ["arrive"]`, sennò
`wants.<id> needs a function with "on": ["wake"]`.

- Un momento passato da **meno di 24 ore** suona subito; uno più vecchio non nasce.
- Una voce già suonata che resta nell'elenco **non risuona**, finché l'app non le dà un altro
  momento o un altro posto. Per un promemoria che torna ogni sera, dai ogni volta il momento
  dopo (come sopra: oggi se l'ora non è passata, sennò domani).

## L'orologio dell'utente

Il codice di un'app non ha i fusi orari (`zoneinfo` non si importa): li ha il nocciolo, e li dà in
`ctx`.

| | Cos'è |
|---|---|
| `ctx.local` | adesso, com'è sul telefono dell'utente: `"2027-01-10T21:30:00"` (ISO, senza fuso) |
| `ctx.zone` | il nome del suo fuso (`"Europe/Rome"`), o `None` se è quello del sistema |
| `ctx.now` | adesso in UTC (`"2027-01-10T20:30:00+00:00"`): per confrontare con il `ts` dei record |
| `ctx.to_local(at, zone)` | un'ora scritta nel fuso di un posto, portata sull'orologio dell'utente: `to_local("2027-03-12T10:30", "Europe/Lisbon")` → `"2027-03-12T11:30"` (se l'utente è a Roma) |

- I momenti di `wants` si calcolano **da `ctx.local`**: `ctx.local[:10]` è la data di oggi,
  `ctx.local[11:16]` l'ora.
- Quando il telefono cambia fuso, i momenti scritti senza `zone` tengono la loro ora sul nuovo
  orologio (le 21:30 restano le 21:30). Con `zone` restano l'ora di quel posto: l'imbarco delle
  10:30 a Lisbona non si sposta.

## I luoghi

```python
def _place(want_id, spot, label, **more):
    out = {"id": want_id, "place": spot[0][:120], "label": label[:80], **more}
    if spot[1]:
        out["near"] = spot[1][:120]
    return out
```

(da «Viaggio»: `spot` è `(nome, città)`; `more` porta `until` e, se serve, `zone`)

- Il punto lo cerca **il codice**, in disparte e una volta per nome (chi ha chiamato l'app non
  aspetta la mappa), e lo tiene nel quaderno (`data/places.json`): cos'è decide quanto è larga la
  zona. Un posto non trovato si ricerca più tardi.
- L'utente vede i posti nel **foglio dei luoghi** dell'app, e lì corregge un posto sbagliato; un
  posto corretto a mano non si ricerca più.
- `ctx.place(nome, near)` dice all'app cosa sa la mappa di un posto del suo elenco: `None` se non
  è ancora stato cercato, `{"found": False}` se la mappa non lo conosce,
  `{"found": True, "name", "address", "tz", "kind"}` se sì. **Mai il punto**: la zona la fa il
  nocciolo. «Viaggio» usa `tz` per scrivere l'ora di partenza nel fuso dell'aeroporto.
- Jenny vede, a ogni turno del quaderno, i posti che l'app aspetta e quelli che la mappa non
  conosce: per questi chiede all'utente il nome giusto, e lo passa all'app.

### «Sono qui»

La posizione del telefono può perdere un arrivo. Per questo un'app che ascolta `arrive` riceve
**gratis** una funzione `arrived(place)`, che non scrivi tu: quando l'utente dice «siamo
all'albergo» (nel quaderno, o nella chat personale), Jenny la chiama, e gira la tua funzione
`arrive` con `"said": true` nell'evento. Il foglio dei luoghi ha anche un tasto «Sono qui».

## Quando il momento arriva

```json
"functions": {
  "wake":   { "description": "The evening check-in, or the day of the look back.",
              "on": ["wake"], "writes": ["card"] },
  "arrive": { "description": "The user got to a place the trip waits for.", "on": ["arrive"] }
}
```

| Evento | `ctx.event` |
|---|---|
| un momento | `{"kind": "wake", "id": "checkin", "at": "2027-01-10T21:30"}` |
| un posto | `{"kind": "arrive", "id": "…", "place": "Lisbon Airport", "near": "", "also": [...]}`, più `"said": true` se l'ha detto l'utente |

`also` sono gli altri posti dell'elenco in cui l'utente è arrivato con la stessa lettura della
posizione (due posti a cento metri): un arrivo, un messaggio. Risultano suonati anche loro.

```python
def wake(ctx):
    card = _card(ctx)
    which = (ctx.event or {}).get("id")
    crossed = _move(ctx, card)
    if crossed:
        ctx.data("card").set("card", card)
    out = _close(ctx, card)
    if which == "checkin" and card["stage"] != "done" and not diary.checked_in_today(ctx):
        out["say"] = "evening"
    return out
```

(da «Come sto»: la sera Jenny si sveglia solo se oggi il check-in manca)

- **Senza `say`** il codice ha fatto il suo, e nessun turno nasce: nessun token.
- **Con `say`** nasce un turno nella chat del quaderno: Jenny riceve la frase e scrive lei
  all'utente, con una notifica come ogni promemoria del quaderno. `{"id": "…", "with": {...},
  "ring": true}` suona anche di notte.
- Il `wants` che la funzione torna rifà i promemoria, come sempre: è qui che `wake` dà il momento
  di domani.

## Notte, tetto, guasti

- **Di notte tace.** Dalle 22 alle 7 (ora dell'utente) un turno aperto da un momento si scrive in
  chat senza far suonare il telefono, a meno che la voce o il `say` dicano `ring`. Un **arrivo**
  suona sempre: chi arriva è sveglio.
- **Un tetto.** Al più **40 turni al giorno** per app e quaderno, fra momenti, arrivi, eventi e
  tasti (`data/voice.json`). All'ultimo l'utente lo legge una volta in chat, e l'app tace fino a domani.
  Le risposte dell'utente non contano.
- I turni nati da un'app sono turni del quaderno come gli altri: l'utente li vede in chat.

### Quando la funzione fallisce

- Un momento o un arrivo la cui funzione fallisce si **riprova dopo 3 minuti**, al più **2
  volte**. Finiti i tentativi la voce risulta suonata, e l'utente legge in chat che l'app non ha
  risposto (con la `label` della voce): mai un silenzio.
- Se l'app non è più posata, è rotta, o non ha più chi ascolta, il promemoria tace e sparisce.
- Un errore di `start` o di `update` resta nel log, e l'app resta posata o aggiornata.
- Le altre regole sugli errori delle funzioni che girano da sole sono in
  [6](06-lettore.md#quando-una-funzione-che-gira-da-sola-fallisce).

## Cosa dire a Jenny

Un'app che aspetta un momento fa da sé quello che, per un'app generale, sarebbe un promemoria di
Jenny. Dillo, nell'`AGENT.md` e nelle frasi della guida, così Jenny non ne aggiunge uno doppio:
«The app itself reminds the evening check-in when today has none: add no reminder for it.»

Avanti: [14. Le frasi per Jenny](14-frasi-per-jenny.md).
