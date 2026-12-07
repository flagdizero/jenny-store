# 1. Cos'è una Jenny App

Una Jenny App è **una cartella** che Jenny installa in `apps/<slug>/` del suo workspace sul
telefono. Dentro c'è un file che la descrive (`app.json`, formato 3) e, se servono, le funzioni
Python che fanno il lavoro (`run.py` e i suoi moduli in `lib/`), uno schermo, e i dati che l'app
tiene.

Non è un'app Android: non si installa dal Play Store, non ha un APK. Vive dentro Jenny, si apre
dalla casa di Jenny, e Jenny la sa usare.

In una riga: **un'app è dati + funzioni + uno schermo**. Tutto quello che si può chiamare è una
*funzione*: quelle pronte sui dati (aggiungi, cambia, cancella, leggi), che si generano dal
manifest senza codice, e quelle Python di `run.py`. Le chiamano Jenny, lo schermo, il quaderno
sulla bacheca, l'orologio e gli eventi: la porta è la stessa per tutti.

## App, skill o quaderno pronto?

| Se ti serve… | è un… |
|---|---|
| uno **schermo** da aprire, un **valore che si aggiorna** da solo, un **posto sulla bacheca**, dei **dati** che l'utente tocca | **app** |
| un modo di fare di Jenny che vive solo in chat (un colloquio, una conversazione in lingua) | **skill** (`SKILL.md`) |
| un percorso a tappe in un quaderno (un viaggio, un corso) che il codice porta avanti, coi suoi momenti | **app che conduce il quaderno** (`"conducts": true`, vedi [12](12-condurre-un-quaderno.md)) |

Un corso vero è spesso due cose: l'app che conduce il quaderno (le lezioni, i ripassi, i
progressi) e una skill per la conversazione. Nella bottega si pubblicano insieme (vedi
[10-pubblicarla.md](10-pubblicarla.md)).

## Le parti

Tutte facoltative tranne `app.json`. Si sceglie cosa mettere da cosa deve fare l'app.

```
apps/<slug>/
├── app.json        il contratto: nome, icona, dati, funzioni, stato, componenti
├── AGENT.md        poche righe per Jenny: a cosa serve, cosa preferisce l'utente
├── run.py          le funzioni Python: def nome(ctx, ...)
├── lib/            i moduli che run.py importa (from lib import x)
├── app/
│   └── index.html  lo schermo (HTML + JS), aperto a tutto schermo
└── data/           i dati: collezioni JSONL (non si scrivono a mano)
```

| Parte | Chi la usa | Cosa fa |
|---|---|---|
| **dati** (`data` in `app.json`) | tutti, attraverso le funzioni | le collezioni, i loro campi e le funzioni pronte su ognuna (`items.add`, `items.query`…) |
| **funzioni** (`functions` + `run.py`) | Jenny, lo schermo, il quaderno, l'orologio, gli eventi | quello che le funzioni pronte non sanno fare: una regola prima di salvare, tre collezioni cambiate insieme, un conto, un server da chiamare |
| **stato** (`state`) | le schedine, lo schermo, Jenny | l'«adesso» dell'app in pochi campi («38 %», «4 da comprare»): una funzione lo torna, Jenny lo salva |
| **schermo** (`app/index.html`) | l'utente | la pagina che si apre a tutto schermo; parla col mondo **solo** attraverso le funzioni |
| **componenti** (`components`) | la bacheca di un quaderno | come l'app si mostra fuori dal suo schermo: schedine da leggere, di pochi blocchi, che la casa disegna da sé accanto all'icona |
| **AGENT.md** | Jenny | il contesto per usarla bene |

Combinazioni tipiche:

- **lista o diario** (spesa, spese di viaggio, letture): una collezione con le sue funzioni
  pronte + schermo + componenti;
- **sensore o valore dal web** (umidità, meteo, un prezzo): una funzione con `net` che gira da
  sola ogni N minuti e torna lo `state` + componenti;
