# 2. La cartella e il manifest

## La cartella e lo slug

Sul telefono l'app sta in `files/workspace/apps/<slug>/`. Lo **slug** è il nome della cartella:

- minuscole, cifre e trattini singoli: `^[a-z0-9]+(-[a-z0-9]+)*$`;
- al massimo **32 caratteri**;
- `lista-spesa` sì, `Lista_Spesa` no, `lista--spesa` no.

Una cartella con un nome sbagliato si carica come **rotta**: `folder name '<slug>' is not a
valid slug`.

Nella bottega il pezzo si chiama `autore.nome` (es. `jenny.lista-spesa`) e sul telefono la
cartella prende la parte dopo il punto (`lista-spesa`). Se c'è già una cartella con quel nome,
la bottega usa `lista-spesa-2`: **non dare mai per scontato lo slug dentro il codice dell'app**
(lo schermo lo trova da sé, vedi `jenny.slug`).

```
apps/lista-spesa/
├── app.json
├── AGENT.md
├── run.py          se ci sono funzioni Python
├── lib/            se run.py importa moduli suoi
├── app/index.html
└── data/           creata alla prima scrittura
```

Solo la cartella `app/` è servita al browser: `app.json`, `AGENT.md`, `run.py`, `lib/` e `data/`
non si raggiungono mai per indirizzo. Tutto quello che lo schermo carica sta in `app/` o fra le
risorse comuni del gateway (`/html-mobile/assets/...`).

## `app.json`, campo per campo

```json
{
  "format": 3,
  "name": "Lista della spesa",
  "description": "What to buy, ticked off as you shop",
  "icon": "ti-shopping-cart",
  "lives": "general",
  "data": { ... },
  "functions": { ... },
  "state": { ... },
  "net": [ ... ],
  "secrets": { ... },
  "components": [ ... ]
}
```

