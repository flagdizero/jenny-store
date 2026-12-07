# Jenny App: la guida

Tutto quello che serve per fare una Jenny App, provarla e metterla nella bottega, **senza aprire il
codice di Jenny**. Ogni regola qui è quella vera, presa dal codice del ramo `flows` (formato 3,
dicembre 2026); gli esempi vengono dalle tre app del catalogo (`jenny.come-sto`,
`jenny.corso-tedesco`, `jenny.viaggio`), ridotti.

## In una pagina

```
              ┌────────────────────── app.json ("format": 3) ──────────────────────┐
              │ name · description · icon · lives · conducts                       │
              │ data ──┐   functions ──┐   state ──┐  components  says  net/secrets│
              └────────┼───────────────┼───────────┼────────────────────────────────┘
                       │               │           │
 schermo (app/) ───────┤   run.py + lib/            │
   jenny.call(...)     │   chiamate, every, on ─────┤──► guide · answer · say · wants
 Jenny: use_app(...) ──┤               │            │
 quaderno: go_to ──────┘               ▼            ▼
                       data/<collezione>.jsonl   data/readings.jsonl (lo stato)
                       (app di quaderno: wikis/<quaderno>/apps/<slug>/data/)
```

- **I dati** (`data`) sono collezioni dichiarate: le funzioni pronte (`items.add`, `items.query`…)
  nascono da sole.
- **Le funzioni** (`functions` + `run.py`) sono il codice dell'app. Le chiamano Jenny, lo schermo
  e il quaderno; con `every` e `on` girano da sole, senza modello.
- **Lo stato** (`state`) è l'«adesso» dell'app: lo torna una funzione, lo mostrano le schedine.
- **I componenti** (`components`) sono le schedine da leggere accanto all'icona dell'app sulla
  bacheca: le disegna la casa dal manifest, e un tocco apre l'app sulla loro pagina.
- **Lo schermo** è una pagina in una sandbox: parla solo con le funzioni.
- **Un'app di quaderno** può condurlo (`conducts`), aspettare momenti e luoghi (`wants`) e dire a
  Jenny frasi fisse (`says`).

## La ricetta

1. **Decidi cosa fa** e se è davvero un'app ([1](01-cos-e.md)): dati? schermo? stato? un quaderno
   da condurre? Altrimenti è una skill.
