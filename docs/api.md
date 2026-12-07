# Contratto HTTP della bottega

Base pubblica: `https://flagdizero.github.io/jenny-store/v1/` (fino al 07/12/2026 `https://jenny-store.flagdizero.com/v1/`, il server di hps). Solo GET, niente cookie, niente
identificativi del telefono. Sono file statici: dal 07/12/2026 la cartella `site/v1/` del repo,
servita da GitHub Pages ([github.md](github.md)); prima, il server in `server/` su hps, che
rispondeva alle stesse rotte.

## La fiducia

Il telefono crede all'**indice firmato**, non al server: verifica la firma (ECDSA P-256,
SHA-256, DER, staccata sui byte esatti di `index.json`) con le chiavi pubbliche scritte
nell'APK, poi crede agli hash che l'indice dà per pacchetti e copertine.

## Rotte

| Rotta | Risposta |
|---|---|
| `GET /v1/index.json` | l'indice. `ETag`, `Cache-Control: public, max-age=300`; con `If-None-Match` uguale → `304` |
| `GET /v1/index.json.sig` | la firma dell'indice in vetrina (stesso `ETag`) |
| `GET /v1/p/<id>/<versione>.jenny` | il pacchetto, `200`, `immutable`; `404` se nessun indice l'ha mai messo in vetrina |
| `GET /v1/c/<sha256>.<ext>` | una copertina (`svg`, `png`, `webp`, `jpg`), `immutable` |
| `GET /healthz`, `GET /readyz` | stato (`readyz` è `503` finché non c'è un indice) |

Errori: `{"error": "<codice>", "message": …}`. `404 not_found`, `404 no_index`,
`429 slow_down` (solo `server/`, nelle prove in locale; Pages risponde `404` con una pagina sua).

Ogni pezzo è gratis (dal 07/12/2026): niente più `402 payment_soon` né `X-Store-Owner`. Un
telefono di prima che manda ancora `X-Store-Owner` non cambia niente.

## L'indice

```json
{
  "format": 1,
  "serial": 7,
  "published": "2026-12-01T12:00:00Z",
  "key": "main-2026",
  "packages": [{
    "id": "jenny.viaggio", "kind": "flow", "version": "1.2",
    "url": "p/jenny.viaggio/1.2.jenny", "size": 10893, "sha256": "…",
    "meta": { "…": "tutto package.json, normalizzato da jenny.store.package" },
    "outline": { "lives": "notebook", "hasCode": false, "flows": {"en": {"name": "Trip", "phases": []}} },
    "minJenny": 0, "hasCode": false,
    "cover": {"url": "c/<sha256>.svg", "sha256": "…", "size": 812},
    "icon": {"url": "c/<sha256>.svg", "sha256": "…", "size": 1022},
    "source": {"repo": "https://github.com/flagdizero/jenny-store", "commit": "<sha1>",
               "path": "catalog/jenny.viaggio"}
  }],
  "featured": [],
  "retired": [{"id": "…", "upTo": "1.0", "security": false, "reason": {"en": "…"}}]
}
```

`icon` c'è solo se il pezzo porta `listing/icon.*`: l'icona quadrata, servita come le
copertine da `/v1/c/`. Un telefono che non la conosce la ignora.

`source` (dall'indice 18) dice da quale codice viene il pezzo: il repo, il commit, la cartella.
Prima di ogni pubblicazione la CI di GitHub ricostruisce il pezzo da lì e confronta la voce
intera, byte per byte (`bottega verify`). Un telefono che non lo conosce lo ignora.

Regole che il telefono dà per scontate e controlla lo stesso:

- `format` dice come leggere l'indice: uno più nuovo di quello che il telefono conosce si ignora.
- `serial` **sale sempre**: il telefono rifiuta un indice con un numero minore di quello che ha già visto.
- Il pacchetto si accetta solo se `size` e `sha256` tornano **prima** di aprirlo, e se il suo
  `package.json` dice le stesse cose di `meta`.
- `outline` è quel poco del payload che la vetrina deve vedere senza scaricare il pezzo (dove
  vive, se ha codice, `app.json` di un'app, nome e fasi di un flusso per lingua): lo scrive
  `jenny.store.package.outline`, lo rilegge `from_outline`.
- Ogni pezzo è gratis (dal 07/12/2026): l'indice non porta prezzi. Un telefono di prima che
  cerca `paid` non lo trova, e lo prende per gratis.
- `minJenny` è il `versionCode`: un pezzo che vuole una Jenny più nuova non si installa.
- Un `kind` che il telefono non conosce si salta.
- I file di una versione pubblicata non cambiano e non si cancellano mai.

## Amministrazione (solo `server/`, nelle prove in locale)

La vetrina vera non ha amministrazione: si pubblica con un push. Queste rotte sono del server
in `server/`, che oggi gira solo sul Mac per le prove con la chiave di prova.

`Authorization: Bearer <admin_token>`.

| Rotta | Cosa |
|---|---|
| `PUT /admin/v1/p/<id>/<versione>` | carica un pacchetto. Identico → `200`, nuovo → `201`, diverso → `409 version_taken` |
| `PUT /admin/v1/c/<sha256>.<ext>` | carica una copertina; l'hash deve tornare |
| `PUT /admin/v1/index` | `{"index": base64, "signature": base64}`. Accettato solo con chiave ammessa (`403 bad_key`), firma valida (`403 bad_signature`), `serial` che sale (`409 old_serial`), ogni file citato già caricato con l'hash giusto (`409 missing_file`/`bad_hash`) |
| `GET /admin/v1/stats?days=30` | scaricamenti per giorno, pezzo e versione |
