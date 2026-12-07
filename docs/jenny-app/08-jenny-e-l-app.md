# 8. Jenny e l'app

## Come Jenny vede un'app

Nel suo prompt Jenny ha una sezione con le app che può usare in quella chat: nome, descrizione e
le funzioni come firme brevi, `items.add(what, qty?)`, `set_goal(why?, minutes?)` (obbligatori
prima, facoltativi col `?`). Le usa con **un tool solo**:

```
use_app(app="lista-spesa", fn="items.add", args={"what": "latte", "qty": "2 l"})
```

- `use_app` con solo `app` le restituisce i parametri completi di ogni funzione e cosa fa (legge,
  cambia i dati, chiede o manda al suo server, gira in background).
- Argomenti sbagliati vengono rifiutati prima che giri qualunque cosa, e il rifiuto le mostra la
  firma giusta. Un `ctx.Refuse("perché")` le arriva come `Refused: perché`: scrivilo per lei, in
  inglese, dicendo cosa fare («`look_back` must be written as YYYY-MM-DD.»).
- Quello che una funzione Python torna le arriva come `{"ok": true, "result": {...}}`.
- Un'app nuova o cambiata compare **dal turno dopo**, senza riavviare niente. Un'app rotta
  compare come rotta, con il suo errore, e senza funzioni.
- Un'app di quaderno compare solo nella chat dei quaderni dove è posata: la chat personale non la
  vede.
- Jenny usa l'app **anche quando lo schermo è chiuso**: lo schermo è solo uno dei modi di
  guardare i dati.

Per questo contano tre cose che leggi solo tu nel manifest: il **nome** della funzione (un verbo
chiaro, `set_goal`, non `f1`), la sua **`description`** e la **`description` dei parametri**.
Scrivile in inglese, per lei. Una funzione che è solo dello schermo dillo nella descrizione
(«The Confirm button of the screen: the user fixes the itinerary. Not for you to call.»), e
rifiutala nel codice quando `ctx.event` è `None` (vedi [6](06-lettore.md#ctxevent-chi-ha-chiamato)).

## `AGENT.md`

Jenny lo legge quando lavora con l'app. Dagli quello che il manifest non dice:

- **a cosa serve** e per chi;
- **le preferenze** dell'utente, le soglie («water below 20 %», «the budget is 50 € a week»);
- **le convenzioni sui dati** («`amount` is always in euros, a number»; «one record per
  expense, never merge two»);
- **i limiti** («never delete without asking»; «never compute a score yourself: the app does»);
- **cosa fa l'app da sola**, così Jenny non lo rifà («the app itself reminds the evening
  check-in: add no reminder for it»).

5–15 righe, in inglese. Non ripetere le funzioni.

## Bacheca, posa e permessi

Sulla bacheca di un quaderno l'app è **la sua icona**, con accanto le schedine dei suoi componenti:
un tocco sull'icona apre lo schermo, uno su una schedina lo apre sulla sua pagina. Ci arriva in tre modi:

- Jenny la posa (`app action=place`), anche legata con un filo a un'altra scheda (l'app
  «Portafoglio» accanto alla scheda «ETF»);
- l'utente la posa dalla bacheca, o la prende dalla bottega in un quaderno;
- un'app nata nella chat di un quaderno ci va da sola.

Un'app non va mai **dentro** il cassetto di un'altra scheda. Quando un'app è posata su un quaderno
gira la sua funzione con `"on": ["start"]`, se ce l'ha.

Permessi che ne seguono:

- dalla chat di un quaderno Jenny **cambia** i dati (o chiama una funzione `net: "send"`) solo
  delle app posate su quella bacheca; le altre le legge;
- un'app di quaderno si usa solo dove è posata (vedi [07-dati.md](07-dati.md));
- in un turno in sola lettura niente scritture e niente `net: "send"`.

