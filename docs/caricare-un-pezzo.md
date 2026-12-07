# Caricare un pezzo nella bottega

Come si mette in vetrina un'app, una skill o un flusso nuovo, e come si aggiorna uno che c'è già.
Si fa tutto **dal Mac**: la firma vuole la chiave privata, che sta solo lì
(`~/.jenny-store/main-2026.private.pem`). La vetrina è la cartella `site/v1/` del repo: la
pubblica GitHub, dopo aver controllato che ogni pezzo sia il codice che dice di essere
([github.md](github.md)).

In breve:

```bash
cd ~/Documents/GitHub/jenny-store
.venv/bin/python -m tools.bottega check                       # 1. controlla
git add catalog && git commit -m "…"                          # 2. il codice, committato
.venv/bin/python -m tools.bottega sign --key main-2026        # 3. firma (chiede la passphrase)
git add site state && git commit -m "Publish index N" && git push   # 4. GitHub verifica e pubblica
```

Il telefono vede il pezzo nuovo la prossima volta che apri la bottega (o al giro giornaliero).
Finché hps serve ancora i telefoni di prova di prima, dopo il push carica anche lì:
`.venv/bin/python -m tools.bottega publish --url http://100.124.67.77:8201`.

---

## 1. Com'è fatto un pezzo

Una cartella in `catalog/`, col nome uguale all'`id`:

```
catalog/jenny.piante/
  package.json        chi è: id, tipo, versione, testi della vetrina
  payload/            cosa si installa sul telefono
  listing/cover.svg   la copertina, larga 5:3 (svg, png, webp o jpg; al massimo 200 KB)
  listing/icon.svg    l'icona quadrata (stessi formati e tetto): la casa la usa dove il pezzo
                      è piccolo (lista, tessera d'app, scheda d'app); senza, ritaglia la copertina
  bench/              facoltativo: le prove con cui l'hai provato (non si installa)
```

Un pezzo fatto di più pezzi (il corso: flusso, app, skill) tiene le sue parti **dentro di sé**,
in `parts/`:

```
catalog/jenny.corso-tedesco/
  package.json  flow-src/  listing/
  parts/
    jenny.tedesco/         package.json  payload/  listing/
    jenny.conversazione/   package.json  payload/
```

