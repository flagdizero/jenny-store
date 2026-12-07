# 3. Dati e funzioni

Tutto quello che si può fare con un'app è **una funzione**. Due tipi, la stessa porta:

- le **funzioni pronte** sui dati, generate da `data` senza scrivere codice: `items.add`,
  `items.update`, `items.delete`, `items.query`…;
- le **funzioni Python**, dichiarate in `functions` e scritte in `run.py`: `def nome(ctx, ...)`.

Le chiama Jenny (`use_app`), lo schermo (`jenny.call`), il quaderno (`go_to`), l'orologio
(`every`) e gli eventi (`on`). I parametri si controllano **prima** che giri qualunque cosa: un
parametro non dichiarato è rifiutato (`unknown params: …`), uno sbagliato pure, e niente viene
toccato.

## I dati (`data`)

I dati sono **collezioni**: una collezione è un file `data/<collezione>.jsonl`, un record JSON per
riga. Si dichiarano coi loro campi e con le funzioni pronte che vuoi su ognuna:

```json
"data": {
  "items": {
    "fields": { "what": { "type": "string", "description": "What to buy, in the user's words" },
                "qty":  { "type": "string", "description": "How much, free text (e.g. 2 kg)" },
                "done": { "type": "boolean" } },
    "required": ["what"],
    "ops": ["add", "update", "delete", "query"]
  }
}
```

| Campo | Regola |
|---|---|
| nome della collezione | come lo slug: minuscole, cifre, trattini (`items`, `care-log`). `readings` è riservato (ci sta lo stato) |
| `fields` | nome → JSON Schema, **con `type`** (`string`, `number`, `integer`, `boolean`, `array`, `object`). Mai un campo `id` o `limit` |
| `required` | i campi obbligatori di un `add` (sottoinsieme di `fields`) |
| `ops` | quali funzioni pronte generare: `add`, `set`, `update`, `delete`, `query` |

Oltre a `type` valgono `enum`, `minimum`/`maximum`, `minLength`/`maxLength`, `items`/`minItems`
e `description`, che Jenny legge.

Ogni voce di `ops` genera la funzione `<collezione>.<op>`:

