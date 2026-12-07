# 9. Provarla

Quattro gradini, dal più veloce al più vero: il controllo, il nocciolo, l'emulatore, la bottega.
Gli esempi in [esempi/](esempi/) sono passati da tutti, ma nel formato di prima (foto in
[foto/](foto/)): oggi si caricano rotti finché non si riscrivono nel formato 3.

## 1. Il controllo: `bottega check`

Dal repo `jenny-store`, su un pezzo del catalogo o su una cartella qualsiasi che abbia
`package.json`:

```bash
cd ~/Documents/GitHub/jenny-store
.venv/bin/python -m tools.bottega check jenny.lista-spesa
.venv/bin/python -m tools.bottega check jenny.come-sto
```

Per un'app controlla, con il codice di Jenny (`JENNY_SRC`, il clone di Jenny, ramo `main`):

- il pacchetto: solo i file ammessi, niente percorsi storti, i tetti di dimensione;
- `app.json` letto come lo legge Jenny quando scrive una bozza: ogni errore del manifest, della
  componenti, delle funzioni e dello stato (vedi [11-errori.md](11-errori.md));
- che un'app che tiene stato abbia i suoi componenti;
- che, se dichiara funzioni Python, ci sia `run.py`;
- che lo schermo non abbia `<form>`, `alert`/`confirm`/`prompt`, `fetch` diretto alle funzioni;
- che il codice chiami solo host dichiarati in `hosts` del `package.json`;
- niente indirizzi e-mail o numeri di telefono nei file.

`ok` vuol dire che Jenny la caricherebbe. **Non** fa girare le funzioni, né lo schermo: per le
funzioni c'è il nocciolo (gradino 2), per lo schermo il telefono.

## 2. Nel nocciolo, con pytest

Le funzioni di un'app si provano sul Mac **dentro il runtime vero di Jenny**, dalla stessa porta
che usa lei: rifiuti, scritture, stato, guida, `wants`, momenti e arrivi, con l'orologio che
sposti tu. È il gradino che conta per un'app che conduce un quaderno. Come si fa, e le trappole:
[15. Provarla nel nocciolo](15-provarla-nel-nocciolo.md).

## 3. Sull'emulatore, copiando la cartella

Il modo più veloce per vedere lo schermo, le schedine e Jenny che la usa. **Solo su jenny_s22**, e
controllando prima che sia lui (il seriale non basta):

```bash
adb -s emulator-5554 emu avd name          # deve dire jenny_s22
export ANDROID_SERIAL=emulator-5554
```

Serve una build **debug** di Jenny (il ramo `main`): `run-as` funziona solo lì.

**Copiare l'app** (qui `lista-spesa`, dal payload di un pezzo):

```bash
P=docs/jenny-app/esempi/esempio.lista-spesa/payload
tar -C $P -cf /tmp/app.tar . && adb push /tmp/app.tar /data/local/tmp/app.tar
adb shell "run-as com.flagdizero.jenny sh -c 'mkdir -p files/workspace/apps/lista-spesa && tar -xf /data/local/tmp/app.tar -C files/workspace/apps/lista-spesa'"
adb shell rm /data/local/tmp/app.tar
```

La cartella si chiama come lo slug. Jenny la vede **al turno dopo** (nessun riavvio); la pagina
App alla prossima volta che rilegge l'elenco.

**Aggiornare** è la stessa copia. Per ripartire da zero:
`adb shell run-as com.flagdizero.jenny rm -rf files/workspace/apps/lista-spesa`.

**Guardare i dati:**

```bash
adb shell run-as com.flagdizero.jenny cat files/workspace/apps/lista-spesa/data/items.jsonl
adb shell run-as com.flagdizero.jenny find files/workspace/wikis/Vocaboli/apps -type f   # app di quaderno
```

**Aprirla e posarla dalla casa, senza toccare lo schermo.** Il WebView della build debug risponde a
Chrome DevTools: si inoltra la porta e si esegue JavaScript nella casa vera.

```bash
PID=$(adb shell pidof com.flagdizero.jenny | tr -d '\r')
adb forward tcp:9433 localabstract:webview_devtools_remote_$PID
curl -s http://127.0.0.1:9433/json          # l'indirizzo websocket della pagina
```