2. **Lo scheletro**: `python -m tools.bottega new jenny.<nome> --kind app` (con `--notebook` se
   vive nei quaderni; `--from <cartella>` per un'app che esiste).
3. **I dati e le funzioni** in `app.json` e `run.py` ([3](03-azioni.md)): una collezione per ogni
   cosa da tenere, una funzione per ogni cosa da fare.
4. **Le funzioni che girano da sole** e **lo stato**, se l'app deve aggiornarsi da sé
   ([6](06-lettore.md)).
5. **I componenti**, obbligatori se l'app tiene stato ([5](05-componenti.md)): 1–8 schedine da
   leggere, ognuna con la sua pagina (`opens`).
6. **Lo schermo**, se serve ([4](04-schermo.md)): parti dallo scheletro, Kit e SDK; niente `<form>`.
7. **Se conduce un quaderno**: `conducts`, `start`, la guida ([12](12-condurre-un-quaderno.md)),
   i momenti e i luoghi ([13](13-momenti-e-luoghi.md)), le frasi ([14](14-frasi-per-jenny.md)).
8. **`AGENT.md`**, 5–15 righe in inglese ([8](08-jenny-e-l-app.md)).
9. **`bottega check`** finché è verde ([9](09-provarla.md), [11](11-errori.md)).
10. **I test nel nocciolo** ([15](15-provarla-nel-nocciolo.md)), poi **jenny_s22**: copia, schermo,
    bacheca, Jenny ([9](09-provarla.md)).
11. **Pubblica**: `package.json`, copertina, `sign`, `publish` ([10](10-pubblicarla.md)).

## Le pagine

| | |
|---|---|
| [1. Cos'è](01-cos-e.md) | le parti, chi la usa, dove vive, app o skill o quaderno pronto |
| [2. Cartella e manifest](02-cartella-e-manifest.md) | lo slug, ogni campo di `app.json`, `AGENT.md` |
| [3. Dati e funzioni](03-azioni.md) | `data`, `functions`, `run.py`, `ctx`, `lib/`, rete e chiavi, permessi |
| [4. Lo schermo](04-schermo.md) | SDK, Jenny Kit, sandbox, tasto Indietro, foto, lingua, le pagine (`jenny.page`) |
| [5. I componenti](05-componenti.md) | le schedine sulla bacheca, i 12 blocchi, le taglie, `show`, esempi |
| [6. Le funzioni che girano da sole](06-lettore.md) | `every`, `on`, `ctx.event`, `ctx.events`, lo stato |
| [7. I dati](07-dati.md) | collezioni, app di quaderno, dati di partenza, set per lingua |
| [8. Jenny e l'app](08-jenny-e-l-app.md) | `use_app`, bacheca e permessi, dall'app a Jenny, annullare, il tool `app` |
| [9. Provarla](09-provarla.md) | check, nocciolo, emulatore, CDP, log, bottega di prova |
| [10. Pubblicarla](10-pubblicarla.md) | `package.json`, versioni, quaderni pronti, pezzi dentro un pezzo, lista finale |
| [11. Errori](11-errori.md) | ogni messaggio, la causa, il rimedio |
| [12. Condurre un quaderno](12-condurre-un-quaderno.md) | `conducts`, `start`, `guide`, `answer`, le tappe, `path`, `go_to`, `ctx.Refuse` |
| [13. Momenti e luoghi](13-momenti-e-luoghi.md) | `wants`, `wake`, `arrive`, l'orologio dell'utente, notte, tetto, guasti |
| [14. Le frasi per Jenny](14-frasi-per-jenny.md) | `says`, i valori fra virgolette, come scriverle, `tell` |
| [15. Provarla nel nocciolo](15-provarla-nel-nocciolo.md) | il banco pytest, le porte, le trappole |

## Gli esempi

Gli esempi di formato 3 sono le tre app del catalogo, e i capitoli ne citano i pezzi:

| Pezzo | Mostra |
|---|---|
| [jenny.come-sto](../../catalog/jenny.come-sto/payload/) | un'app che conduce: sei tappe in una scheda, `save` con i rifiuti, il check-in della sera con `wants`, `ctx.events` per la seduta, i questionari contati in `lib/` |
| [jenny.corso-tedesco](../../catalog/jenny.corso-tedesco/payload/) | un corso: set per lingua, la revisione di ogni giorno, uno schermo che sveglia Jenny solo quando scrive l'utente |
| [jenny.viaggio](../../catalog/jenny.viaggio/payload/) | un viaggio: luoghi in `wants`, `arrive` e «sono qui», ore nel fuso di un posto (`ctx.place`, `ctx.to_local`), il tasto Conferma che solo l'utente preme |

Le cartelle in [esempi/](esempi/) sono app piccole, intere e nel formato 3:

| Esempio | Mostra |
|---|---|
| [esempio.lista-spesa](esempi/esempio.lista-spesa/payload/) | solo funzioni pronte (`items.add`, `.update`, `.query`), un componente `table` |
| [esempio.acqua](esempi/esempio.acqua/payload/) | tre funzioni Python che tornano lo stato, `ctx.Refuse`, `numbers` + `progress` + `week` |
| [esempio.meteo-casa](esempi/esempio.meteo-casa/payload/) | `net` e `every`: lo stato letto da un server ogni mezz'ora, `chart` e `status` |
| [esempio.vocaboli](esempi/esempio.vocaboli/payload/) | un'app di quaderno: dati di partenza, set per lingua, lo stato ricontato con `"on": ["write"]` |

| Schermo | Bacheca | Jenny |
|---|---|---|
| ![lista](foto/lista-schermo.png) | ![strisce](foto/strisce-casa.png) | ![jenny](foto/jenny-usa-le-app.png) |
| ![vocaboli](foto/vocaboli-schermo.png) | ![vocaboli](foto/striscia-vocaboli.png) | ![livello](foto/lista-livello.png) |

(Le foto della bacheca sono di prima dei componenti: lì le schedine avevano ancora i tasti.)

## Fonti (per chi aggiorna la guida)

Le regole vengono da questi file del repo di Jenny (ramo `flows`). Se una cambia, cambia qui.

| Argomento | File |
|---|---|
| manifest: formato, dati, funzioni, `net`, `secrets`, `says`, `conducts`, errori | `jenny/apps/manifest.py` |
| funzioni: `ctx`, scritture, ritorno, stato, debounce, `start`/`update` | `jenny/apps/functions.py` |
| chiamate di Jenny e dello schermo, parametri, `ctx.event` dei tasti | `jenny/apps/executor.py` |
| `lib/` e i moduli permessi | `jenny/apps/pylib.py`, `jenny/agent/tools/python_exec.py` |
| `ctx.http`, stato e suoi limiti | `jenny/board/micro.py`, `jenny/security/network.py` |
| `wants`: momenti, luoghi, tentativi | `jenny/apps/wants.py`, `jenny/places/` |
| il momento che scatta (`wake`, `arrive`) | `jenny/apps/hooks.py` |
| `say`: notte, tetto, guasti, risposte dalle notifiche | `jenny/apps/voice.py` |
| `says`, `guide`, `answer` | `jenny/apps/says.py` |
| guida e `tell` nel turno | `jenny/apps/tell.py` |
| un'app per quaderno che conduce | `jenny/apps/conduct.py` |
| `ctx.events` | `jenny/apps/events.py` |
| componenti: blocchi, taglie, `show` | `jenny/apps/slip_spec.py`, `jenny/apps/path_state.py`, `jenny/board/view.py` |
| il percorso: `path`, `go_to`, il foglio | `jenny/apps/path_state.py`, `jenny/apps/path_view.py`, `jenny/webui/path_commands.py`, `home-journey.js` |
| storage: op, query, limiti | `jenny/apps/storage.py` |
| app di quaderno, dati condivisi | `jenny/apps/data_home.py`, `jenny/apps/permissions.py` |
| set per lingua | `jenny/apps/languages.py` |
| SDK, Kit, grafici | `jenny/templates/ui/assets/apps/jenny-sdk.js`, `jenny-kit.css`, `jenny-charts.js` |
| controlli dello schermo, «stato ⇒ componenti», pubblicare con `says` | `jenny/agent/tools/app_tool.py` |
| pacchetto della bottega, quaderni pronti, `private` | `jenny/store/package.py`, `jenny/webui/store_commands.py` |
| come Jenny scrive le app | `jenny/skills/app-creator/` |
