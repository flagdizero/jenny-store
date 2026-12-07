# 12. Condurre un quaderno

Un viaggio, un corso, un percorso: certi quaderni hanno **un filo** — in che tappa si è, cosa manca,
quando si passa oltre, cosa chiedere adesso. Quel filo lo tiene **un'app che conduce il
quaderno**: a ogni turno dice a Jenny cosa fare, Jenny parla con l'utente e salva le risposte
chiamando le funzioni dell'app, e l'app decide quando la tappa è chiusa.

Tutto sta nel Python dell'app. Il modello non decide il percorso: lo segue.

## Cosa la rende un'app che conduce

```json
{
  "format": 3,
  "name": "First step",
  "description": "Runs the notebook: from what the user wants to change to why it matters.",
  "lives": "notebook",
  "conducts": true,
  "says": {
    "hello": "This notebook has just been set up for the user's first step. Greet them in one line and ask what they would like to change."
  }
}
```

- **`"conducts": true`**, e solo con `"lives": "notebook"` e **senza `net`**
  (`an app that goes on the network ('net') cannot have 'says' or 'conducts'`): quel che arriva
  dalla rete non diventa mai un'istruzione per Jenny.
- **Una sola per quaderno.** Posarne una seconda viene rifiutato: `This notebook is already run by
  the app «…»: only one app runs a notebook.` Le altre app ci stanno lo stesso: tengono dati, e
  possono dire una riga breve (`tell`, [14](14-frasi-per-jenny.md)).
- Quello che dice a Jenny sono **frasi fisse** del suo `says`, scelte dal codice: come si
  scrivono è in [14. Le frasi per Jenny](14-frasi-per-jenny.md).

## Un quaderno pronto

