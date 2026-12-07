# 5. I componenti (`components`)

Sulla bacheca di un quaderno **l'app è la sua icona**: un tocco apre lo schermo dell'app (o, se
non ne ha, il cassetto). Accanto all'icona, legati a lei da un filo suo, stanno i suoi
**componenti**: schedine di carta **solo da leggere**, con un'intestazione (il nome del
componente, un dato a destra) e sotto **da 1 a 4 blocchi**. Le disegna la casa da quello che
scrivi nel manifest: niente HTML. Un tocco su una schedina apre l'app **sulla sua pagina**.

L'utente le sposta, non le toglie: toglie l'icona, e con lei l'app e tutte le schedine.

**Sono obbligatori per un'app che tiene stato** (un blocco `state`, o una funzione che scrive).
Un'app senza stato (un convertitore) non ne dichiara, e sulla bacheca è solo la sua icona.

Il **primo** componente fa anche da riassunto dell'app: quello che legge Jenny, il cassetto delle
app e la copertina.

## La forma

```json
"components": [
  { "id": "lista", "name": { "it": "Da comprare", "en": "To buy" }, "opens": "lista",
    "collection": "items",
    "where": { "done": false },
    "meta": { "count": true, "where": { "done": false }, "label": { "it": "da comprare", "en": "to buy" } },
    "blocks": [
      { "kind": "table", "columns": { "what": { "label": "" }, "qty": { "label": "" } }, "max": 4 }
    ] }
]
```

| Campo | Cosa fa |
|---|---|
| `id` | il nome del componente: minuscole, cifre e `_`, al massimo 32 caratteri, unico nell'app. `show` e `path` ([12](12-condurre-un-quaderno.md)) lo usano. Da 1 a 8 componenti |
| `name` | il nome sulla schedina: testo, o un testo per lingua |
| `opens` | la pagina dello schermo che la schedina apre: minuscole, cifre, `-` e `_`. Lo schermo la legge in `jenny.page` ([4](04-schermo.md)). Senza, l'app si apre sulla sua home |
| `collection` | la collezione che i blocchi leggono se non ne nominano una. Senza `state` è obbligatoria (o la prende dal primo blocco che ne nomina una). **Con uno `state`**: senza `collection` il componente legge lo stato salvato; con `collection` legge quella collezione (il Viaggio ha lo stato della tappa e una schedina per ogni scheda) |
| `where` | un filtro di uguaglianza sui record (`{"done": false}`). Un valore `"$nome"` prende il parametro `nome` della posa. `"$notebook"` è sempre disponibile: il quaderno della bacheca |
| `params` | parametri che la bacheca chiede quando posi l'app (quale sensore, quale lista): `{nome: {label}}`, nomi `^[a-z][a-zA-Z0-9_]*$` |
| `meta` | il dato a destra dell'intestazione: `{field, unit, label}` (un campo dell'ultimo record) o `{count: true, where, label}` (quanti record). Senza, la casa mostra lo stato («alle 14:02», «fermo da 2 g») |
| `alarm` | `{field, op, value}`, `op` fra `<` `<=` `>` `>=` `==` `!=`: la schedina diventa rossa quando l'ultimo record lo soddisfa |
| `staleAfterMinutes` | dopo quanti minuti senza dati nuovi la schedina diventa grigia («fermo»). Con uno `state` aggiornato da una funzione a orario, il default è tre giri del suo `every`; senza `every` lo stato non diventa «fermo» da solo |
| `trendDays` | giorni dell'andamento (0–31; con uno `state` default 7) |
| `blocks` | da 1 a 4 blocchi (sotto) |

Le **etichette** (`name`, `label`, `unit`) sono testo (al massimo 40 caratteri; il nome 32)
oppure un testo per lingua: `{"it": "oggi", "en": "today"}`. La schedina mostra quella della
lingua del quaderno, poi `it`, poi la prima.

## Quali si vedono: `show`

Finché nessuna funzione dice altro, sulla bacheca ci sono **tutti** i componenti dichiarati: Note,
che non ha codice, mostra la sua schedina senza scrivere niente. Una funzione può tornare `show`,
**l'elenco intero** degli id da mostrare adesso (`[]`: solo l'icona); vale finché un'altra
funzione non ne torna uno nuovo, ed entra nell'annulla del turno come i dati.

```python
return {"state": ..., "show": ["oggi", "questionari"]}
```

Chi conduce un quaderno lo cambia tappa per tappa ([12](12-condurre-un-quaderno.md)). Un id che
non è fra i `components` rompe la chiamata: `show: 'x' is not a component of this app (…)`.

## Le taglie

Ogni blocco occupa **righe intere**; la schedina prende la taglia più piccola che le contiene:

| Taglia | Righe |
|---|---|
| S | 2 |
| M | 4 |
| L | 6 |
| XL | 9 |

Oltre 9 righe l'app è rotta: `components.<id>.blocks take N rows: a strip holds at most 9 (XL)`.
Le liste contano al loro `max` (non ai dati), così la bacheca non salta quando i dati cambiano. Un
blocco `month` rende sempre la schedina XL.

## I 12 blocchi

I blocchi che leggono «l'ultimo record» usano il record più recente della collezione (con uno
`state` e senza `collection`: l'ultimo stato salvato). In quel caso i campi nominati **devono**
essere campi dello stato, del tipo giusto (se no: ``.field: 'x' is not a field of the app's
`state` (…)``).

