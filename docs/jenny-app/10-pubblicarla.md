# 10. Pubblicarla nella bottega

Un'app pubblicata è un **pezzo** del catalogo: una cartella `catalog/<autore>.<nome>/` con il
`package.json` per la vetrina, il `payload/` (l'app) e la copertina. La procedura di firma e
caricamento è in [../caricare-un-pezzo.md](../caricare-un-pezzo.md); qui c'è quello che è proprio
di un'app.

## Lo scheletro

```bash
cd ~/Documents/GitHub/jenny-store
.venv/bin/python -m tools.bottega new jenny.lista-spesa --kind app
.venv/bin/python -m tools.bottega new jenny.vocaboli --kind app --notebook
.venv/bin/python -m tools.bottega new jenny.quiz --kind app --part-of jenny.corso-tedesco
```

Crea `package.json`, `listing/cover.svg` provvisoria e un payload che passa già il check.

**Da un'app che esiste** (fatta da Jenny sul telefono, o copiata):

```bash
mkdir -p /tmp/presa && adb -s emulator-5554 exec-out run-as com.flagdizero.jenny \
  tar -C files/workspace/apps -cf - piante | tar -xf - -C /tmp/presa
.venv/bin/python -m tools.bottega new jenny.piante --kind app --from /tmp/presa/piante
# con dei dati di partenza: --seed <collezione> (ripetibile)
```

Prende `app.json`, `AGENT.md`, `run.py`, `lib/`, `app/`; **mai** `data/` (sono i dati dell'utente), salvo le
collezioni indicate con `--seed`. Dal Titan (release): `adb shell "su -c 'tar -C
/data/data/com.flagdizero.jenny/files/workspace/apps -cf - piante'" | tar -xf - -C /tmp/presa`.

## La cartella di un'app

```
catalog/jenny.lista-spesa/
├── package.json
├── listing/cover.svg          la copertina, larga 5:3 (svg, png, webp, jpg; al massimo 200 KB)
├── listing/icon.svg           l'icona quadrata: un simbolo solo, leggibile a 32 px
└── payload/
    ├── app.json
    ├── AGENT.md
    ├── run.py                 se dichiara funzioni Python
    ├── lib/…                  i moduli Python che run.py importa (solo .py)
    ├── app/…                  lo schermo
    └── data/                  solo dati di partenza e set per lingua
        ├── words.jsonl
        └── lang/it/words.jsonl
```

Nel payload di un'app sono ammessi solo: `app.json`, `AGENT.md`, `run.py`, tutto sotto `app/`, i
file `.py` sotto `lib/`, i
dati di partenza `data/<collezione>.jsonl` (mai `readings`, `latest`, `state`) e i set
`data/lang/<codice>/<collezione>.jsonl`. Un file in più fa rifiutare il pacchetto. L'intero pacchetto
al massimo 2 MB e 400 file, copertina compresa (fino alla 2.1.0, `versionCode` 19, erano 200: un pezzo
più grande dichiara `minJenny` con il `versionCode` della release dopo).

## `package.json` per un'app

```json
{
  "id": "jenny.lista-spesa",
  "kind": "app",
  "version": "1.0",
  "group": {"it": "In casa", "en": "At home"},
  "title": {"it": "Lista della spesa", "en": "Shopping list"},
  "summary": {"it": "Cosa comprare, da spuntare mentre fai la spesa.",
              "en": "What to buy, ticked off as you shop."},
  "description": {"it": "…", "en": "…"},
  "say": {"it": "aggiungi il latte alla spesa", "en": "add milk to the shopping list"},
  "preview": [
    {"who": "user", "text": {"it": "Metti in lista il latte", "en": "Put milk on the list"}},
    {"who": "jenny", "text": {"it": "Fatto. Ora sono 4 cose.", "en": "Done. That makes 4 things."}}
  ],
  "hosts": ["api.open-meteo.com"]
}
```

Cose proprie di un'app:

- **`hosts`**: ogni host che il pezzo chiama (in genere gli stessi di `net` in `app.json`). Il
  check cerca gli indirizzi nei file di codice del payload e rifiuta un host usato e non
  dichiarato. Si vede nella scheda.
- **`lives`**: non serve scriverlo, la bottega lo legge da `app.json`. Se lo scrivi, deve essere
  uguale.
- **`languages`** e **`notebook`** (app di quaderno con set per lingua):
  `"languages": [{"code": "it", "name": "Italiano"}, {"code": "en", "name": "English"}]` (la prima è
  quella di partenza, il nome nella sua lingua) e `"notebook": {"it": "Vocaboli", "en": "Words"}`
  (il nome del quaderno nuovo). La bottega chiede la lingua e sceglie il set di quella lingua per
  le app del pezzo, prima che l'app cominci. **Solo con i set**: ogni codice di `languages` vuole
  la sua cartella `data/lang/<codice>/`, se no `check` lo rifiuta. Un'app che non ha dati da
  tradurre non dichiara `languages`: parla già la lingua dell'utente (`ctx.language`, i nomi per
  lingua dei componenti), e `notebook` da solo basta per il nome del quaderno.
- **`private`** (`true`), solo su un pezzo `app` che conduce: vedi sotto.
- **`tileInk`** (`"#ffffff"`): il colore del nome sulle copertine.
- **`minJenny`**: il `versionCode` minimo di Jenny, se l'app usa qualcosa di nuovo.

Il resto dei campi (`title`, `summary` ≤ 160 caratteri, `preview` ≤ 6 battute…) è nella tabella di
[../caricare-un-pezzo.md](../caricare-un-pezzo.md).

## Dove finisce sul telefono

| Pezzo | Gesto in vetrina | Cosa succede |
|---|---|---|
| app `general` | «Installa» | in `apps/<nome>/` (o `<nome>-2` se c'è già), con i dati di partenza; compare nella pagina App |
| app `notebook` | «Aggiungi» → «In quale quaderno?» | la macchina una volta in `apps/`, la scheda sulla bacheca del quaderno scelto (o di uno nuovo); i dati partono vuoti nel quaderno; gira la sua funzione `start`, se ce l'ha |
| app che conduce (`"conducts": true`) | sempre in un quaderno **nuovo** | come sopra, ma il quaderno nasce col pezzo: nome da `notebook`, copertine `tile-v`/`tile-h`, privato con `private` |
| pezzo `part_of` un altro | entra con lui | come sopra, senza una tessera sua in vetrina |

## Versioni e aggiornamenti

- Ogni cambio, anche di una riga, **alza `version`**: una versione pubblicata non cambia mai i suoi
  byte (`sign` si rifiuta).
- All'aggiornamento: codice, `AGENT.md` e set per lingua nuovi; i dati dell'utente restano; arriva solo
  una collezione di partenza che l'utente non ha. La versione di prima va nel cestino.
- Una collezione che rinomini è una collezione nuova: i dati vecchi restano sotto il nome vecchio.
  Rinomina con giudizio, e se serve fallo leggere a entrambi i nomi.
- Un campo dello stato rinominato: `ctx.state` ha ancora quello vecchio finché una funzione non
  torna uno stato nuovo.
- Dopo l'aggiornamento gira, una volta per quaderno, la funzione con `"on": ["update"]`: è lì che
  porti i dati alla forma nuova ([6](06-lettore.md)).

## Un quaderno pronto

Un pezzo `app` il cui `app.json` dice `"conducts": true` è un **quaderno pronto**: è l'app a dire
come funziona il quaderno ([12](12-condurre-un-quaderno.md)). Per questo si prende **sempre in un
quaderno nuovo**, mai in uno che c'è già (le sue regole si mescolerebbero a quelle dell'utente).
Nel suo `package.json`:

- **`notebook`**: `{lingua: nome}`, il nome del quaderno che nasce;
- **`private`**: `true` fa nascere il quaderno privato (`private: true` nella frontmatter del suo
  `AGENTS.md`): quel che si dice lì non diventa mai un fatto di `USER.md`;
- **`listing/tile-v.*`** e **`listing/tile-h.*`**: le copertine del quaderno nella pagina Quaderni,
  verticale (la tessera alta) e orizzontale; stesso tetto di 200 KB della copertina;
- **`languages`**, se il quaderno si segue in più lingue.

Appena posata, l'app gira la sua funzione `"on": ["start"]`: la prima guida e il primo messaggio.

## Pezzi dentro un pezzo

Un pezzo può portare altri pezzi **dentro di sé**, in `parts/`:

```
catalog/jenny.come-sto/
  package.json  payload/  listing/     (l'app che conduce il quaderno)
  parts/
    jenny.prima-porta/                 (una skill)
    jenny.seduta/                      (una skill)
```

`part_of` e `includes` li scrive la build dalle cartelle (al massimo 8 parti): le parti si
installano col pezzo e non hanno una tessera loro in vetrina. Una parte che vive nei quaderni entra nel quaderno prima che l'app cominci.
Se l'utente apre l'app fuori da un quaderno, lo schermo può mandarlo alla scheda del pezzo con
`jenny.openStore('jenny.corso-tedesco')`.

## Prima di pubblicare

- [ ] `bottega check` verde
- [ ] i test nel nocciolo verdi ([15](15-provarla-nel-nocciolo.md))
- [ ] provata su jenny_s22: schermo, componenti sulla bacheca, Jenny che usa una funzione, le
      funzioni che girano da sole con un valore vero ([09-provarla.md](09-provarla.md))
- [ ] testi per l'utente nelle sue lingue; `AGENT.md`, descrizioni delle funzioni e `says` in
      inglese
- [ ] `hosts` completo, niente chiavi nel codice (le dà l'utente: `secrets`)
- [ ] copertina vera al posto di quella provvisoria
- [ ] `version` alzata se il pezzo esisteva

Poi: `sign --key main-2026`, `publish`, commit (in [../caricare-un-pezzo.md](../caricare-un-pezzo.md)).

Avanti: [11. Errori](11-errori.md).