- **strumento senza stato** (convertitore, calcolatrice): solo schermo, niente dati né componenti;
- **telecomando di un server di casa**: la vista esterna (`view`), o funzioni con `net`;
- **un corso, un viaggio**: un'app che vive nei quaderni e li conduce.

## Chi la tocca

1. **L'utente** la apre dalla pagina App della casa, o toccando la sua scheda sulla bacheca di
   un quaderno. Vede lo schermo.
2. **Jenny** la usa in chat con un tool solo, `use_app(app, fn, args)`, chiamando le funzioni
   dichiarate. Vede l'elenco delle funzioni nel suo prompt e legge `AGENT.md`.
3. **La bacheca** di un quaderno mostra l'icona dell'app e, accanto, le sue schedine da leggere:
   un tocco apre l'app, sulla home o sulla pagina della schedina.
4. **L'orologio e gli eventi** fanno girare da sole le funzioni che lo chiedono (`every`, `on`):
   vedi [06-lettore.md](06-lettore.md).

## Dove vive: in tutta Jenny o in un quaderno

- **`general`** (il default): uno strumento di tutta Jenny. Sta nella pagina App, ogni chat la
  può usare, i suoi dati sono uno solo.
- **`notebook`**: appartiene ai quaderni in cui è posata. Ogni quaderno ha **i suoi dati**
  (un corso seguito in due quaderni sono due corsi), la usa solo la chat di quel quaderno, non
  sta nella pagina App, e se ne va col quaderno. Il codice resta uno solo.

Si dichiara con `"lives": "notebook"` in `app.json` (vedi [07-dati.md](07-dati.md)). Solo
un'app di quaderno può condurre il quaderno, aspettare momenti e luoghi, e avere frasi per
Jenny.

## Cosa un'app non può fare

- **Scrivere a Jenny testo suo.** Lo schermo porta l'utente in chat con `jenny.discuss()`.
  Un'app di quaderno può svegliare Jenny, ma solo con frasi fisse scritte nel manifest
  (`says`, vedi [14](14-frasi-per-jenny.md)), mai con testo composto dal suo Python.
- **Uscire in rete dallo schermo.** Lo schermo raggiunge solo il gateway di Jenny: niente
  `fetch` a siti, niente immagini o script da un CDN. I dati da fuori arrivano da una funzione
  Python con `net`.
- **Vedere una credenziale.** Una chiave per un servizio si dichiara in `secrets` e la scrive
  l'utente nelle impostazioni dell'app: Jenny la aggiunge alle richieste, il codice non la vede
  mai (vedi [03-azioni.md](03-azioni.md#rete-e-chiavi-net-secrets)).
- **Scrivere file.** Il Python dell'app gira con il workspace in sola lettura: quello che tiene
  passa da `ctx.data`, e si salva solo quando la funzione finisce bene.
- **Portare file grossi in una chiamata dallo schermo.** I parametri viaggiano nell'indirizzo:
  al massimo 6000 caratteri.

## Come nasce un'app

Due strade, stesso risultato:

1. **La chiedi a Jenny** in chat («fammi un'app per…»): la scrive lei col suo tool `app`, la
   prova, e la mette in linea. È la strada normale per l'utente. Vedi
   [08-jenny-e-l-app.md](08-jenny-e-l-app.md).
2. **La scrivi tu** seguendo questa guida, la controlli con `bottega check`, la provi nel
   nocciolo ([15](15-provarla-nel-nocciolo.md)) e sull'emulatore ([9](09-provarla.md)) e la
   pubblichi nella bottega. È la strada per i pezzi della bottega.

Un'app scritta prima del formato 3 (con `actions` o `reader`) si carica **rotta** con
`old format`: si riscrivono `app.json` e `run.py`, i file in `data/` restano quelli.

Avanti: [2. La cartella e il manifest](02-cartella-e-manifest.md).
