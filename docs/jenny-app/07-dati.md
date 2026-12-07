# 7. I dati

## Collezioni

I dati di un'app sono **collezioni**: ognuna è un file `data/<collezione>.jsonl`, un record JSON
per riga. Una collezione nasce alla prima scrittura; non si crea a mano.

```
{"id": "a1b2c3d4e5f6", "ts": "2026-12-01T10:15:00+00:00", "what": "latte", "done": false}
{"id": "0f1e2d3c4b5a", "ts": "2026-12-01T10:16:12+00:00", "what": "pane", "done": true}
```

- `id` e `ts` li mette Jenny a ogni record nuovo (`add`, `.add()` da Python). `ts` è l'ora vera
  in UTC, al secondo.
- I dati si toccano **solo** con le funzioni dell'app: le pronte, o quelle Python con `writes`.
  Nessuno li serve per indirizzo e lo schermo non li legge direttamente.
- 5 MB al massimo per collezione.
- Le collezioni si dichiarano in `data` (vedi [3](03-azioni.md#i-dati-data)).

File che scrive Jenny, accanto alle collezioni (per un'app di quaderno: nella cartella dei dati
del quaderno):

| File | Cosa |
|---|---|
| `data/readings.jsonl` | gli stati salvati (si leggono con `state.query`, o `ctx.data("readings")`) |
| `data/latest.json` | le righe intere dell'ultimo stato, quando ha un campo `rows` |
| `data/state.json` | com'è andato l'ultimo giro delle funzioni che girano da sole (`lastError`, rotta…) |
| `data/tell.json`, `data/guide.json` | la riga di `tell` e la guida già resa ([14](14-frasi-per-jenny.md)) |
| `data/wants.json`, `data/places.json` | i momenti e i posti che l'app aspetta, e cosa la mappa sa dei posti ([13](13-momenti-e-luoghi.md)) |
| `data/voice.json` | quanti turni l'app ha aperto oggi ([13](13-momenti-e-luoghi.md#notte-tetto-guasti)) |

`readings` non si può usare come nome di una collezione tua (è riservato), e non chiamare una tua
collezione `latest` o `state`.

**Il campo `notebook`.** In un'app di quaderno, ogni record letto da una collezione del quaderno
arriva con un campo in più, `notebook`, col nome **di adesso** del quaderno (così un filtro
`{"notebook": "$notebook"}` lo ritrova dopo una rinomina). Non è nel file, ma se rileggi un record
e lo riscrivi intero (`set`) ce lo porti: toglilo prima, come fanno i pezzi del catalogo:

```python
def _rows(ctx, name):
    # Il nocciolo aggiunge ``notebook`` a ogni riga: non è un dato del corso.
    return [{k: v for k, v in r.items() if k != "notebook"} for r in ctx.data(name).all()]
```

Un record appena aggiunto nella stessa chiamata non ce l'ha (non è stato riletto). Le collezioni
condivise (sotto) non lo hanno mai.

Altre cartelle:

| Cartella | Cosa |
|---|---|
| `data/media/` | le foto dell'app (vedi [04-schermo.md](04-schermo.md#foto) e il blocco `photos`) |
| `data/lang/<codice>/` | i set per lingua (sotto) |

## App di tutta Jenny e app di quaderno

| | `"lives": "general"` (default) | `"lives": "notebook"` |
|---|---|---|
| dove sta il codice | `apps/<slug>/` | `apps/<slug>/` (uno solo) |
| dove stanno i dati | `apps/<slug>/data/` | `wikis/<quaderno>/apps/<slug>/data/`, **uno per quaderno** |
| chi la usa | tutte le chat, la pagina App, ogni bacheca dove è posata | solo i quaderni dove è posata: la loro chat, la loro bacheca, lo schermo aperto da lì |
| nella pagina App | sì | no |
| se si cancella un quaderno | resta | i dati di quel quaderno se ne vanno con lui |
| se si rinomina un quaderno | — | i dati restano al quaderno |

Per un'app di quaderno:

- **il quaderno lo decide il contesto**, mai chi chiama: la chat del quaderno, la sua bacheca, o
  lo schermo aperto da quella bacheca (l'SDK manda il quaderno da sé). Da fuori (chat personale,
  altro quaderno) ogni chiamata è rifiutata, anche leggere: `The app '<slug>' lives in a notebook:
  use it from the chat or the board of a notebook where it is placed`;
- **una funzione che gira da sola gira una volta per quaderno**, ognuna coi suoi dati, e il suo
  stato va in quel quaderno. Per uno stato con una serie per quaderno: `"key": "notebook"`, e
  `ctx.wanted` contiene il quaderno di ogni posa;
- `ctx.notebook` è il nome del quaderno del giro;
- in un componente, `"where": {"notebook": "$notebook"}` filtra per il quaderno della bacheca;
- le foto scaricate vanno nel quaderno.

Quando sceglierla: un corso (due quaderni, due corsi), un diario di un progetto, le spese di
*quel* viaggio. Uno strumento che serve ovunque (la lista della spesa di casa) è `general`.

## Dati di partenza

Un'app pubblicata nella bottega può portare dei dati già pronti: un file
`data/<collezione>.jsonl` nel pacchetto (mai `readings`, `latest` o `state`).

- **App `general`**: si copiano alla prima installazione, e da lì sono **dell'utente** (le può
  cambiare). Un aggiornamento non li tocca; aggiunge solo una collezione che l'utente non ha.
- **App `notebook`**: una collezione che arriva con l'app **e che nessuna funzione scrive** (né
  una pronta di scrittura, né una Python con `writes`) è
  **condivisa e di sola lettura**: resta in `apps/<slug>/data/` e la leggono tutti i quaderni (le
  unità e le parole di un corso). Tutte le altre collezioni sono del quaderno, e partono vuote.