Poi `Runtime.evaluate` (con `awaitPromise: true`) di espressioni come:

```js
// rileggi l'elenco delle app e apri lo schermo
const a = mobileApp.appsActions(); await a.source.loadJennyApps(); await a.openApp('lista-spesa');
// un quaderno nuovo e l'app sulla sua bacheca
const { rpc } = await import('./assets/shared/rpc-client.js');
await rpc.createProject('Casa', 'Le cose di casa.');
await rpc.board('card.add', 'Casa', { app: { slug: 'lista-spesa' } });
// la bacheca del quaderno
await mobileApp.openNotebook('Casa'); await mobileApp.openBoard({ fit: true });
// un'app di quaderno, aperta dal suo quaderno
await mobileApp.appsActions().openApp('vocaboli', { notebook: 'Vocaboli' });
```

Dentro lo schermo dell'app (un iframe di un'altra origine) si scrive con tocchi veri:
`adb shell input tap X Y`, `adb shell input text "latte"`, `adb shell input keyevent KEYCODE_ENTER`.
La foto: `adb exec-out screencap -p > foto.png`.

**Far girare le funzioni che girano da sole.** Girano:

- ogni `every` minuti, al passaggio dell'orologio dei quaderni (ogni quarto d'ora);
- un attimo dopo ogni scrittura dell'app (da Jenny, dallo schermo o dal quaderno), se ascoltano
  `write`;
- alla fine di ogni turno dell'utente nel quaderno, se ascoltano `turn`;
- quando l'app è posata su un quaderno, se ascoltano `start`.

Quindi il modo più semplice è scrivere: un tocco nello schermo, o una richiesta a Jenny. Oppure
chiedile `app action=run` sull'app. Lo stato compare in `data/readings.jsonl`.

**Jenny che la usa.** Nella chat del quaderno dove l'app è posata (o in quella personale, per
un'app `general`), scrivi una richiesta che le serve: «aggiungi le uova alla lista della spesa».
Sull'emulatore il modello è `muse-spark-1.3-contributor`. Controlla poi i dati: la risposta di
Jenny da sola non prova niente.

**Dove leggere gli errori.**

- Un manifest rotto: la pagina App mostra l'app come rotta, con il messaggio.
- Una funzione che gira da sola: `data/state.json` dell'app ha l'ultimo errore (`lastError`).
- Un momento o un arrivo che non risponde: dopo due nuovi tentativi Jenny lo dice in chat.
- Il resto: `adb logcat -d | grep -i python.stderr` (Python di Jenny scrive lì).

Le foto degli esempi provati così: [foto/](foto/).

## 4. Attraverso la bottega

La prova completa del pacchetto: lo stesso percorso di un utente (vetrina, «Installa» o «Prendi in un
quaderno», dati di partenza, scelta della lingua). Si fa con il server della bottega in Docker sul
Mac e la **chiave di prova**, che solo le build debug accettano.

1. Il container sul Mac: `docker compose up -d` in `jenny-store` (con `.env` da `.env.example`).
2. Il pezzo dentro `catalog/` (una prova: poi si toglie), `check`, `sign --key test`,
   `publish --url http://127.0.0.1:8201` (con il token del container in `server/secrets/admin_token`).
3. jenny_s22 puntato al Mac: in `files/workspace/config.json`
   `"shop": {"url": "http://10.0.2.2:8200/v1/"}` e `"security": {"ssrfWhitelist": ["10.0.2.2/32"]}`;
   svuota la copia della bottega (`rm -rf files/shop-cache`) se prima puntava a un altro server.
4. Dalla casa: Bottega → il pezzo → Installa (o «Inizia» per un pezzo di quaderno; un'app che
   conduce nasce sempre in un quaderno nuovo, e lì gira subito la sua funzione `start`).
5. Alla fine riporta la config com'era (`shop.url` vuoto, via `10.0.2.2/32`) e svuota di nuovo
   `files/shop-cache`.

Il Titan si tocca **solo col sì** del proprietario, e con build di release.

Avanti: [10. Pubblicarla](10-pubblicarla.md).