| `kind` | Righe | Campi | Mostra |
|---|---|---|---|
| `value` | 2 | `field`, `unit`, `label`, `trend` (default `true`: la linea della settimana), `delta` (un campo, es. la variazione %), `deltaUnit` | un numero grande |
| `numbers` | 2 | `items`: 1–3 di `{field, label, unit}` o `{count: true, where, collection, label}` | fino a tre numeri affiancati |
| `chart` | 2 | `field` (numero), `days` (1–31, default 7), `unit` | un grafico; la soglia di `alarm` è una fascia |
| `status` | 1 | `online` (campo vero/falso: `false` = rosso), `text` (campo testo o numero) | una pastiglia: fresco / fermo / in allarme |
| `progress` | 1 | `field`, `max` (numero, o il campo che tiene l'obiettivo), `unit`, `label` | una barra d'avanzamento |
| `bars` | `max` (default 3) | `collection`, `where`, `label`, `value`, `weight` (0–100), `target` (0–100), `unit`, `max` | barre per voce (es. le posizioni di un portafoglio) |
| `table` | `max` (default 5) | `collection`, `where`, `columns` (1–3: `{campo: {label, type, unit}}`), `max` | le ultime righe, la più nuova prima |
| `events` | `max` (default 3) | `collection`, `where`, `date`, `text`, `max` | i prossimi eventi, da oggi, il più vicino prima |
| `week` | 2 | `collection`, `where`, `date` (default `ts`) | questa settimana, coi giorni che hanno un record segnati |
| `month` | 6 (schedina XL) | `collection`, `where`, `date` (default `ts`), `alarmWhere` | questo mese |
| `note` | `lines` (1–3, default 2) | `field` (testo) | un testo dell'ultimo record |
| `photos` | 3 | `max` (1–3) | le ultime immagini di `data/media/` |

`max` delle liste va da 1 a 5. I nomi di campo seguono `^[a-zA-Z_][a-zA-Z0-9_]*$`.

## Niente tasti fuori dall'app

Le schedine **si leggono e basta**. Una spunta, un tasto, un interruttore, un contatore stanno
nello **schermo**, nella pagina che la schedina apre: lì c'è il Salva, l'Annulla e il contesto.
`checklist`, `buttons`, `switches` e `counter` sono rifiutati (`'checklist' is a control, and the
board only reads — put it in the app's screen`), e così `verbs`.

Fino al 03/12/2026 si poteva: la lista della spesa si spuntava dalla bacheca, «Come sto» aveva i
+/− dell'umore. Un'app di prima che li usa si rifà così: il blocco diventa la sua versione da
leggere (`checklist` → `table` delle voci aperte, `counter` → `numbers`), e il gesto va nello
schermo.

## Come scegliere

Di solito **un componente**: la cosa che conta a colpo d'occhio, poi al massimo uno o due blocchi
di contesto. Un secondo componente solo per una seconda pagina che l'utente guarda per conto suo
(un corso: «Oggi» da ripassare, «Lezione» dove sei).

| App | Blocchi | Taglia |
|---|---|---|
| un sensore | `value` + `chart` + `status` | L |
| un portafoglio | `value` (con `delta`) + `bars` | M o L |
| una lista della spesa | `table` delle voci aperte, col conto in `meta` | M |
| scadenze | `month` + `events` | XL |
| un obiettivo di risparmio | `progress` | S |
| un diario (spese, letture) | `numbers` + `table` | M o L |
| un'abitudine | `week` + `numbers` | M |

## Esempi pronti

**Lista della spesa** (si spunta nell'app; la schedina dice cosa manca):

```json
"components": [
  { "id": "lista", "name": "Da comprare", "opens": "lista", "collection": "items",
    "where": { "done": false },
    "meta": { "count": true, "where": { "done": false }, "label": "da comprare" },
    "blocks": [ { "kind": "table", "columns": { "what": { "label": "" } }, "max": 4 } ] }
]
```

**Sensore** (i campi sono quelli dello `state`):

```json
"components": [
  { "id": "sensore", "name": "Umidità",
    "alarm": { "field": "moisture", "op": "<", "value": 20 },
    "blocks": [
      { "kind": "value", "field": "moisture", "unit": "%", "label": "umidità" },
      { "kind": "chart", "field": "moisture", "days": 7 },
      { "kind": "status", "online": "online" }
    ] }
]
```

**Abitudine** (i bicchieri d'acqua: si segnano nell'app, la schedina li conta):

```json
"components": [
  { "id": "oggi", "name": "Acqua",
    "blocks": [
      { "kind": "numbers", "items": [ { "field": "today", "label": "bicchieri" } ] },
      { "kind": "week", "collection": "glasses" }
    ] }
]
```

**Scadenze:**

```json
"components": [
  { "id": "scadenze", "name": "Scadenze", "collection": "deadlines",
    "blocks": [
      { "kind": "month", "date": "due" },
      { "kind": "events", "date": "due", "text": "what", "max": 3 }
    ] }
]
```

## Le forme di prima

Un `summary` in cima al manifest è il formato di prima: l'app non si carica (`'summary' is from
before components…`). Si rifà come primo componente: `"components": [{"id": "main", "name":
"…", …lo stesso summary…}]`, senza i blocchi coi tasti. Dentro un componente si leggono ancora
le forme senza `blocks` (`view` con `value`, `chips`, `progress`, `list`, `table`); nelle app
nuove scrivi sempre `blocks`.

Avanti: [6. Le funzioni che girano da sole](06-lettore.md).