**Regola pratica per un'app di quaderno:** spedisci solo materiale da leggere (contenuti, esercizi)
in collezioni che nessuna funzione scrive; quello che l'utente fa (progressi, risposte, note) va in
collezioni diverse, che non spedisci.

## Set per lingua

Per un'app che insegna o spiega (un corso), il materiale si scrive **una volta**, senza la lingua di
chi la usa, e ogni lingua è un set accanto:

```
data/units.jsonl                {"id": "u1", "de": "Hallo!", "hint": "greeting"}
data/lang/it/units.jsonl        {"id": "u1", "hint": "saluto"}
data/lang/en/units.jsonl        {"id": "u1", "hint": "greeting"}
```

- Le righe del set si uniscono a quelle dei dati **per `id`**, **solo quando si legge**: una
  `query`, `ctx.data`, i componenti. Una scrittura non le vede, e non finiscono mai nel file dei dati.
- L'unione: un dizionario campo per campo, una lista posizione per posizione, il resto lo sostituisce
  il set.
- **Quale lingua**: per un'app di quaderno, quella scritta nella collezione `language` del quaderno,
  una riga `{"id": "language", "code": "en"}`. La scrive la bottega quando l'utente prende il corso
  e sceglie la lingua (il pacchetto elenca le lingue in `languages`, vedi
  [10-pubblicarla.md](10-pubblicarla.md)). Senza scelta: `it` se c'è, se no il primo set.
- Se lo schermo ha testi suoi, dai a `language` la funzione `query` (`"ops": ["query"]`) per sapere
  quale usare, e tieni i testi in una tabella per lingua accanto allo schermo (`app/strings.js`).
  Il corso di tedesco fa così, e il suo Python legge la stessa riga per scegliere la lingua delle
  frasi per Jenny.
- I set sono **dell'app**: un aggiornamento li sostituisce sempre.

## Cosa resta e cosa no

| Evento | Codice | Dati dell'utente | Dati di partenza | Set per lingua |
|---|---|---|---|---|
| aggiornamento dalla bottega | sostituito (la versione di prima nel cestino) | restano | restano; arriva solo una collezione nuova | sostituiti |
| togliere l'app | nel cestino, coi dati | nel cestino | nel cestino | nel cestino |
| backup e ripristino | sì | sì | sì | sì |

Dopo un aggiornamento gira una volta (per un'app di quaderno, una volta per quaderno) la funzione con `"on": ["update"]`: è lì
che porti i dati vecchi alla forma nuova (vedi [6](06-lettore.md)).

Avanti: [8. Jenny e l'app](08-jenny-e-l-app.md).