| Campo | Obbligatorio | Cosa vuol dire |
|---|---|---|
| `format` | sì | Sempre `3`. Senza, l'app è del formato di prima e si carica rotta (`old format`). |
| `name` | sì | Il nome mostrato nella casa (griglia, barra dello schermo, scheda). Una scritta nella lingua dell'utente, o una per lingua (`{"it": "Viaggio", "en": "Trip"}`): la casa sceglie la sua, Jenny legge quella `en`. |
| `description` | sì | Una riga: cosa fa. La legge anche Jenny: scrivila chiara, in inglese. |
| `icon` | no | Un'icona Tabler (`ti-plant`, `ti-wallet`, `ti-cloud`…). Default `ti-apps`. Elenco: <https://tabler.io/icons> (versione 3). |
| `lives` | no | `"general"` (default) o `"notebook"`. Vedi [07-dati.md](07-dati.md). |
| `data` | no | Le collezioni, i loro campi e le funzioni pronte di ognuna. Vedi [3](03-azioni.md#i-dati-data). |
| `functions` | no | Le funzioni Python di `run.py`. Vedi [3](03-azioni.md#le-funzioni-python-functions--runpy) e [6](06-lettore.md). |
| `state` | no | I campi che una funzione torna in `state`: quel che le schedine e lo schermo leggono. Vedi [6](06-lettore.md#lo-stato-state). |
| `net` | no | Gli host che le funzioni Python possono chiamare (al massimo 4), solo il nome: `api.example.com`. |
| `secrets` | no | Le chiavi che servono per quegli host: le scrive l'utente, il codice non le vede. |
| `components` | **sì, se l'app tiene stato** | Le schedine da leggere accanto all'icona dell'app sulla bacheca. Vedi [5](05-componenti.md). |
| `conducts` | no | `true`: l'app conduce il quaderno dove è posata. Vedi [12](12-condurre-un-quaderno.md). |
| `says` | no | Le frasi fisse che l'app può dire a Jenny. Vedi [14](14-frasi-per-jenny.md). |
| `view`, `server` | no | Solo insieme: `{"kind": "external"}` + `{"baseUrl": "http://…"}`, lo schermo è la pagina web di quel server. Vedi [3](03-azioni.md#la-vista-esterna). |

**Tiene stato** un'app che dichiara `state`, o che ha almeno una funzione che scrive (una
funzione pronta `add`, `set`, `update`, `delete`, o una funzione Python con `writes`). Un'app
così senza `components` viene rifiutata da Jenny quando la scrive lei, e da `bottega check`.

`conducts` e `says` vogliono `"lives": "notebook"` e niente `net`.

Campi del formato di prima che rendono l'app rotta: `actions`, `reader`, `section`
(`'actions' is from the old format — in format 3 use 'data', 'functions' and 'state'`). Campi
che non esistono e che non vanno inventati: `version` (sta nel `package.json` della bottega),
`permissions`, `auth`, `python`, `language`. Un campo sconosciuto in alto viene ignorato.

## Regole che rendono un'app rotta

Un'app con un errore nel manifest non fa crollare niente: si carica **rotta**, compare nella
pagina App con l'errore leggibile, e Jenny non vede le sue funzioni. Gli errori più comuni:

| Messaggio | Causa |
|---|---|
| `app.json: old format — rewrite it with the app tool as "format": 3 …` | manca `"format": 3` |
| `app.json: 'name' is required…` / `'description' is required` | manca `name` (una scritta, o una per codice di lingua) o `description` |
| `data.<c>: 'ops' must list some of ['add', 'set', 'update', 'delete', 'query']` | un'operazione che non c'è |
| `functions.<f>: a function name is snake_case` | nome di funzione con maiuscole o trattini |
| `app.json: functions are declared but run.py is missing` | funzioni Python senza `run.py` |
| `app.json: 'server' is only for view.kind 'external' …` | `server` usato per altro: un server si raggiunge da una funzione con `net` |
| `'lives' must be one of ['general', 'notebook']` | valore sbagliato |
| `app.json: an app that goes on the network ('net') cannot have 'says' or 'conducts'` | `net` insieme a `says`/`conducts` |
| `components.<id>.blocks take N rows: a strip holds at most 9 (XL)` | schedina troppo grande |

L'elenco completo, con i rimedi, è in [11-errori.md](11-errori.md).

## Esempio minimo: un'app che mostra e basta

```json
{
  "format": 3,
  "name": "Convertitore",
  "description": "Converts units: cups to grams, Fahrenheit to Celsius",
  "icon": "ti-arrows-exchange"
}
```

Più `app/index.html`. Niente dati, niente funzioni, niente schedine: sulla bacheca è la sua
icona, e un tocco apre lo schermo. Non inventare una funzione di riempitivo
per averne una.

## Esempio con i dati

```json
{
  "format": 3,
  "name": "Lista della spesa",
  "description": "What to buy, ticked off as you shop",
  "icon": "ti-shopping-cart",
  "data": {
    "items": {
      "fields": { "what": { "type": "string", "description": "What to buy, in the user's words" },
                  "qty":  { "type": "string", "description": "How much, free text (e.g. 2 kg)" },
                  "done": { "type": "boolean" } },
      "required": ["what"],
      "ops": ["add", "update", "delete", "query"]
    }
  },
  "components": [
    { "id": "lista", "name": "Da comprare", "collection": "items", "where": { "done": false },
      "meta": { "count": true, "where": { "done": false }, "label": "da comprare" },
      "blocks": [ { "kind": "table", "columns": { "what": { "label": "" } }, "max": 4 } ] }
  ]
}
```

Quattro funzioni pronte (`items.add`, `items.update`, `items.delete`, `items.query`), una schedina
con quel che manca (si spunta nello schermo), e nessuna riga di Python.

Esempi interi, del formato 3, in [esempi/](esempi/); per le app che conducono un quaderno guarda
i tre pezzi del catalogo citati nei capitoli [12](12-condurre-un-quaderno.md)–[15](15-provarla-nel-nocciolo.md).

## `AGENT.md`

Da 5 a 15 righe, **in inglese** (Jenny imita la lingua di quel che legge). Cosa scriverci:

- a cosa serve l'app, in una frase;
- le preferenze dell'utente e le soglie («the basil wants water below 20 %»);
- le convenzioni sui dati («one record per item; `qty` is free text like "2 kg"»);
- cosa **non** fare («never delete an item the user has not ticked»);
- cosa fa l'app da sola, così Jenny non lo rifà («the app itself reminds the evening
  check-in: add no reminder for it»).

Non ripetere le funzioni: Jenny le vede già, con i loro parametri.

```markdown
# Shopping list

The household shopping list. One record per thing to buy; `done` is true once bought.
Add items in the user's words, without merging them ("milk" and "oat milk" are two items).
When the user says they are at the shop, list what is not done yet.
Never clear the bought items unless the user asks.
```

Avanti: [3. Dati e funzioni](03-azioni.md).
