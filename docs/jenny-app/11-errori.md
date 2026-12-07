# 11. Errori: cosa vogliono dire

I messaggi sono quelli veri di Jenny (in inglese). Si leggono nella pagina App (app rotta), nella
risposta di `use_app` a Jenny, nell'errore di `jenny.call()` nello schermo, in `data/state.json`
dell'app (`lastError`, per le funzioni che girano da sole) e in `bottega check`.

## Il manifest (l'app si carica rotta)

| Messaggio | Causa | Rimedio |
|---|---|---|
| `app.json: old format — rewrite it with the app tool as "format": 3 …` | manca `"format": 3` | riscrivila nel formato 3 ([2](02-cartella-e-manifest.md)) |
| `app.json: 'actions' is from the old format — in format 3 use 'data', 'functions' and 'state'` | `actions`, `reader` o `section` | `data` per le collezioni, `functions` per il codice, `state` + `components` per la bacheca |
| `folder name '<x>' is not a valid slug` | cartella con maiuscole, `_`, `--` o oltre 32 caratteri | rinomina la cartella |
| `app.json: invalid JSON (…)` / `top level must be an object` | JSON rotto | controlla virgole e parentesi |
| `app.json: 'name' is required` / `'description' is required` | campo mancante o vuoto | aggiungilo |
| `app.json: 'lives' must be one of ['general', 'notebook']` | valore sbagliato | uno dei due |
| `app.json: functions are declared but run.py is missing` | funzioni Python senza `run.py` | aggiungi `run.py` |
| `app.json: 'server' is only for view.kind 'external' …` | `server` usato per chiamare un servizio | `net` + `ctx.http` ([3](03-azioni.md#rete-e-chiavi-net-secrets)) |
| `view.kind 'external' requires a 'server.baseUrl'` | vista esterna senza server | `{"kind": "external"}` più `server.baseUrl` |

## I dati

| Messaggio | Causa | Rimedio |
|---|---|---|
| `data.x: a collection name is lowercase alphanumeric/hyphens` | `_` o maiuscole | `care-log` |
| `` data.readings: `readings` is where the state is kept; pick another name `` | nome riservato | un altro nome |
| `data.x: field name 'id' is not usable` | un campo `id` o `limit` | rinominalo: `id` lo dà Jenny |
| `data.x: field 'y' must be a JSON Schema object with 'type'` | manca `type` | aggiungilo |
| `data.x: 'required' must list a subset of fields […]` | un nome in `required` che non è in `fields` | allinea |
| `data.x: 'ops' must list some of ['add', 'set', 'update', 'delete', 'query']` | operazione inventata (`append`…) | una di quelle |

## Le funzioni

| Messaggio | Causa | Rimedio |
|---|---|---|
| `functions.x: a function name is snake_case` | maiuscole, trattini, cifra in testa | `add_item` |
| `functions.x: 'description' is required` | manca la descrizione | scrivila (per Jenny, in inglese) |
| `` functions.x: `ctx` is what the function receives, not a param `` | `ctx` fra i `params` | toglilo |
| `'params' must be an object mapping name -> JSON Schema` | `params` è una lista | `{"nome": {"type": "string"}}` |
| `functions.x: writes 'z', which is not a collection in data (…)` | `writes` nomina una collezione che non c'è | dichiarala in `data` |
| `functions.x: net is true but the app declares no hosts in 'net'` | `net` sulla funzione e non in cima | gli host in `"net": [...]` |
| `net takes host names only: 'https://…' is not one` / `at most 4 hosts in net` | indirizzi interi, troppi host | `api.example.com`, al più 4 |
| `functions.x: every is in minutes, from 15 to 1440 (once a day): … is out of range` | `every` fuori limite | dentro quei limiti |
| `functions.x: unknown event 'y'; known: […]` | un evento inventato in `on` | uno di quelli di [6](06-lettore.md) |
| `functions.x: a function that runs by itself (every/on) cannot require params (a)` | parametri obbligatori su una funzione che gira da sola | rendili facoltativi |
| `functions.x: timeout 90 s is over the limit of 60 s for a function that runs by itself` | `timeout` troppo alto | ≤ 60 s (≤ 600 s per una chiamata) |
| `functions.x: 'wake' is for a background function (…)` | `wake` senza `background` | aggiungi `"background": true` |
| `functions.x: a function that goes on the network cannot wake Jenny by itself` | `wake` con `net` | togli uno dei due |
| `functions.x: 'wake' is for an app that lives in a notebook` | `on: wake`/`arrive`/`start` in un'app generale | `"lives": "notebook"` |
| `app.json: only one function can listen to 'wake'` | due funzioni sullo stesso `wake`/`arrive`/`start`/`update` | una sola |
| `app.json: 'says' and 'conducts' are for an app that lives in a notebook` | `says`/`conducts` in un'app generale | `"lives": "notebook"` |
| `app.json: an app that goes on the network ('net') cannot have 'says' or 'conducts'` | frasi o conduzione con la rete | togli `net`, o le frasi |
| `says.x: an id is snake_case, at most 48 characters` / `over 3000 characters` | id o testo di `says` fuori regola | [14](14-frasi-per-jenny.md) |
| `secrets.X: the name must be UPPER_CASE` / `'host' must be one of the hosts in net` / `give exactly one of 'header' or 'query'` | una chiave scritta male | [3](03-azioni.md#rete-e-chiavi-net-secrets) |

## Lo stato e i componenti

| Messaggio | Causa | Rimedio |
|---|---|---|
| `app.json: state: declare the fields run() returns: …` | `state` senza `fields` | aggiungi `fields` |
| `app.json: state: at most 8 fields` | troppi campi | meno campi |
| `field name 'X': lowercase letters, digits and _` | nome di campo con maiuscole | `temp_max` |
| `at most one rows field (a list or a table) per reader` | due campi `rows` | uno solo |
| `` `x` is rows: declare its columns, … `` | `rows` senza `columns` | aggiungile |
| `app.json: state.key must name a text field: the series it holds` | `key` su un campo che non è `text` | un campo `text` |
| `app.json: 'summary' is from before components …` | un `summary` in cima al manifest | rifallo come primo componente ([5](05-componenti.md#le-forme-di-prima)) |
| `components.<id>.collection must be a collection name (or declare a state)` | componente senza collezione e senza stato | aggiungi `collection` o `state` |
| `components.<id>.blocks[i] (…): 'checklist' is a control, and the board only reads …` | un blocco coi tasti | mettilo nello schermo; sulla bacheca la sua versione da leggere |
| `components.<id>.blocks must list 1 to 4 blocks` | zero o più di 4 blocchi | da 1 a 4 |
| `components.<id>.blocks[i].kind must be one of [...]` | blocco inesistente | uno di quelli di [5](05-componenti.md) |
| `components.<id>.blocks take N rows: a strip holds at most …` | troppe righe | meno blocchi o `max` più basso |
| ``.field: 'x' is not a field of the app's `state` (…)`` | con uno `state`, un campo che lo stato non ha | usa un campo dello stato, o nomina una `collection` |
| `.field: 'x' is a text field, needs number` | tipo sbagliato per il blocco | un campo `number` |
| `.toggle: 'x' must be the 'update' function of a collection` | la spunta chiama una funzione che non è un `update` | `<collezione>.update` |
| `.toggle: 'x' writes 'a', not 'b'` | l'`update` è di un'altra collezione | stessa collezione della lista |
| `.toggle: 'x' must declare the param 'done'` | l'`update` non ha il campo spunta | aggiungilo ai `fields` |
| `.x: 'f' requires a, b, which a tap cannot fill — …` | un tasto su una funzione con parametri obbligatori | rendili facoltativi, o lascia il gesto allo schermo |
| `.x: 'f' is not a function of this app` | un tasto che nomina una funzione che non c'è | dichiarala |
| `.where.k: $p is not a declared param` | `$p` nel filtro senza `params` | dichiara `params.p` (`$notebook` non va dichiarato) |
| `components.<id>.alarm must be {field, op, value} with op in […]` | allarme scritto male | `op` fra `<` `<=` `>` `>=` `==` `!=` |
| `this app keeps state …, so it must declare components` (check e tool di Jenny) | ha `state` o una funzione che scrive, e niente componenti | aggiungi `components` |
| `app.json: an app that conducts declares 'go_to' …` | `conducts` senza la funzione `go_to` | dichiarala ([12](12-condurre-un-quaderno.md#cambiare-tappa-a-mano-go_to)) |
| `show: 'x' is not a component of this app (…)` | `show` nomina un id che non c'è | solo id di `components` |

## Quando una funzione gira

Tornano a Jenny come risposta di `use_app`, allo schermo come errore di `jenny.call`, e per le
funzioni che girano da sole in `lastError`. **Niente viene salvato** quando la funzione fallisce o
rifiuta.

| Messaggio | Causa |
|---|---|
| `Refused: …` | la funzione ha alzato `ctx.Refuse("…")`: il testo è il tuo |
| `invalid params: unknown params: x` | parametro non dichiarato |
| `invalid params: missing required a` / `a should be string` / `n must be >= 1` | parametro mancante, di tipo sbagliato o fuori limite |
| `app '<slug>' has no function 'x'` (404) | nome sbagliato (anche dallo schermo: il check non lo vede) |
| `app '<slug>' is broken: …` (409) | il manifest ha un errore |
| `` run.py does not define `x(ctx, ...)` `` | la funzione è nel manifest e non in `run.py` |
| `` x does not declare `y` in its writes `` | la funzione scrive una collezione che non ha in `writes` |
| `` `y` is not a collection in this app's data `` | `ctx.data("y")` con un nome sbagliato |
| `no record 'abc' in items` | `update` su un `id` che non c'è |
| `this function does not declare net: …` | `ctx.http` in una funzione senza `net` |
| `host 'x' is not in this app's net list` | un host non dichiarato in `net` |
| `at most N requests per run` | troppe richieste: accorpa |
| `HTTP 429 from …: …` | il sito rifiuta (troppe richieste, o un client che non vuole) |
| `response over 256 KB` | risposta troppo grande: chiedi meno |
| `blocked address: …` | loopback, link-local o `0.0.0.0/8` |
| `missing_secret: the key X for host is not set — …` | l'utente non ha ancora messo la chiave (non rompe l'app) |
| `the key X travels over https only` | un indirizzo `http://` per un host con una chiave |
| `Module 'random' is not in the allowed modules list` | un modulo fuori dalla lista ([3](03-azioni.md)) |
| `x() must return a dict (or nothing), got list` | ritorno sbagliato |
| `x() returned over 200 KB: return less, keep the rest in data` | ritorno troppo grande |
| ``x() returned `state`, but app.json declares no `state` block (its fields)`` | `state` senza il blocco in `app.json` |
| `` `state` did not return `x` `` / ``` `x` must be a number, got … ``` / `` `x` = 120 is outside its range `` | lo stato non rispetta i suoi `fields` |
| `` `state` must be one object: this app's state has no `key` for series `` | una lista senza `key` |
| ``` `tell` is not for an app that goes on the network: … ``` | `tell` con `net` |
| `` `wants` is for an app that lives in a notebook `` | `wants` da un'app generale |
| `wants.<id> needs a function with "on": ["wake"]: …` | un momento (o un luogo: `arrive`) che nessuna funzione ascolta |
| ``wants.<id>: `at` must be YYYY-MM-DDTHH:MM`` / `unknown time zone '…'` / ``give either `at` (a moment) or `place` `` | una voce di `wants` scritta male ([13](13-momenti-e-luoghi.md)) |
| `` `guide` is for the app that runs the notebook ("conducts": true in app.json) `` | `guide` senza `conducts` |
| ``` `guide` has more than 24 sentences ``` / `is over 24000 characters in all` | guida troppo lunga |
| ``` `x` is not in the app's `says` (…) ``` / `` `x` needs a value for: slot `` | una frase che non c'è, o uno spazio vuoto ([14](14-frasi-per-jenny.md)) |
| `` `items` is kept per notebook: x() can write it only from a notebook `` | una collezione di quaderno scritta da fuori |
| `x() took longer than 20 s` | oltre il suo `timeout` |
| `Not from here: the app '<slug>' is not on this notebook's board. …` | Jenny scrive da un quaderno dove l'app non è posata |
| `The app '<slug>' lives in a notebook: use it from the chat or the board of a notebook where it is placed …` | app di quaderno usata da fuori |
| `collection 'x' exceeds the 5000000 byte limit` (413) | collezione piena |
| `params exceed 6000 chars` (413) | parametri troppo lunghi dallo schermo |
| status `unreachable` | rete o host giù: non rompe l'app |
| tre errori di codice di fila (da sola) | l'app si segna rotta finché non la correggi |

## Lo schermo (silenziosi: nessun errore, non succede niente)

| Sintomo | Causa |
|---|---|
| il tasto «Salva» non fa niente | è in un `<form>` |
| la conferma non compare | `confirm()`/`alert()`/`prompt()` |
| i dati non arrivano / 401 | `fetch('/api/apps/…')` invece di `jenny.call()` |
| `items.forEach is not a function` | trattato il risultato di `items.query` come una lista: è `{records, count}` |
| Indietro chiude l'app invece di tornare su | manca `jenny.navigate()` per quel livello |
| un'immagine o un font non si carica | host esterno: bloccato dalla CSP |
| riquadro bianco con `<iframe src="http://…">` | serve `view: external` |
| colori uguali in tutti i temi | colori scritti a mano invece delle variabili del Kit |
| il check boccia un file senza `<form>` | la parola `<form>` c'è in un commento: riformulalo |

## Bottega

Gli errori di `check`, `sign` e `publish` sono in [../caricare-un-pezzo.md](../caricare-un-pezzo.md).

Avanti: [12. Condurre un quaderno](12-condurre-un-quaderno.md).