La tabella intera è in [3](03-azioni.md#chi-può-chiamare-cosa).

## Dall'app a Jenny

| Strada | Chi | Cosa |
|---|---|---|
| `jenny.discuss(text)` | lo schermo, per un tocco dell'utente | lo porta in chat col testo pronto ([4](04-schermo.md)) |
| `jenny:data-changed` | — | quando i dati cambiano, lo schermo aperto lo sa e ridisegna |
| `tell` | un'app di quaderno senza `net` | una riga che Jenny legge a ogni turno del quaderno ([14](14-frasi-per-jenny.md)) |
| `guide`, `answer` | l'app che conduce il quaderno | cosa fare adesso, e subito dopo una chiamata ([12](12-condurre-un-quaderno.md)) |
| `say` | un'app di quaderno con `says` | sveglia Jenny con una frase fissa, da un evento o da un tasto ([14](14-frasi-per-jenny.md)) |
| `background` + `wake` | una funzione lunga senza `net` | quando finisce, Jenny riceve un turno nella chat da cui era partita |

Un «avvisami quando…» per un'app generale resta un promemoria di Jenny. Un'app di quaderno, invece,
può aspettare da sé momenti e luoghi (`wants`, [13](13-momenti-e-luoghi.md)): allora scrivi
nell'`AGENT.md` e nelle sue frasi che Jenny **non** deve aggiungere un promemoria per la stessa
cosa.

## Un'app che conduce il quaderno

Un quaderno può avere **un'app che lo conduce** (`"conducts": true`): un viaggio, un corso. È lei
che tiene il filo — in che tappa si è, cosa manca, quando si passa oltre — e a ogni turno dice a
Jenny cosa fare. Al posto dei «flussi» di prima: tutto è nel Python dell'app. Vedi
[12. Condurre un quaderno](12-condurre-un-quaderno.md).

## Annullare un turno

Quello che una funzione ha scritto **perché Jenny l'ha chiamata** fa parte di quel turno: se
l'utente annulla il turno, le collezioni tornano indietro record per record (un record cambiato
dopo dallo schermo resta com'è), i `wants` voce per voce, `tell` e la guida per intero. Poi il
nocciolo rimette in pari i job, e le funzioni con `"on": ["write"]` rigirano con `ctx.event["by"]
== "undo"`.

Quello che l'app fa da sola (un momento, un evento, un tasto) e una funzione `background` non si
annullano mai con un turno.

## Quando è Jenny a scrivere l'app

Se all'utente basta chiederla, Jenny la scrive con il suo tool `app` seguendo le stesse regole di
questa guida (le sue sono nella skill `app-creator`):

| Azione del tool | Cosa fa |
|---|---|
| `app action=draft slug=… files=…` | scrive una versione (`app.json`, `run.py`, `lib/…`, `AGENT.md`, `app/…`), la controlla, fa girare una volta le funzioni che girano da sole; se va, l'app è subito in linea |
| `app action=edit` | una sostituzione esatta in un file (stessi controlli, poi in linea) |
| `app action=set key=functions.refresh.every value=60` | cambia un valore di `app.json` per percorso |
| `app action=show` | manifest, stato e codice |
| `app action=run` | fa girare adesso le funzioni che aggiornano lo stato |
| `app action=place notebook=… card=…` | la posa su una bacheca |
| `app action=trash` | la toglie (nel cestino; solo dalla chat personale) |
| `app action=publish` | mette in linea una versione nuova già provata (quella preparata dall'aiutante `app-builder`) |

- Non c'è niente da approvare: un'app cambia solo quando la versione nuova funziona; se la prova
  fallisce, quella vecchia resta com'era.
- Jenny **non** può scrivere il codice di un'app (`app.json`, `run.py`, `lib/`, `app/`) con gli
  altri suoi strumenti: solo col tool `app`. I `data/` e `AGENT.md` invece sì.
- Un'app con `says` non si pubblica da una conversazione che ha sotto gli occhi contenuto preso da
  fuori (una pagina web, il ritorno di un aiutante che l'ha letta): le sue frasi diventano
  istruzioni per Jenny.
- Dove vive un'app di Jenny lo decide la chat in cui nasce: nella chat personale `general`, nella
  chat di un quaderno `notebook` (e va sulla sua bacheca).

Per prendere un'app che Jenny ha fatto e metterla nella bottega: [10-pubblicarla.md](10-pubblicarla.md).

Avanti: [9. Provarla](09-provarla.md).
