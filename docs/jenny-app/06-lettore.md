# 6. Le funzioni che girano da sole

Una funzione Python non la chiama solo qualcuno. Con `every` la fa girare l'orologio, con `on` un
evento: **senza il modello**, senza costare un token. È così che un'app legge un sensore ogni
mezz'ora, ricalcola un totale dopo ogni scrittura, conta i turni di una seduta, o si sveglia al
momento che aspettava. Quello che la funzione torna in `state` diventa lo **stato** dell'app: il
valore che le schedine, lo schermo e Jenny leggono.

(Fino al formato 2 questo era il «lettore»: un `reader` in `app.json` e una `run(ctx)` in
`run.py`. Non esiste più: con `reader` l'app si carica rotta.)

## `every` e `on`

```json
"functions": {
  "refresh": { "description": "Read the plants' humidity from the hub", "net": "read", "every": 30 },
  "total":   { "description": "Recompute the total after every change", "on": ["write"] },
  "counts":  { "description": "Counts again: the numbers of the diary, the session, the step",
               "on": ["write", "turn"], "every": 60, "writes": ["card"] }
}
```

| Campo | Regola |
|---|---|
| `every` | minuti fra due giri, da **15** a **1440** (una volta al giorno). L'orologio dei quaderni passa ogni quarto d'ora |
| `on` | gli eventi che la fanno girare (sotto). Si possono mettere insieme a `every` |

Una funzione con `every` o `on` **non può avere parametri obbligatori** (nessuno li darebbe), e il
suo `timeout` arriva al più a 60 s: queste funzioni girano in un gruppo di due thread per tutte le
app, e dietro di loro aspetta il turno dell'utente.

Gli eventi:

| Evento | Quando | Per |
|---|---|---|
| `write` | i dati dell'app sono cambiati: Jenny, lo schermo, il quaderno, o un turno annullato che li ha rimessi com'erano | ricalcolare un totale, uno stato |
| `turn` | un turno dell'utente nella chat del quaderno è finito (non il turno di un promemoria) | contare gli scambi, rifare la guida sull'ora di adesso |
| `start` | l'app è appena stata posata sulla bacheca di un quaderno | la prima guida e il primo messaggio di un'app che conduce: [12](12-condurre-un-quaderno.md) |
| `update` | è arrivata una versione nuova dell'app; i dati sono ancora quelli di prima | portare i dati alla forma nuova, e ridire cosa aspetta |
| `wake` | è venuto un momento che l'app aspettava (`wants`) | [13](13-momenti-e-luoghi.md) |
| `arrive` | l'utente è arrivato in un posto che l'app aspettava (`wants`) | [13](13-momenti-e-luoghi.md) |

- `start`, `update`, `wake` e `arrive`: **una funzione sola per app** per ognuno
  (`only one function can listen to 'wake'`). `start`, `wake` e `arrive` solo per un'app di
  quaderno; `turn` succede solo nei quaderni.
- `write` gira **un attimo dopo** (1,5 s), e una volta sola per una raffica: dieci acquisti di
  fila sono un ricalcolo, non dieci. Non gira dopo le scritture delle funzioni che girano da sole
  (niente giri in tondo).
- Un'app di quaderno gira **una volta per quaderno**, ognuna coi dati di quel quaderno.
- `update` gira una volta per quaderno dopo l'aggiornamento; poi il nocciolo rimette i job
  dell'app in pari con i suoi `wants`, che la funzione ci sia o no.

### `ctx.event`: chi ha chiamato

`ctx.event` dice perché la funzione gira. Il codice lo usa per decidere: svegliare Jenny o no,
accettare un tasto solo dall'utente, non rifare due volte la stessa cosa.

| `ctx.event` | Chi |
|---|---|
| `None` | Jenny (`use_app`) |
| `{"kind": "call", "by": "screen"}` | un tasto dello schermo |
| `{"kind": "call", "by": "notebook"}` | una tappa scelta sul foglio del percorso del quaderno (solo `go_to`, [12](12-condurre-un-quaderno.md)) |
| `{"kind": "write", "by": "jenny" \| "screen" \| "undo"}` | dopo una scrittura; `by` dice di chi (in una raffica con un tasto dentro, vale `screen`) |
| `{"kind": "turn"}` | la fine di un turno dell'utente |
| `{"kind": "every"}` | l'orologio |
| `{"kind": "start"}`, `{"kind": "update"}` | la posa, l'aggiornamento |
| `{"kind": "wake", "id", "at"}` | un momento di `wants` |
| `{"kind": "arrive", "id", "place", "near", "also"}` | un arrivo (`"said": true` se l'ha detto l'utente) |

Due usi presi dal catalogo:

```python
# Viaggio: un tasto che è solo dell'utente
def confirm_days(ctx):
    if ctx.event is None:
        raise ctx.Refuse("The itinerary closes when the user presses the Confirm button on "
                         "the app's screen, not when you call this.")
    ...

# Corso di tedesco: dopo una scrittura, Jenny si sveglia solo se ha scritto lo schermo
def changed(ctx):
    out = _close(ctx)
    if (ctx.event or {}).get("by") != "screen":
        return out
    ...
```

### `ctx.events`: contare quel che succede nel quaderno

`ctx.events("turn", since)` dà i turni dell'utente nel quaderno, dal più vecchio, come
`[{"at": "2027-01-10T09:00:00+00:00"}, …]`, dopo `since` (un'ora ISO) se lo dai. Un evento porta
**solo un tipo e un'ora**: il codice di un'app non vede mai le parole dell'utente né quelle di
Jenny. Il registro tiene le ultime 500 righe. «Come sto» conta così gli scambi di una seduta
(`lib/diary.py`):

```python
n = len(ctx.events("turn", start.isoformat()))
if n >= CLOSE_AT:
    return (f"Session at {n} exchanges: close it now ...", n)
```

Per un'app generale la lista è sempre vuota.

## Lo stato (`state`)

Lo stato è l'«adesso» dell'app in pochi campi: «38 %», «4 da comprare», «lezione 3». Una funzione
lo torna in `state`, Jenny lo salva, le schedine lo mostrano.

```json
"state": {
  "key": "plant",
  "fields": {
    "plant":    { "label": "Plant", "type": "text" },
    "humidity": { "label": "Humidity", "type": "number", "unit": "%", "min": 0, "max": 100 }
  }
}
```

```python
HUB = "https://hub.example.com"


def refresh(ctx):
    plants = ctx.http.get_json(f"{HUB}/plants")
    return {"state": [{"plant": p["name"], "humidity": p["humidity"]} for p in plants]}
```

| Campo | Regola |
|---|---|
| `fields` | **esattamente** quel che `state` contiene, al massimo **8**. Ogni campo: `label`, `type`, `unit` (facoltativa), `min`/`max` (per i numeri) |
| `type` | `number`, `bool`, `text`, oppure **un solo** campo `rows` (una lista di dizionari con le sue `columns`: al massimo 4 colonne `number`/`bool`/`text` e 20 righe) |
| `key` | un campo `text` che dice di quale serie è lo stato, quando ce n'è più d'una (tre sensori): allora `state` è una **lista** di dizionari, al massimo 20 |

- Un valore mancante, del tipo sbagliato o fuori da `min`/`max` è un **errore**, mai un valore.
  `_source` (facoltativo, testo) dice da dove viene.
- Chi lo torna lo decidi tu: una funzione con `every` (un sensore), una con `"on": ["write"]` (un
  totale ricalcolato dopo ogni cambio), o quella che l'utente o Jenny hanno appena chiamato.
- Le app del catalogo **tornano lo stato da ogni funzione che cambia i dati** (un `_close(ctx)`
  comune a tutte): così le schedine sono in pari subito, senza aspettare il ricalcolo di `write`.
- Lo schermo e Jenny leggono gli stati salvati con la funzione pronta `state.query` (dal più
  vecchio: l'ultimo è adesso; i campi dello stato fanno da filtri). Una `query` fatta subito dopo
  una scrittura aspetta il ricalcolo in coda, e così il turno dopo di un quaderno.
- Gli stati stanno in `data/readings.jsonl` (per un'app di quaderno: nel quaderno). Si tengono
  **gli ultimi 48, più uno al giorno per circa 13 mesi**. Uno stato **uguale** al precedente non
  aggiunge una riga: sposta avanti l'ora di quello di prima.
- `ctx.state` è l'ultimo stato salvato, com'era scritto: dopo che rinomini un campo ha ancora il
  nome vecchio, leggilo con `.get`.
- Un'app con `state` ha bisogno dei suoi componenti (`components`): uno senza `collection` legge lo stato da solo.

## Quando una funzione che gira da sola fallisce

- Un problema di rete («non raggiungibile») non rompe niente: l'app risulta ferma finché il
  servizio torna.
- **Tre errori di codice di fila** di una funzione che gira da sola e l'app si segna rotta, finché
  non la correggi.
- L'ultimo errore sta in `data/state.json` dell'app, campo `lastError`.
- Un momento o un arrivo che fallisce si riprova; vedi
  [13](13-momenti-e-luoghi.md#quando-la-funzione-fallisce).

**Un valore che non si legge è un errore, non il valore vecchio.** Non scrivere:

```python
try:
    value = ctx.http.get_json(url)["v"]
except Exception:
    value = (ctx.state or {}).get("v")   # NO: sembra fresco ed è sbagliato
```

Nasconde il motivo (un 429, il limite di richieste) e lascia uno stato che sembra buono.

Avanti: [7. I dati](07-dati.md).
