# 4. Lo schermo

Lo schermo è `app/index.html`: una pagina che si apre **a tutto schermo** sopra la casa di
Jenny, dentro un `<iframe>` chiuso in una sandbox. Sopra c'è già la barra di Jenny col nome
dell'app e la chiusura.

## Lo scheletro

Parti sempre da qui:

```html
<!DOCTYPE html>
<html lang="it">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Lista della spesa</title>
  <link rel="stylesheet" href="/html-mobile/assets/apps/jenny-kit.css">
  <script src="/html-mobile/assets/apps/jenny-sdk.js"></script>
  <style>/* solo ritocchi di quest'app, pochi */</style>
</head>
<body>
  <main id="app"><div class="empty">Carico…</div></main>
  <script>
    async function render() {
      const { records } = await jenny.call('items.query');
      // costruisci il DOM coi componenti del Kit
    }
    render();
    window.addEventListener('jenny:data-changed', render);
  </script>
</body>
</html>
```

- `lang` è la lingua dell'utente (tutti i testi visibili nella sua lingua).
- **Niente titolo** (`<h1>` col nome dell'app): la barra di Jenny lo mostra già.
- Tutto quello che è solo di quest'app (CSS, JS) va **dentro** la pagina o in file accanto in
  `app/`. Le risorse comuni stanno in `/html-mobile/assets/...`.

## Cosa la pagina può raggiungere

Solo il gateway di Jenny. La pagina ha una Content-Security-Policy che ammette solo l'origine
stessa, più `data:` e `blob:`:

- **niente** script, font, immagini o fogli di stile da internet (CDN, Google Fonts…): non si
  caricano, e il telefono può anche essere offline;
- **niente** `fetch` verso siti: i dati da fuori passano da una funzione Python con `net`;
- un'immagine trovata sul web **non** si mostra con il suo indirizzo: va salvata nell'app (vedi
  [Foto](#foto)).

Risorse comuni disponibili:

| Indirizzo | Cosa |
|---|---|
| `/html-mobile/assets/apps/jenny-sdk.js` | l'SDK (obbligatorio) |
| `/html-mobile/assets/apps/jenny-kit.css` | il Jenny Kit: stile, temi, icone |
| `/html-mobile/assets/apps/jenny-charts.js` | grafici pronti (vuole d3) |
| `/html-mobile/assets/vendor/d3@7/d3.min.js` | d3 |

## L'SDK: `window.jenny`

Caricato nell'`<head>` prima del tuo codice.

| Membro | Cosa è |
|---|---|
| `jenny.slug` | lo slug vero dell'app sul telefono (può essere `lista-spesa-2`) |
| `jenny.notebook` | il quaderno dalla cui bacheca è stata aperta, o `''` dalla pagina App |
| `jenny.page` | la pagina che una schedina della bacheca ha chiesto (l'`opens` del componente), o `''` per la home; vedi [Le pagine](#le-pagine-jennypage) |
| `jenny.lang` | la lingua dell'interfaccia (`it`, `en`…) |
| `jenny.theme` | `'dark'` o `'light'` |
| `jenny.accent` | il colore d'accento del tema |
| `jenny.call(name, params)` | chiama una funzione dell'app; vedi sotto |
| `jenny.action(name, params)` | la stessa chiamata, ma torna la busta intera (`{ok, result}` per una funzione Python) |
| `jenny.discuss(text?)` | porta l'utente in chat, con *text* già scritto o vuoto |
| `jenny.openStore(id)` | apre la scheda di un pezzo della bottega (`jenny.corso-tedesco`) |
| `jenny.navigate(label, state)` / `jenny.back()` | i livelli interni, per il tasto Indietro |
| `jenny.media(name)` | l'indirizzo di una foto dell'app (`data/media/<name>`) |

### `jenny.call(name, params)`

```js
const { records } = await jenny.call('items.query');                   // query
const { record }  = await jenny.call('items.add', { what: 'latte' });  // add
await jenny.call('items.update', { id: item.id, done: true });         // update
await jenny.call('items.delete', { id: item.id });                     // delete
const { records: states } = await jenny.call('state.query');           // lo stato salvato
const out = await jenny.call('confirm_days');                          // una funzione Python
```

- Per una funzione pronta restituisce **l'oggetto intero** (`{ok, records, count}`, `{ok,
  record}`, `{ok, deleted}`): prendi il campo che ti serve. L'errore più comune è trattare il
  risultato come una lista (`const items = await jenny.call('items.query'); items.forEach(...)`
  → errore).
- Per una funzione Python restituisce **il dizionario che la funzione ha tornato**.
- Lo schermo può chiamare **solo funzioni dell'app**: anche per leggere lo stato serve
  `state.query` (esiste da sola quando l'app dichiara `state`; i record dal più vecchio, l'ultimo
  è adesso). Il check non controlla i nomi usati nel JavaScript.
- Se la chiamata fallisce o la funzione rifiuta, **lancia** un `Error` col testo (quello di
  `ctx.Refuse` per un rifiuto): avvolgi in `try/catch` dove vuoi dire qualcosa all'utente.
- I parametri al massimo 6000 caratteri.
- In un'app di quaderno l'SDK manda da sé il quaderno giusto: non passarlo tu.
- Una funzione Python chiamata dallo schermo lo sa: `ctx.event` è `{"kind": "call", "by":
  "screen"}`. Così il Viaggio rifiuta a Jenny i tasti che sono solo dell'utente (vedi
  [6](06-lettore.md#ctxevent-chi-ha-chiamato)).

### L'evento `jenny:data-changed`

Quando i dati dell'app cambiano mentre lo schermo è aperto — Jenny che scrive («segna il latte
come preso»), una funzione che gira da sola e salva uno stato nuovo, una funzione `background` che
finisce — la pagina riceve l'evento `jenny:data-changed` su `window`. Ridisegna:

```js
window.addEventListener('jenny:data-changed', render);
```

Arriva solo mentre l'app è aperta: **rileggi sempre i dati all'apertura**.

### `jenny.discuss(text)`

Il modo in cui lo schermo porta l'utente da Jenny, sempre per un suo tocco: lo porta in chat
(quella del quaderno, se l'app è aperta da una bacheca) con *text* nel campo di scrittura.
Senza testo apre la chat e basta. La risposta arriva in chat, mai dentro l'app.

```js
button.addEventListener('click', () => jenny.discuss('Cosa posso cucinare con quello che ho in lista?'));
```

## La sandbox: tre cose che falliscono in silenzio

L'iframe ha solo `allow-scripts`. Tre cose **non danno errore**: l'app sembra finita e non fa
niente.

1. **Niente `<form>`.** L'invio è bloccato prima dell'evento `submit`: `preventDefault()` non
   serve a niente. Usa `<button type="button">` con un `click`, e Invio con un `keydown`:

   ```html
   <div id="add">
     <input id="what" placeholder="Cosa comprare">
     <button type="button" id="save" class="btn-primary">Aggiungi</button>
   </div>
   <script>
     const save = async () => { /* jenny.call(...) */ };
     document.getElementById('save').addEventListener('click', save);
     document.getElementById('what').addEventListener('keydown', (e) => { if (e.key === 'Enter') save(); });
   </script>
   ```
2. **Niente `alert()`, `confirm()`, `prompt()`.** Non fanno niente. Usa `<dialog>`.
3. **Niente `fetch('/api/apps/…')`.** Sempre `jenny.call()`: il gateway accetta solo GET
   semplici con il token giusto, che solo l'SDK sa costruire.

Il controllo (`bottega check`, e Jenny quando scrive un'app) cerca questi tre **nel testo** dei
file `.html` e `.js` di `app/`: anche la parola `<form>` dentro un commento fa bocciare l'app.

## Il tasto Indietro: `jenny.navigate` e `jenny.back`

L'app occupa tutto lo schermo e il tasto Indietro del telefono è l'unica uscita. Jenny non vede
cosa mostra la pagina, quindi **ogni cambio di schermata interno va dichiarato**, se no Indietro
chiude l'app intera (perdendo il dettaglio aperto, il modulo a metà).

```js
function openDetail(id) {
  jenny.navigate('#detail', { id });   // prima dichiari il livello…
  paintDetail(id);                      // …poi lo disegni
}
window.addEventListener('popstate', (e) => {   // Indietro (o jenny.back()) torna qui
  if (e.state && e.state.id) paintDetail(e.state.id);
  else paintList();
});
```

- Il primo argomento è solo un'etichetta; i dati vanno in `state`, che torna nel `popstate`.
- I tuoi tasti «←» chiamano `jenny.back()`, così fanno come il tasto del telefono.
- Un `<dialog>` aperto conta come un livello da sé: Indietro lo chiude prima. Per questo, finestre
  e conferme con `<dialog>`, non con un `<div>` sopra.

## Le pagine: `jenny.page`

Una schedina della bacheca apre l'app **sulla sua pagina**: l'`opens` del componente
([5](05-componenti.md)) arriva in `jenny.page` (e nell'indirizzo, come `?page=` e `#…`). Lo schermo
disegna quella pagina per prima; aperta dall'icona o dalla pagina App, `jenny.page` è `''` e si
parte dalla home.

```js
load().then(() => {
  if (jenny.page === 'lezione' && current()) renderUnit(current());   // la pagina chiesta…
  else render();                                                     // …o la home
});
```

- La pagina chiesta è il **primo livello**: Indietro da lì chiude l'app, come dalla home. Non
  chiamare `jenny.navigate` per lei.
- Un'app di una pagina sola con più sezioni dà un `id` a ogni sezione e ci scorre:
  `document.getElementById(jenny.page)?.scrollIntoView()` (così fanno «Come sto» e il Viaggio).
- Una pagina che lo schermo non conosce si ignora: si apre la home.

## Lo scorrimento laterale

L'utente può mettere l'app come una pagina della casa, e lì uno scorrimento a destra/sinistra
cambia pagina. Quindi:

- i tasti agiscono su `click`, mai su `pointerdown`/`touchstart`;
- un componente che **tu** trascini di lato (carosello fatto a mano, riga da far scorrere, mappa,
  area di disegno) dichiara `touch-action: pan-y` (o `none` se prende anche i trascinamenti
  verticali);
- `<input type="range">` e le righe con `overflow-x: auto` non vogliono niente (e un carosello con
  `scroll-snap` è una di queste: **non** mettergli `touch-action: pan-y`);
- `touch-action: none` sul `body` solo per un gioco a tutto schermo.

## Il Jenny Kit

`jenny-kit.css` dà all'app l'aspetto di Jenny e segue il tema scelto dall'utente (7 temi, chiari
e scuri). **Mai colori scritti a mano** (`#333`): usa le variabili.

| Gruppo | Variabili |
|---|---|
| Superfici | `--bg-solid` (pagina), `--bg` (barra), `--bg2` (card), `--bg3` (codice) |
| Testo | `--text`, `--text2` (secondario), `--text3` (tenue), `--heading` |
| Linee | `--border`, `--border2`, `--glass-border` |
| Riempimenti | `--glass`, `--glass-strong`, `--hover-bg` |
| Accento | `--accent`, `--accent-hover`, `--accent-subtle`, `--on-accent` (testo sopra l'accento) |
| Stati | `--green`, `--warning`, `--error`, e `--success-bg`, `--warning-bg`, `--error-bg` |

L'HTML semplice è già stilizzato senza classi: `h1`–`h3`, `p`, `button`, `input`, `select`,
`textarea`, `table`, `dialog`. Le uniche classi del Kit:

| Classe | Per |
|---|---|
| `.card` | un blocco di contenuto con bordo |
| `.list` / `.list-row` | righe toccabili: `<div class="list"><div class="list-row">Latte<small>2 l</small></div></div>` |
| `.badge`, `.badge-ok`, `.badge-warn`, `.badge-err` | una pastiglia di stato |
| `.stat` | un numero grande con l'etichetta: `<div class="stat"><b>38 %</b><small>umidità</small></div>` |
| `.btn-primary` | il tasto principale (un `<button>` semplice è quello neutro) |
| `.fab` | il tasto tondo in basso a destra |
| `.grid` | due colonne di card |
| `.empty` | il messaggio centrato quando non c'è niente |
| `.topbar` | una barra in alto **solo per icone d'azione** (cerca, filtra, aggiungi): mai il titolo |

### La casa: un'app con più pagine

Con `class="house"` sul `<body>` l'app prende dal tema anche la **forma**, non solo i colori:
l'SDK scrive il nome del tema su `<html data-house="…">` e il Kit dà a ognuno dei 7 temi il suo
carattere per i titoli, i suoi angoli, lo spessore dei bordi e l'ombra. È il vestito delle app
della bottega (Viaggio, Come sto, Deutsch). Le classi qui sotto valgono solo dentro `body.house`.

| Classe | Per |
|---|---|
| `.head` con `.eyebrow`, `h1`, `.sub` | la testa della pagina: una riga piccola di contesto, poi **quello che conta adesso** nel carattere del tema («Tra 12 giorni», «Guten Abend.»), poi una riga tenue. Mai il nome dell'app: lo mostra già la barra sopra |
| `.lab` | un'etichetta piccola in maiuscolo sopra un gruppo |
| `.sheet` (e `.bare`) | il blocco di contenuto della casa, al posto di `.card` |
| `.irow` (e `.off`) | una riga con l'icona davanti: `<div class="irow"><i class="ti ti-plane"></i><div><b>Volo per Lisbona</b><small>TP 843 · posto 14C</small></div><span class="at">07:40</span></div>`; in fondo `.at` (un'ora) o `.tag` (un'etichetta) |
| `.trio` | tre numeri in fila: `<div class="trio"><div><b>7,5</b><small>sonno</small></div>…</div>` |
| `.num`, `.display` | un numero nel carattere dei numeri del tema; un testo nel carattere dei titoli |
| `.cta` (e `.ghost`) | l'unico tasto largo della pagina |
| `.tabbar` | le pagine dell'app, ferme in basso: `<nav class="tabbar"><button class="on"><i class="ti ti-sun"></i>Oggi</button>…</nav>`; sul `<body>` va anche `has-tabbar`, così la pagina finisce sopra la barra |

Le regole della casa:

- **Le pagine stanno nella `.tabbar` in basso, da due a quattro. Mai una fila di passi o di
  linguette in cima**: la cima dice quello che conta adesso.
- Al massimo un `.cta` per pagina.
- Mentre l'utente è dentro una cosa sola (un giro di carte, un modulo) la barra si nasconde
  (`hidden`) e `has-tabbar` si toglie dal `<body>`. Con la tastiera aperta la nasconde il Kit.
- I pezzi tuoi si costruiscono con le variabili, così seguono il tema: `--font-display`,
  `--display-weight`, `--display-size`, `--display-track`, `--font-num`, `--num-weight`,
  `--sheet-radius`, `--btn-radius`, `--bw` (spessore del bordo), `--sheet-shadow`. Mai il nome di
  un carattere.
- Un'app che ha già classi sue chiamate `.sheet`, `.lab` o `.head` non mette `house`: usa le
  variabili e basta (così fa Note).
- La casa arriva con Jenny 21 (`minJenny: 21` nel pezzo): su una Jenny più vecchia le classi non
  ci sono.

**Icone**: Tabler, già caricate dal Kit: `<i class="ti ti-plant"></i>`.

**Grafici**: carica d3 e poi gli aiutanti del Kit; i colori seguono il tema.

```html
<script src="/html-mobile/assets/vendor/d3@7/d3.min.js"></script>
<script src="/html-mobile/assets/apps/jenny-charts.js"></script>
<script>
  JennyCharts.line(el, points);       // [{x: Date|number, y: number}]: un andamento
  JennyCharts.bars(el, items);        // [{label, value}]: un confronto
  JennyCharts.gauge(el, value, max);  // un livello (es. umidità)
</script>
```

## Foto

Lo schermo non può mostrare un'immagine presa da internet col suo indirizzo. Si fa così:

1. Jenny la salva nell'app con `download_file` e `app=<slug>`: finisce in `data/media/`
   (jpg, png, webp, gif, al massimo 8 MB) e lei ti dice il nome del file;
2. il record tiene quel **nome** (es. `"photo": "basilico-01.jpg"`);
3. lo schermo la mostra con `jenny.media(name)`:

```js
img.src = jenny.media(record.photo);
```

La stessa cartella alimenta il blocco `photos` delle schedine.

## La lingua

Tutto ciò che l'utente vede è nella sua lingua: etichette, tasti, segnaposto, stati vuoti,
errori, `<html lang>`. Per un'app pubblicata in più lingue, tieni i testi in una tabella per
lingua accanto allo schermo (`app/strings.js`) e scegli con `jenny.lang`:

```js
const STRINGS = { it: { add: 'Aggiungi' }, en: { add: 'Add' } };
const T = STRINGS[jenny.lang] || STRINGS.en;
```

Per un'app di quaderno con i set per lingua, la lingua scelta è quella del quaderno (vedi
[07-dati.md](07-dati.md)).

## Regole in breve

- mobile prima di tutto; la pagina occupa tutto lo schermo;
- ogni cambio di stato passa da una funzione dell'app (`jenny.call`);
- niente `<form>`, niente `alert`, niente `fetch` alle funzioni;
- ogni livello interno con `jenny.navigate`, ogni finestra con `<dialog>`;
- niente host esterni; colori solo dalle variabili;
- rileggi i dati all'apertura e su `jenny:data-changed`.

Avanti: [5. I componenti](05-componenti.md).