| Funzione | Parametri | Risposta |
|---|---|---|
| `items.add` | i campi (`required` obbligatori) | `{"ok": true, "record": {...}}` |
| `items.set` | `id` + i campi: scrive il record intero (lo crea se non c'è) | `{"ok": true, "record": {...}}` |
| `items.update` | `id` + i campi da cambiare | `{"ok": true, "record": {...}}` |
| `items.delete` | `id` | `{"ok": true, "deleted": "<id>"}` |
| `items.query` | ogni campo come filtro di uguaglianza, `limit` (default 200) | `{"ok": true, "records": [...], "count": N}` |

- Ogni record riceve da solo `id` (12 caratteri esadecimali) e `ts` (data e ora UTC, ISO 8601, al
  secondo).
- `query` filtra per **uguaglianza** (niente «contiene», niente maggiore/minore), restituisce i
  record **dal più vecchio al più nuovo**, e `count` è il totale di quelli che passano il filtro,
  anche oltre `limit`. `limit` è una dimensione di pagina, non un filtro.
- Un `update` o un `delete` su un `id` che non c'è risponde errore (404).
- `ops` può essere un oggetto quando la descrizione generata non basta a Jenny:
  `"ops": {"add": "Log a care task done on a plant", "query": "The care log"}`. Una
  descrizione che comincia con `(screen)` dice a Jenny che quella funzione è dello schermo
  (così fanno i tre pezzi del catalogo).
- Una collezione che nessuna funzione scrive e che arriva con l'app in `data/` è un **dato di
  partenza** in sola lettura (vedi [07-dati.md](07-dati.md#dati-di-partenza)).

**Limiti.** Ogni collezione al massimo **5 MB** (oltre, le scritture falliscono con 413; non c'è
rotazione automatica). I parametri di una chiamata **dallo schermo** viaggiano nell'indirizzo: al
massimo **6000 caratteri** codificati (`use_app` di Jenny non ha questo tetto). Una riga del file
che non si legge (JSON rotto) si salta in silenzio.

## Le funzioni Python (`functions` + `run.py`)

Quando una funzione pronta non basta — una regola da controllare prima di salvare, tre collezioni
cambiate insieme, un totale da calcolare, un server da chiamare — si scrive una funzione Python.
Si dichiara in `functions`, si scrive in `run.py`. Questa è del corso di tedesco
(`catalog/jenny.corso-tedesco/payload/`), accorciata:

```json
"functions": {
  "set_goal": {
    "description": "Saves why the user wants to learn German and how many minutes a day they give it: pass what the user just said.",
    "params": { "why":     { "type": "string", "description": "Why, in the user's words" },
                "minutes": { "type": "number", "description": "Minutes a day" } },
    "writes": ["goal"]
  }
}
```

```python
def set_goal(ctx, why=None, minutes=None):
    fields = {}
    if why is not None and str(why).strip():
        fields["why"] = str(why).strip()
    if minutes is not None:
        if isinstance(minutes, bool) or not 1 <= minutes <= 600:
            raise ctx.Refuse("`minutes` is how many minutes a day: a number from 1 to 600.")
        fields["minutes"] = minutes
    if not fields:
        raise ctx.Refuse("Nothing to save: pass `why` or `minutes`, as the user just said.")
    goal = ctx.data("goal")
    goal.set("goal", {**{k: v for k, v in (goal.get("goal") or {}).items()
                         if k in ("why", "minutes")}, **fields})
    return {"saved": sorted(fields)}
```

| Campo | Regola |
|---|---|
| nome | `^[a-z][a-z0-9_]*$`; `run.py` deve definire `def <nome>(ctx, ...)` |
| `description` | obbligatoria: è quel che Jenny legge per scegliere la funzione. In inglese |
| `params`, `required` | nome → JSON Schema (con `type`); arrivano come argomenti con nome dopo `ctx`. `ctx` non è un parametro |
| `writes` | le collezioni di `data` che la funzione può cambiare (`true` = tutte). Senza, `ctx.data(...)` è in sola lettura |
| `net` | `"read"` (chiede e basta: un prezzo, il meteo) o `"send"` (può cambiare qualcosa là fuori). `true` vale `"send"`. Senza, non c'è `ctx.http` |
| `timeout` | secondi, default 20, al massimo 600 (60 per una funzione con `every`/`on`) |
| `background` | `true`: la chiamata torna subito con `{started, background}` e la funzione finisce da sola |
| `wake` | solo con `background`, mai con `net`: quando la funzione finisce Jenny riceve un turno |
| `every`, `on` | la funzione gira da sola, all'ora o a un evento: vedi [06-lettore.md](06-lettore.md) |

Un parametro sì/no dichiaralo `boolean`: il modello manda `true`/`false`, e un `string` che
riceve `true` viene rifiutato prima di arrivare alla funzione. Se sulla scheda vuoi una parola,
convertila nel codice (così fa `save` di «Come sto»: `checkin` è `boolean`, sulla scheda resta
`"yes"`/`"no"`).

### Cosa c'è in `ctx`

| Membro | Cosa |
|---|---|
| `ctx.data("items")` | una collezione: `.all()`, `.get(id)`, `.find(campo=valore)`, `len()`, e — se dichiarata in `writes` — `.add(...)`, `.set(id, ...)`, `.update(id, ...)`, `.delete(id)`, `.replace(records)` |
| `ctx.data("readings")` | lo storico dello stato salvato, in sola lettura |
| `ctx.state` | l'ultimo stato salvato (com'era scritto), o `None` |
| `ctx.http` | solo con `net`: vedi sotto |
| `ctx.now` | adesso, ISO 8601 |
| `ctx.local`, `ctx.zone`, `ctx.to_local(...)`, `ctx.place(...)` | l'orologio dell'utente e i posti: vedi [13](13-momenti-e-luoghi.md#lorologio-dellutente) |
| `ctx.notebook` | il quaderno, per un'app di quaderno (`None` per una generale) |
| `ctx.language` | la lingua dell'utente per quest'app (`"it"`, `"en"`): quella scelta per l'app nel quaderno, se no quella di Jenny. Per le frasi che l'utente legge senza passare da Jenny, come il no di `go_to` ([12](12-condurre-un-quaderno.md#cambiare-tappa-a-mano-go_to)) |
| `ctx.wanted` | i parametri delle pose sulle bacheche (quale sensore) |
| `ctx.events("turn", since)` | gli eventi del quaderno: `[{"at": iso}, …]`, dal più vecchio |
| `ctx.event` | perché la funzione gira: `None` quando la chiama Jenny; vedi [06](06-lettore.md#ctxevent-chi-ha-chiamato) |
| `ctx.Refuse` | `raise ctx.Refuse("perché")`: la funzione dice no |

**Le scritture sono di una volta sola.** Mentre la funzione gira, le sue scritture stanno in mano
a lei (e lei le rilegge: `ctx.data("items").all()` dopo un `.add` vede il record nuovo); si salvano
tutte insieme quando la funzione torna. Se solleva un'eccezione, rifiuta o va oltre il tempo, **non
si salva niente**.

**Una funzione alla volta** per app e quaderno: l'orologio, un evento, lo schermo e Jenny possono
chiamarla nello stesso momento, e ognuna aspetta che finisca quella prima.

### Cosa torna

Un dizionario JSON (al massimo 200 KB), o niente. È quel che riceve chi ha chiamato: Jenny come
`{"ok": true, "result": {...}}`, lo schermo come il dizionario stesso da `jenny.call()`. Un
rifiuto arriva come errore `Refused: <perché>` (a Jenny) o come eccezione (allo schermo).

Alcune chiavi sono **riservate** e le legge Jenny, non chi chiama:

| Chiave | Cosa | Dove |
|---|---|---|
| `state` | lo stato dell'app: si salva, le schedine lo mostrano | [6](06-lettore.md#lo-stato-state) |
| `tell` | una riga (240 caratteri) che Jenny legge a ogni turno del quaderno; solo app di quaderno senza `net` | [14](14-frasi-per-jenny.md#tell-una-riga-per-unapp-che-non-conduce) |
| `guide`, `answer`, `say` | le frasi per Jenny dell'app che conduce | [12](12-condurre-un-quaderno.md), [14](14-frasi-per-jenny.md) |
| `wants` | l'elenco intero di momenti e posti che l'app aspetta | [13](13-momenti-e-luoghi.md) |

### `lib/`, e cosa si può importare

`lib/` tiene il resto del codice: quanti moduli vuoi, importati come `from lib import x` o
`from lib.x import f` (dentro `lib`, anche `from . import y`). Al massimo 512 KB per file, e solo
file `.py`. `run.py` contiene solo le funzioni che `app.json` dichiara (e quel che ti serve per
chiamare `lib`).

Il codice gira nello stesso recinto di `python_exec` di Jenny, con il workspace **in sola
lettura**. Si importano solo questi moduli della libreria standard (più i moduli di `lib/`):

`os`, `sys`, `pathlib`, `json`, `re`, `math`, `datetime`, `collections`, `itertools`,
`functools`, `typing`, `io`, `shutil`, `glob`, `hashlib`, `base64`, `asyncio`, `csv`,
`platform`, `time`, `struct`, `textwrap`, `unicodedata`, `html`, `xml`, `dataclasses`, `enum`,
`uuid`.

Tutto il resto è rifiutato (`Module '…' is not in the allowed modules list`): **niente `copy`,
`difflib`, `random`, `statistics`, `zoneinfo`**. Anche `datetime.strptime` non va (carica un
modulo fuori lista): leggi le date con `date.fromisoformat` / `datetime.fromisoformat`, e le ore
con uno `split(":")`. I fusi orari li ha il nocciolo: usa `ctx.to_local` e `zone` nei `wants`.

**Un valore che non si legge è un errore**, non il valore vecchio: lascia salire l'eccezione (un
guasto di rete diventa «non raggiungibile»), mai `except Exception: continue`.

## Rete e chiavi (`net`, `secrets`)

```json
"net": ["api.example.com"],
"secrets": { "API_KEY": { "host": "api.example.com", "header": "Authorization",
                          "prefix": "Bearer ", "label": "API key" } },
"functions": {
  "refresh": { "description": "Read the latest value", "net": "read", "every": 30 }
}
```

`ctx.http`, in una funzione che dichiara `net`:

| Membro | Cosa |
|---|---|
| `ctx.http.get_json(url)` / `get_text(url)` | GET |
| `ctx.http.post_json(url, data)` | POST con corpo JSON |
| `ctx.http.request(method, url, params=, json=, headers=)` | un oggetto con `.status`, `.headers`, `.text`, `.json()` |

- raggiunge **solo** gli host di `net` (al massimo 4, solo il nome: mai `https://`, porta o
  percorso); 15 s per richiesta, risposta al massimo 256 KB, i redirect non si seguono;
- **8 richieste** ogni 20 s del `timeout` della funzione (con il default, 8 per chiamata);
- uno stato HTTP ≥ 400 diventa un errore con l'inizio del corpo;
- indirizzi di casa sì; loopback, link-local e `0.0.0.0/8` no; gli indirizzi privati di un
  tailnet non si raggiungono da un'app;
- è un client HTTP semplice: niente cookie, niente JavaScript.

`secrets` dice che chiave serve, per quale host di `net` e dove va (`header`, con un `prefix`
facoltativo, oppure `query`). **Il valore non lo scrivi mai**: lo scrive l'utente nelle
impostazioni dell'app (Chiavi), e Jenny lo aggiunge a ogni richiesta verso quell'host, solo in
HTTPS. Il codice non lo vede, e viene tolto da quel che torna. Una richiesta fatta senza la chiave
fallisce con `missing_secret: …`. Al massimo 4 chiavi, nomi in MAIUSCOLO.

**Mai una credenziale in `app.json`, `run.py` o `lib/`.**

Un'app con `net` non può avere `says`, `conducts` né tornare `tell`: quel che arriva dalla rete
non diventa un'istruzione per Jenny.

## Chi può chiamare cosa

| La funzione | Turno in sola lettura | Chat di un quaderno dove l'app non è posata | Un aiutante che ha letto il web |
|---|---|---|---|
| legge (`query`, Python senza `writes`/`net`) | sì | sì | sì |
| cambia i dati (`add`…, `writes`) | no | no | no |
| `net: "read"` | sì | sì | non all'avvio |
| `net: "send"` (o `net` + `writes`) | no | no | no |

Un'app di quaderno (`lives: notebook`) si usa **solo** da un quaderno dove è posata: dalla chat
personale ogni chiamata è rifiutata, anche leggere (vedi [07-dati.md](07-dati.md)). Dallo schermo
dell'app non c'è il limite della seconda colonna.

## La vista esterna

Quando il tuo server ha **già** una pagina web e vuoi solo aprirla dentro Jenny:

```json
{
  "format": 3,
  "name": "Telecomando",
  "description": "The home server's remote control",
  "icon": "ti-device-tv",
  "server": { "baseUrl": "http://192.168.1.50:8091" },
  "view": { "kind": "external" }
}
```

Niente `app/index.html`, niente funzioni. Jenny fa da tramite alla pagina del server. Regole:

- `server` esiste **solo** per questo: un'app che deve parlare con un server lo fa da una funzione
  con `net`;
- è pensata per `http://` (un `https` si incornicia da solo);
- il server dev'essere raggiungibile dal telefono quando apri l'app (LAN o Tailscale);
- **non** funziona scrivere uno schermo con `<iframe src="http://…">`: la WebView lo rifiuta in
  silenzio e vedi un riquadro bianco.

Avanti: [4. Lo schermo](04-schermo.md).