Ogni parte resta un pezzo a sé sul telefono (si installa nel suo posto, ha la sua versione,
si aggiorna da sola), ma in vetrina si vede solo chi la porta.
`part_of` e `includes` **non si scrivono**: li ricava la build dalle cartelle. Se `includes` è
scritto (per decidere l'ordine in cui le parti entrano), deve elencare le stesse parti.

L'`id` è `autore.nome`, minuscolo, con trattini: `jenny.piante`, `jenny.corso-tedesco`.
**Non si cambia più** dopo la prima pubblicazione: è come il telefono riconosce il pezzo per
dire «Già tua» e «Aggiorna».

### Cosa va in `payload/`, per tipo

Solo questi file. Uno in più fa rifiutare tutto il pacchetto.

| Tipo | File ammessi |
|---|---|
| `app` | `app.json`, `AGENT.md`, `run.py`, la cartella `app/`, i dati di partenza `data/<collezione>.jsonl`, le traduzioni `data/lang/<lingua>/<collezione>.jsonl` |
| `skill` | `SKILL.md`, le cartelle `references/` e `scripts/` |
| `flow` | un `flow.<lingua>.json` per lingua, oppure, meglio, la cartella `flow-src/` accanto a `payload/` (vedi sotto) |

Il testo che Jenny legge (`SKILL.md`, `AGENT.md`, `references/`, le istruzioni di un flusso)
va **in inglese**: Jenny imita la lingua di quel che legge. `check` avvisa se trova italiano.

### `package.json`

Esempio, per un'app di spese di viaggio (era in vetrina fino al 01/12/2026):

```json
{
  "id": "jenny.spese-viaggio",
  "kind": "app",
  "version": "1.0",
  "group": {"it": "In viaggio", "en": "Travelling"},
  "title": {"it": "Spese di viaggio", "en": "Trip expenses"},
  "summary": {
    "it": "Segni chi ha pagato cosa; alla fine dice chi deve quanto a chi.",
    "en": "Note who paid for what; at the end it says who owes whom."
  },
  "description": {"it": "…", "en": "…"},
  "say": {"it": "segna 42 € di cena, ho pagato io", "en": "note 42 € for dinner, I paid"},
  "preview": [
    {"who": "user", "text": {"it": "Cena al Bairro Alto, 42 €, ho pagato io", "en": "…"}},
    {"who": "jenny", "text": {"it": "Segnata. Finora Marta ti deve 15 €.", "en": "…"}}
  ]
}
```

| Campo | Cosa fa | Obbligatorio |
|---|---|---|
| `id`, `kind`, `version` | chi è; `kind` è `app`, `skill` o `flow`; `version` tipo `1.0` o `1.2.3` | sì |
| `title` | il nome in vetrina, per lingua (max 60 caratteri) | sì |
| `summary` | una riga, per lingua (max 160 caratteri) | sì |
| `description` | il testo lungo della scheda | no |
| `group` | il gruppo dentro lo scaffale («In viaggio», «Per esercitarti») | no |
| `say` | la frase d'esempio da dire a Jenny | no |
| `preview` | l'anteprima in tre battute (max 6), `who` è `user` o `jenny` | no |
| `hosts` | i siti con cui il codice parla; `check` rifiuta un indirizzo non dichiarato | se il codice va in rete |
| `includes` | l'ordine in cui entrano le parti di `parts/`; se manca, le prende tutte | no |
| `part_of` | non si scrive: una parte lo prende dalla cartella in cui sta | — |
| `lives` | `notebook` per una skill che si copia nei quaderni | no |
| `notebook` | `{lingua: nome}` del quaderno nuovo che un flusso crea (senza spazi) | no |
| `private` | `true` su un flusso: il quaderno nasce privato, e quel che si dice lì non finisce mai fra i fatti dell'utente (`USER.md`). Vale dalla prima release dopo la 2.1.0 (`versionCode` 19): metti anche `minJenny` con il suo `versionCode` | no |
| `languages` | `[{code, name}]`: le lingue in cui si segue un corso | no |
| `minJenny` | il `versionCode` minimo di Jenny; sotto, «Serve una Jenny più recente» | no |

**Niente `price` né `paid`**: ogni pezzo della bottega è gratis (dal 07/12/2026), e `check`
rifiuta un pezzo che li scrive.

### Un flusso: `flow-src/`

Invece di scrivere un `flow.<lingua>.json` per lingua, si scrive una volta sola:

```
catalog/jenny.viaggio/flow-src/
  flow.json        fasi, oggetti, condizioni e le istruzioni per Jenny, in inglese
  text.it.json     i nomi che l'utente vede, in italiano, per id
  text.en.json     gli stessi, in inglese
```

La build compone un `flow.<lingua>.json` per ogni `text.<lingua>.json`. Un testo che manca o
che avanza ferma la build. Esempi completi: `catalog/jenny.viaggio/`, `catalog/jenny.corso-tedesco/`.

**Un flusso è un quaderno pronto, e nasce sempre nuovo.** Sul telefono si prende solo in un
quaderno creato apposta, mai in uno che l'utente ha già: le sue regole si mescolerebbero a quelle
del quaderno. Un'app o una skill di quaderno (`lives: notebook`) invece entrano anche in uno
che c'è.

**Le regole del quaderno: `rules`.** Le istruzioni delle fasi dicono cosa fare in ciascuna;
come funziona tutto il quaderno va in `rules`, in cima a `flow.json`, in inglese (al più 4000
caratteri; `{language}` e gli id dei testi si sostituiscono come nelle istruzioni). Jenny le
legge a ogni turno di quel quaderno **dopo** il suo `AGENTS.md`, e dove si contraddicono
vincono loro: sul carattere di Jenny, sulle regole che l'utente scrive nel quaderno, su quel
che sa di lui. Non allentano mai le regole di sicurezza di Jenny. Restano del pezzo: l'editor
del flusso non le tocca, una versione nuova le sostituisce anche nei quaderni già presi. Il
pezzo non scrive mai l'`AGENTS.md` del quaderno, che è dell'utente. Esempio:
`catalog/jenny.come-sto/flow-src/flow.json`. Servono Jenny con questo campo (da `flows`
dopo il 02/12/2026); una Jenny più vecchia le ignora.

**Un'uscita non si appende a un sì/no che l'utente può negare.** Dopo ogni scrittura il motore
dice a Jenny di chiedere all'utente il campo che manca e di scrivere quel che risponde. Su un
sì/no che apre la fase solo se è vero, un «no» naturale lo scrive falso e la fase resta chiusa
(per esempio «vuoi vedere qualcuno?» «no, per ora»). Usa una scelta con una voce per ogni
risposta, ognuna con la sua uscita, e una fase che serve solo a una delle due con `only_if`
(si salta da sola). `check` avvisa quando trova un'uscita così. Non è un'uscita così un sì/no
che legge il codice da un'app (`from_app`), né uno in una fase con un'altra uscita che scatta da
sola: lì «no» vuol dire «non ancora», come il check-in del viaggio.

---

## 2. Prendere un'app o una skill che Jenny ha fatto sul telefono

Le app stanno in `files/workspace/apps/<slug>/`, le skill in `files/workspace/skills/<nome>/`.
Si copia la macchina, **mai `data/`** (sono i tuoi dati).

Sull'emulatore (build debug):

```bash
mkdir -p /tmp/presa && adb -s emulator-5554 exec-out run-as com.flagdizero.jenny tar -C files/workspace/apps -cf - piante | tar -xf - -C /tmp/presa
```

Sul Titan (release, serve `su`):

```bash
adb shell "su -c 'tar -C /data/data/com.flagdizero.jenny/files/workspace/apps -cf - piante'" | tar -xf - -C /tmp/presa
```

Poi:

```bash
mkdir -p catalog/jenny.piante/payload catalog/jenny.piante/listing
cp -R /tmp/presa/piante/{app.json,AGENT.md,app} catalog/jenny.piante/payload/
# run.py solo se c'è; data/ MAI (tranne i dati di partenza voluti, data/<collezione>.jsonl)
```

Scrivi `package.json` e metti una copertina in `listing/cover.svg`, poi segui il §3.

---

## 3. Pubblicare

```bash
cd ~/Documents/GitHub/jenny-store
```

**Controlla.** Tutti i pezzi, o uno solo:

```bash
.venv/bin/python -m tools.bottega check jenny.piante
```

`ok` vuol dire che va. `error:` ferma la firma. `warn:` è un avviso (italiano nel testo per
Jenny, nessuna prova in `bench/`): si può pubblicare, ma guardaci.

**Committa il codice.** L'indice dirà, per ogni pezzo nuovo, da quale commit viene: `sign`
rifiuta di firmare se in `catalog/` o `tools/` c'è qualcosa non committato.

```bash
git add catalog && git commit -m "Add jenny.piante 1.0"
```

**Firma.** Rifà tutti i pacchetti, li scrive in `site/v1/` (mai sopra un file già pubblicato con
altri byte), scrive l'indice e lo firma. Chiede la passphrase di `main-2026`:

```bash
.venv/bin/python -m tools.bottega sign --key main-2026
```

Deve dire `index N signed with main-2026: … pieces in site/v1`. Il registro
`state/published-main-2026.json` ricorda il numero, l'impronta e il commit di ogni versione.

**Controlla e pubblica.** La stessa verifica della CI, poi il push:

```bash
.venv/bin/python -m tools.bottega verify
git add site state && git commit -m "Publish index N" && git push
```

`verify` ricostruisce ogni pezzo dal suo commit e deve finire con «Published.». Sulla CI di
GitHub la stessa verifica precede la pubblicazione: se è rossa, la vetrina resta com'era.

**Verifica da fuori**, dopo qualche minuto (la cache di Pages tiene l'indice dieci minuti):

```bash
curl -s "https://flagdizero.github.io/jenny-store/v1/index.json?v=$(date +%s)" | grep -o '"serial": [0-9]*'
```

---

## 4. Aggiornare un pezzo

Cambia i file, **alza `version`** in `package.json` (`1.0` → `1.1`), poi `check`, commit,
`sign`, commit e push. Sul telefono compare «Aggiorna»; i dati di chi lo usa restano.

Una versione già pubblicata **non cambia mai i suoi byte**: se cambi un file e non alzi la
versione, `sign` si ferma con «was published with other bytes: raise its version».

## 5. Togliere un pezzo dalla vetrina

```bash
.venv/bin/python -m tools.bottega retire jenny.piante --key main-2026 --reason "Sostituita da jenny.piante-2"
```

Poi `sign`, commit e push. Chi l'ha già lo tiene e funziona; in «Già tue» vede «Ritirata».
Con `--security`, Jenny lo spegne sui telefoni (l'utente può riaccenderlo). I file in
`site/v1/` restano: niente si cancella.

## 6. Le statistiche

Solo finché la bottega è servita da hps: scaricamenti per giorno, pezzo e versione (niente IP,
niente telefono), dalla porta admin. GitHub Pages non conta niente.

```bash
curl -s -H "Authorization: Bearer $(cat server/secrets/admin_token)" "http://100.124.67.77:8201/admin/v1/stats?days=30"
```

## 7. Quando qualcosa dice di no

| Messaggio | Cosa vuol dire | Cosa fare |
|---|---|---|
| `part_of says …, but it sits in …/parts/` | una parte dice di appartenere a un altro pezzo | togli `part_of`: lo decide la cartella |
| `includes … but parts/ holds …` | `includes` non elenca le stesse parti di `parts/` | correggi `includes`, o toglilo |
| `bad_file: … is not allowed in a … package` | un file che il tipo non ammette | toglilo da `payload/` (vedi la tabella del §1) |
| `the code calls …, which hosts does not declare` | il codice chiama un sito non dichiarato | aggiungilo in `hosts`, o toglilo dal codice |
| `"price": every piece of the shop is free` | hai scritto `price` o `paid` | toglilo |
| `was published with other bytes: raise its version` | hai cambiato un pezzo senza alzare la versione | alza `version` |
| `commit these first, the index says which commit…` | `catalog/` o `tools/` hanno modifiche non committate | committale, poi `sign` |
| `already published with other bytes: site/v1/…` | un file della vetrina uscirebbe diverso | alza `version`; non toccare `site/v1/` a mano |
| una riga rossa di `verify` | vedi la tabella in [github.md](github.md#se-la-ci-è-rossa) | |
| `version_taken` (da publish, solo hps) | sul server c'è già quella versione con byte diversi | alza `version` e rifirma |
| `old_serial` | il server ha già un indice più nuovo | rifirma (`sign` sale di uno) |
| `bad_signature` / `bad_key` | firmato con una chiave che il server non accetta | firma con `main-2026` (mai `test` verso hps) |
| `missing_file` | l'indice cita un file non caricato | rilancia `publish`: carica tutto prima dell'indice |
| `unauthorized` | token admin sbagliato o mancante | ricopia `admin_token` da hps |
| `refusing to send the admin token to …` | indirizzo non Tailscale né https | usa `http://100.124.67.77:8201` |

## 8. Le chiavi

- `main-2026`: firma tutto. Privata in `~/.jenny-store/`, cifrata, con una copia offline.
- `spare-2026`: la riserva. Non si usa finché la principale non si perde o si teme rubata;
  allora `sign --key spare-2026`, e la release dopo di Jenny porta una riserva nuova.
- `test`: solo per le prove in locale (il container sul Mac): `sign --key test` scrive in
  `dist/v1/`, mai nella vetrina, e `publish --trial` carica da lì. `verify` la rifiuta, il server
  su hps pure, e un APK di release non la conosce.