Nella bottega un'app che conduce è un **quaderno pronto**, e si prende **sempre in un quaderno
nuovo**: in uno che c'è già le sue regole si mescolerebbero a quelle dell'utente. Il nome del
quaderno, le copertine e `private` (il quaderno nasce privato: quel che si dice lì non diventa
mai un fatto di `USER.md`) stanno nel `package.json`: [10](10-pubblicarla.md#un-quaderno-pronto).

## Il giro: guida, chiamata, risposta

```
posata ─► start ─► guide + say "hello" ─► Jenny apre la conversazione
                                              │
     ┌────────────────────────────────────────┘
     ▼
turno dell'utente ─► Jenny legge la guida ─► use_app(save, …) ─► answer: «Saved.» + la tappa dopo
     ▲                                                              │
     └───────────── fine del turno: on "turn" rifà la guida ◄───────┘
```

### `start`: il primo passo

Appena l'app è posata sul quaderno gira, una volta, la funzione con `"on": ["start"]`. È lì che
l'app dice la prima guida e apre la conversazione con un `say`:

```json
"functions": {
  "start":  { "description": "The app was just placed on the notebook.", "on": ["start"] },
  "update": { "description": "A new version was installed.", "on": ["update"] }
}
```

```python
def start(ctx):
    return _close(ctx, _card(ctx), say="hello")
```

`say` apre un turno nella chat del quaderno: Jenny riceve la frase come una richiesta dell'app
(non un messaggio dell'utente) e scrive lei all'utente, con parole sue. Senza `say`, `start`
prepara la guida e basta: Jenny la troverà al primo messaggio dell'utente.

### `guide`: cosa fare adesso

`guide` è la lista delle frasi che Jenny legge **a ogni turno** del quaderno, finché l'app non ne
torna un'altra:

```python
def _close(ctx, card, **extra):
    stage = card["stage"]
    written = {k: v for k, v in card.items() if k != "stage"}
    guide = [stage] if stage == "done" else [stage, {"id": "card", "with": {"written": written}}]
    return {"state": {"step": stage}, "guide": guide, **extra}
```

Jenny la vede così, in coda al messaggio dell'utente (non nel prompt di sistema, che resta uguale
e non rompe la cache del provider):

```
[App «First step» (`primo-passo`), which runs this notebook — not the user]
- Ask why it matters to them. Save the answer with fn "save", field `why`, in the same turn.
- On the card so far: {"goal": "walk more"}.
```

- Una voce è l'id di una frase (`"why"`) o `{"id": "card", "with": {...}}` con i valori.
- Al più **24 frasi** e **24.000 caratteri** in tutto.
- Una guida nuova **sostituisce** quella di prima; `"guide": []` la toglie.
- La guida resta nel quaderno (`data/guide.json`): la legge ogni turno, anche il giorno dopo.
- La guida torna anche a chi ha chiamato la funzione, nella stessa risposta: Jenny legge il passo
  dopo senza aspettare il turno dopo.

### `answer`: la risposta a una chiamata

`answer` sono frasi di `says` **solo per chi ha chiamato**: «salvato, e adesso chiedi questo». Non
restano per i turni dopo (quello è la guida), e quando c'è `answer` la guida non torna due volte
nella stessa risposta:

```python
def save(ctx, goal=None, why=None):
    card = _card(ctx)
    stage = card["stage"]
    if stage == "done":
        raise ctx.Refuse("The path is closed: nothing more to save.")
    value = goal if stage == "goal" else why
    if not value:
        raise ctx.Refuse('In the step "%s" you write only `%s`.' % (stage, stage))
    card[stage] = value
    card["stage"] = STAGES[STAGES.index(stage) + 1]
    ctx.data("card").set("card", card)
    return {**_close(ctx, card), "answer": ["saved", card["stage"]]}
```

Jenny chiama `use_app(app="primo-passo", fn="save", args={"goal": "walk more"})` e riceve:

```json
{"state": {"step": "why"},
 "answer": ["Saved.", "Ask why it matters to them. Save the answer with fn \"save\", field `why`, in the same turn."]}
```

### `ctx.Refuse`: dire di no, e cosa fare

Un rifiuto arriva a Jenny come `Refused: …`, e **niente** di quel che la funzione aveva scritto
viene salvato. Scrivilo per lei, in inglese, nominando quel che si può fare adesso: «In the step
"why" you write only `why`.» «Come sto» fa lo stesso con l'elenco dei campi della tappa (`In the
step "…" you write only: brings, different, checkin, checkin_time (not …).`).

## Le tappe

La tappa è un **dato dell'app**, non qualcosa che Jenny ricorda. Nelle app del catalogo sta in un
record di una collezione — «Come sto» la tiene nella scheda (`card`, campo `stage`), «Viaggio»
nel record `run` della collezione `trip` — e l'app la fa vedere all'utente col suo **percorso**
(sotto).

Il passaggio lo decide il codice, nello stesso posto per ogni strada da cui ci si arriva (una
chiamata di Jenny, un tasto, un momento, la fine di un turno). Da «Come sto», ridotto:

```python
def _move(ctx, card):
    """La tappa dopo, se quel che c'è scritto la chiude. Torna il nome della tappa nuova."""
    stage, today = card["stage"], ctx.local[:10]
    to = None
    if stage == "start" and not _missing(card):
        to = "understand"
    elif stage == "way" and card.get("look_back") and card["look_back"] <= today \
            and not _missing(card):
        to = "lookback"
    # …
    if to:
        card["stage"] = to
    return to
```

Una tappa può chiudersi anche **col tempo**: «Come sto» passa al «guardarsi indietro» il giorno
fissato, sia che arrivi prima un turno (`on: turn`), sia il momento che aspettava (`on: wake`,
[13](13-momenti-e-luoghi.md)).

## Il percorso: `path`

Il percorso è del **quaderno**, ma lo dice l'app. Sotto la testata del quaderno, sulla bacheca e in
chat, c'è una riga con la tappa di adesso fra i pallini delle altre («●●● In viaggio · giorno 3 di
7 ○○ ›»); toccata, apre il **foglio del percorso**: Adesso, i posti di oggi, le schedine della
tappa, In programma, tutte le tappe, e piegate quelle di prima. A ogni cambio di tappa la chat del
quaderno ha un segno («Prenotazioni · da Itinerario»).

Tutto questo la casa lo disegna da quel che una funzione torna in **`path`**, intero, ogni volta
che cambia (di solito in `_close`, insieme a `guide` e `wants`):

```python
"path": {
    "status": "active",                       # "done" a percorso finito
    "phases": [
        {"id": "planning", "name": {"it": "Chi parte", "en": "Who travels"},
         "components": ["chi"]},
        {"id": "checkin", "name": "Check-in", "reachable": False},
        {"id": "day", "name": {"it": "In viaggio", "en": "On the trip"},
         "components": ["oggi"],
         "copies": [{"id": "1", "name": "1 · Lisbona"}, {"id": "2", "name": "2 · Sintra"}]},
    ],
    "now": {"id": "day", "copy": "2"},
    "step": {"it": "giorno 2 di 7", "en": "day 2 of 7"},
}
```

| Chiave | Cosa vuol dire |
|---|---|
| `status` | `active` o `done` |
| `phases` | le tappe in ordine (1–20): `id` (minuscole, cifre, `-` e `_`), `name` (testo o un testo per lingua, al massimo 40 caratteri) |
| `phases[].components` | le schedine che il foglio mostra per quella tappa (id dei `components`) |
| `phases[].reachable` | `false`: sul foglio la tappa è spenta, non si tocca |
| `phases[].copies` | per una tappa che si ripete (i giorni di un viaggio, le lezioni di un corso): fino a 40 `{id, name}` |
| `now` | dov'è adesso: `{"id"}`, con `"copy"` per una tappa che si ripete |
| `step` | una riga breve per l'utente accanto al nome (al massimo 80 caratteri) |

I **nomi sono per l'utente**: nella sua lingua, non in `says` (quelle sono istruzioni per Jenny).
Quando `now` cambia, il nocciolo segna il passaggio (`from`, `to`, l'ora, chi l'ha fatto); un
passaggio fatto in un turno di Jenny si annulla col suo turno, e il segno in chat ha il suo
«annulla».

Insieme al percorso l'app dice quali schedine stanno sulla bacheca adesso: **`show`**
([5](05-componenti.md#quali-si-vedono-show)), di solito quelle della tappa.

## Cambiare tappa a mano: `go_to`

L'utente può scegliere una tappa sul foglio del percorso. Il quaderno lo **chiede** all'app, e
**decide l'app**: per questo un'app che conduce **deve** dichiarare `go_to`, con `phase` e, se una
tappa si ripete, `copy`; senza, il manifest è rifiutato (`an app that conducts declares 'go_to'`).

```json
"go_to": { "description": "The notebook's path sheet calls it when the user picks a stage. Not for you to call.",
           "params": { "phase": { "type": "string" }, "copy": { "type": "string" } },
           "required": ["phase"], "writes": ["card"] }
```

```python
REFUSE = {"here": {"it": "Il quaderno è già qui.", "en": "The notebook is already here."}}


def go_to(ctx, phase, copy=None):
    card = _card(ctx)
    if phase == card["stage"]:
        raise ctx.Refuse(REFUSE["here"].get(ctx.language) or REFUSE["here"]["en"])
    card["stage"] = phase
    ctx.data("card").set("card", card)
    return _close(ctx, card, say={"id": "moved_by_hand", "with": {"to": NAMES[phase]}})
```

- La chiama **solo il quaderno**, con `ctx.event == {"kind": "call", "by": "notebook"}`. Se la
  chiama Jenny il nocciolo la rifiuta prima dell'app: non serve controllarlo nel codice.
- Un `ctx.Refuse` qui lo legge **l'utente**, sotto la tappa, così com'è: scrivilo per lui, nella
  sua lingua (`ctx.language`, [3](03-azioni.md#cosa-cè-in-ctx)).
- Torna il `path` nuovo (e `show`, `guide`); un `say` apre un turno, così Jenny riparte dalla
  tappa nuova.
- Cosa vuol dire «andare» a una tappa lo decide l'app: «Come sto» tornando indietro rifà la scelta
  che chiude quella tappa; il Corso, andando avanti a una lezione, dà per sapute quelle prima, come
  il test d'ingresso; il Viaggio sposta la corsa e rifà i suoi momenti.

## `ctx.event`: chi ha mosso il filo

La stessa funzione gira per motivi diversi, e il codice ne tiene conto
([6](06-lettore.md#ctxevent-chi-ha-chiamato)):

```python
# «Come sto»: alla fine di un turno Jenny è già sveglia e legge la guida; il say serve
# solo quando la tappa si apre da sola (l'orologio, una scrittura dallo schermo).
def refresh(ctx):
    card = _card(ctx)
    before = card["stage"]
    if _move(ctx, card):
        ctx.data("card").set("card", card)
    out = _close(ctx, card)
    if card["stage"] == "lookback" and before == "way" and (ctx.event or {}).get("kind") != "turn":
        out["say"] = "lookback_opens"
    return out
```

- **Jenny chiama** (`ctx.event is None`): un `say` non apre un turno nuovo — Jenny è già sveglia —
  e le torna come `answer`.
- **Un tasto dello schermo** (`{"kind": "call", "by": "screen"}`) o **una tappa scelta sul
  foglio del percorso** (`{"kind": "call", "by": "notebook"}`, solo `go_to`): un `say` apre un
  turno. «Viaggio» chiude l'itinerario solo col tasto Conferma, e rifiuta la stessa funzione se
  la chiama Jenny.
- **Un evento** (`turn`, `write`, `wake`, `arrive`, `start`, `update`, l'orologio): un `say` apre
  un turno, nei limiti di [13](13-momenti-e-luoghi.md#notte-tetto-guasti).

## Le risposte dalle notifiche

Un'app che conduce si incontra spesso da una notifica del quaderno («fatto il check-in?»). Se
l'utente risponde scrivendo nella notifica, senza aprire il quaderno, la risposta entra **nella chat del quaderno**
(non in quella personale), come un suo messaggio: Jenny la legge lì, con la guida dell'app davanti.

## `use_app`, `AGENT.md` e le funzioni di servizio

- Jenny usa l'app che conduce come ogni app: `use_app(app, fn, args)`. Lo slug è nella prima riga
  della guida, apposta.
- Dai una funzione che ridice la guida (`where_are_we`): Jenny la chiama quando ha perso il filo.

  ```python
  def where_are_we(ctx):
      out = _close(ctx, _card(ctx))
      return {**out, "answer": out["guide"]}
  ```

- Una funzione `"on": ["update"]` riporta i dati alla forma nuova dopo un aggiornamento e rifà la
  guida (`return _close(ctx, _card(ctx))`).
- Nell'`AGENT.md` scrivi che l'app conduce, come si salva, e **cosa fa da sola**, così Jenny non
  lo rifà: «The app itself reminds the evening check-in when today has none, and opens the look
  back on its date: add no reminder for either.»

## Annullare

Quel che una funzione scrive perché Jenny l'ha chiamata torna indietro con il suo turno, guida
compresa ([8](08-jenny-e-l-app.md#annullare-un-turno)). Quel che l'app fa da sola (`start`, un
momento, la fine di un turno, un tasto, una tappa scelta a mano) non si annulla con un turno.

Avanti: [13. Momenti e luoghi](13-momenti-e-luoghi.md).
