# La bottega su GitHub

Dal 07/12/2026 la vetrina è una cartella del repo, `site/`, servita da GitHub Pages su
`jenny-store.flagdizero.com`. Il telefono non cambia niente: stesso indirizzo, stesse rotte
(`/v1/index.json`, `/v1/index.json.sig`, `/v1/p/…`, `/v1/c/…`), stessa firma con le chiavi
scritte nell'APK.

## Perché

Ogni pezzo è gratis: il server non aveva più niente da far pagare. E chi scarica un pezzo deve
poter vedere cosa contiene: il codice è in `catalog/`, e l'indice dice da quale commit e cartella
viene ogni pezzo (`source`).

## Chi controlla cosa

| Prima (server su hps) | Adesso |
|---|---|
| il server rifiutava un indice con firma sbagliata | `verify` sulla CI, prima di pubblicare |
| il server rifiutava un file già caricato con altri byte (`409`) | `sign` si ferma; `verify --base` sulla CI |
| il server rifiutava un `serial` che non sale | `verify --base`; e il telefono lo rifiuta comunque |
| — | **ogni pezzo si ricostruisce dal suo commit, byte per byte** |
| contava gli scaricamenti per pezzo e giorno | non c'è più: Pages non dà contatori |

La CI è [`.github/workflows/shop.yml`](../.github/workflows/shop.yml): a ogni push su `main` gira
`verify`; se passa, pubblica `site/` su Pages. Su una pull request gira solo la verifica. Il
riassunto della verifica (pezzo, versione, commit, «same bytes») è nella pagina della run.

## Il giro di una pubblicazione

```bash
python -m tools.bottega check
git add catalog && git commit -m "jenny.piante 1.1"    # il codice prima: sign cita questo commit
python -m tools.bottega sign --key main-2026           # chiede la passphrase
git add site state && git commit -m "Publish index N" && git push
```

`sign` rifiuta un albero con `catalog/` o `tools/` non committati: il commit citato deve
contenere il codice del pacchetto. Una versione prende il suo commit la prima volta che esce e
lo tiene: rifirmare dopo altri commit non lo cambia (`state/…json`, `sources`).

Pages mette `Cache-Control: max-age=600`: un indice nuovo arriva ai telefoni entro dieci minuti
più il giro della bottega.

## Il passaggio (una volta)

Fatto nel repo: `site/v1/` contiene tutto quello che hps ha pubblicato (indice 17 compreso,
controllato file per file contro `state/published-main-2026.json`), meno dieci file caricati e
mai finiti in un indice. Resta da fare, nell'ordine:

1. **Il repo su GitHub.** Il repo pubblico parte da un solo commit, senza la storia di prima
   (decisione del 07/12/2026): la storia completa resta privata su Forgejo, nel repo
   `jenny-store` di prima, da archiviare. Crea `flagdizero/jenny-store` (pubblico) e fai il push
   del ramo `public` come `main`; da lì GitHub è la casa del repo (la copia sul Mac punta a
   GitHub, e su Forgejo resta l'archivio).
2. **Pages.** *Settings → Pages → Source: GitHub Actions*.
3. **Il primo indice con il codice.** L'indice 17 non dice ancora da quale commit viene ogni
   pezzo, quindi la prima CI è rossa, ed è giusto. Firma l'indice 18 (`sign --key main-2026`),
   committa e fai push: la CI ricostruisce tutto e pubblica. Fino al punto 5, carica lo stesso
   indice anche su hps (`publish --url http://100.124.67.77:8201`): i telefoni sono ancora lì.
4. **Prova Pages prima del dominio.** `https://flagdizero.github.io/jenny-store/v1/index.json`
   deve dare l'indice 18, identico a quello di hps.
5. **Il dominio.** *Settings → Pages → Custom domain*: `jenny-store.flagdizero.com`. Poi su
   Cloudflare: togli il Public Hostname dal tunnel e metti un record `CNAME jenny-store →
   flagdizero.github.io`, **solo DNS** (nuvola grigia), finché GitHub non ha emesso il
   certificato; poi *Enforce HTTPS*. Controlla da fuori:
   `curl -sI https://jenny-store.flagdizero.com/v1/index.json` deve dire `server: GitHub.com`.
   Jenny non segue i redirect (`follow_redirects=False`): l'indirizzo deve rispondere da sé,
   ed è per questo che il dominio resta quello di prima.
6. **Spegni hps.** Quando il dominio risponde da GitHub, sul server:
   `cd ~/docker-srv/jenny-store && docker compose down` (il volume `data` resta finché non
   decidi di cancellarlo), e togli la voce da `hps-dashboard/sites.json`. Poi `server/`,
   `docker-compose.yml`, `Dockerfile`, `publish` e `docs/operations.md` si possono togliere dal
   repo.

## Se la CI è rossa

| Riga del riassunto | Cosa vuol dire | Cosa fare |
|---|---|---|
| `the index does not say which code it comes from` | un indice firmato prima di questo giro | rifirma (`sign`) |
| `commit … is not in this repo's history` | hai firmato su un commit non spinto, o riscritto la storia | fai push del commit; mai `push --force` su `main` |
| `the code at … builds something else` | il pacchetto non è quel codice | rifirma da un albero pulito; se succede da solo, il formato è cambiato: `sync-format`, alza la versione |
| `… was published with other bytes` / `… is gone` | un file di `site/v1/` è cambiato o sparito | rimettilo com'era (`git checkout <prima> -- site/v1/…`) |
| `serial … is not above` | l'indice è tornato indietro | rifirma |
| `index.json.sig does not verify` | indice toccato a mano dopo la firma | rifirma |
