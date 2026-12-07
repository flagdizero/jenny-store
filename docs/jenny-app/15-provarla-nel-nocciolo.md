# 15. Provarla nel nocciolo

`bottega check` dice se l'app si carica. Non dice se **fa quel che deve**: se la tappa si chiude
quando deve, se la sera Jenny si sveglia solo quando manca il check-in, se un rifiuto dice cosa
fare. Per questo le app del catalogo hanno dei test **pytest** che le fanno girare dentro il
nocciolo vero di Jenny, dalle stesse porte che usano Jenny, lo schermo e lo scheduler. Niente
modello, niente telefono: un test gira in meno di un secondo.

I test stanno in `tests/` (`test_come_sto_app.py`, `test_viaggio_app.py`): parti da uno di
quelli.

```bash
cd ~/Documents/GitHub/jenny-store
.venv/bin/python -m pytest tests/test_come_sto_app.py -q
```

Il codice di Jenny lo prende `tools/bottega/jenny.py` dal checkout indicato da `JENNY_SRC` (di
default il clone di Jenny sul Mac, ramo `main`): `jenny_src.module("jenny.apps.executor")` è il modulo vero.
Un `async def test_…` gira da solo (`tests/conftest.py`).

## Il banco

```python
from tools.bottega import jenny as jenny_src

SRC = Path(__file__).resolve().parents[1] / "catalog/jenny.come-sto/payload"
NB = "come-sto"
APP = "come-sto"
TZ = "Europe/Rome"

executor = jenny_src.module("jenny.apps.executor")
functions = jenny_src.module("jenny.apps.functions")
tell = jenny_src.module("jenny.apps.tell")
voice = jenny_src.module("jenny.apps.voice")
wants = jenny_src.module("jenny.apps.wants")
place = jenny_src.module("jenny.board.place")
paths = jenny_src.module("jenny.config.paths")
helpers = jenny_src.module("jenny.utils.helpers")
manifest_mod = jenny_src.module("jenny.apps.manifest")


class _Bus:
    """Al posto del bus di Jenny: tiene i turni che l'app apre con `say`."""

    def __init__(self) -> None:
        self.sent: list = []

    async def publish_inbound(self, msg) -> None:
        self.sent.append(msg)


class _Clock:
    """L'orologio delle funzioni dell'app, spostabile."""

    def __init__(self) -> None:
        self.now = datetime(2027, 1, 10, 9, 0, tzinfo=ZoneInfo(TZ))

    def __call__(self) -> datetime:
        return self.now

    def set(self, text: str) -> None:
        self.now = datetime.fromisoformat(text).replace(tzinfo=ZoneInfo(TZ))


@pytest.fixture
def ws(tmp_path: Path, monkeypatch):
    try:
        before = paths.get_workspace_path()
    except RuntimeError:
        before = None
    workspace = tmp_path / "workspace"
    root = workspace / "wikis" / NB
    (root / "wiki").mkdir(parents=True)
    (root / "raw" / "journal").mkdir(parents=True)
    shutil.copytree(SRC, workspace / "apps" / APP, ignore=shutil.ignore_patterns("__pycache__"))
    helpers.sync_workspace_templates(workspace, silent=True)
    paths.set_workspace_dir(str(workspace))
    monkeypatch.setattr("jenny.board.cron_link.notebook_root",
                        lambda name: root if name == NB else None)
    monkeypatch.setattr("jenny.board.cron_link.user_timezone", lambda: TZ)
    clock = _Clock()
    monkeypatch.setattr(functions, "clock", clock)
    place.place_app(root, APP, workspace=workspace)
    bus = _Bus()
    voice.bind(bus=bus)
    wants.bind(None)
    try:
        yield workspace, bus, clock
    finally:
        voice.bind()
        if before is not None:
            paths.set_workspace_dir(str(before))
```

Un workspace finto con un quaderno (`wikis/<nome>/`), l'app copiata in `apps/`, posata sulla
bacheca del quaderno; il fuso dell'utente e l'orologio delle funzioni fissati.

## Le porte

| Chi | Nel test |
|---|---|
| Jenny (`use_app`) | `await executor.call_function(workspace, APP, fn, args, notebook=NB, by=executor.BY_JENNY)` → `["result"]` |
| un tasto dello schermo | la stessa senza `by` (vale `screen`) |
| una tappa scelta sul foglio del percorso | `go_to` con `by=executor.BY_NOTEBOOK` |
| la posa (`on: start`) | `await functions.started(workspace, APP, NB)` |
| la fine di un turno (`on: turn`) | `await functions.refresh(workspace, APP, force=True, notebook=NB, event="turn")` |
| un momento o un arrivo (`on: wake`/`arrive`) | `functions.call(…, unattended=True, event={"kind": "wake", "id": …})`, poi `functions.save(…)` (sotto) |

```python
async def _jenny(workspace, fn, **args):
    out = await executor.call_function(workspace, APP, fn, args, notebook=NB,
                                       by=executor.BY_JENNY)
    return out["result"]


async def _event(workspace, kind, event):
    """Un momento che scatta, o un arrivo: il nocciolo chiama la funzione che lo ascolta."""
    app = manifest_mod.find_app(workspace, APP)
    fn = next(f for f in app.manifest.functions if kind in (f.on or ()))
    outcome = await functions.call(workspace, app, fn, {}, notebook=NB, unattended=True,
                                   event={"kind": kind, **event})
    assert outcome.status == "ok", outcome.error
    await functions.save(workspace, app, outcome, notebook=NB)
    return outcome
```

`outcome.say` è la frase che aprirebbe il turno (già resa), `outcome.wants` l'elenco che l'app
aspetta.

E dove guardare:

| Cosa | Dove |
|---|---|
| la guida e le righe `tell`, come le legge Jenny | `"\n".join(tell.tell_lines(workspace, NB))` |
| quel che l'app aspetta | `wants.read(wants._home(workspace, app, NB))["wants"]` |
| i turni aperti con `say` | `bus.sent` (`.content` è il testo del turno) |
| i dati | `workspace / "wikis" / NB / "apps" / APP / "data" / "<collezione>.jsonl"` |
| un rifiuto | `call_function` alza un errore col testo `Refused: …` |

```python
async def test_the_first_step_closes_only_with_all_its_answers(ws) -> None:
    workspace, _bus, _clock = ws
    await _jenny(workspace, "where_are_we")
    assert "what brings them here" in _guide(workspace)
    out = await _jenny(workspace, "save", brings="I sleep badly", different="to rest")
    assert _card(workspace)["stage"] == "start"
    assert "evening check-in" in json.dumps(out)
```

(da `tests/test_come_sto_app.py`, dove `_guide` e `_card` leggono la guida e la scheda)

## Le trappole

Ognuna è costata un test rosso, o peggio uno verde per il motivo sbagliato.

- **I record hanno l'ora vera.** L'orologio finto muove `ctx.now` e `ctx.local`, ma il `ts` che
  Jenny dà a un record nuovo viene dall'orologio vero. Un'app che confronta i `ts` con adesso (le
  righe di oggi, una seduta cominciata dieci minuti fa) vede un'altra data. Se il test passa per
  quel conto, metti l'orologio finto sull'ora vera:
  `clock.now = datetime.now(ZoneInfo(TZ)).replace(hour=21, minute=30)`.
- **`wants.bind(None)`.** Lo scheduler è legato a livello di modulo: un test di prima (di Jenny o
  tuo) può averne lasciato legato uno col database già chiuso, e le attese dell'app ci
  scriverebbero dentro. Senza scheduler l'elenco di `wants` si salva e basta, nessun promemoria
  nasce: si prova l'elenco, non i job.
- **Senza scheduler niente mappa.** I posti di `wants` si cercano quando i promemoria si
  rimettono in pari, e senza scheduler questo non succede: `ctx.place(...)` dice `None`. Lega un
  geocoder finto (`places_book.bind(locate=…)`, slegato alla fine) e chiedi tu la ricerca con
  `await wants.look(workspace, APP, NB)`, come `tests/test_viaggio_app.py`.
- **Senza `voice.bind(bus=…)` nessun turno nasce**, e un test su `say` vede zero turni per il
  motivo sbagliato. Alla fine `voice.bind()` lo slega.
- **Senza `helpers.sync_workspace_templates`** i testi dei turni non si compongono: il turno di
  un `say` fallisce con un errore nel log, e `bus.sent` resta vuoto.
- **Posare non fa partire l'app.** `place.place_app` mette l'app sulla bacheca e basta: la sua
  funzione `start` la fai girare tu, con `functions.started`.
- **`write` arriva dopo.** Una funzione `"on": ["write"]` gira 1,5 secondi dopo la scrittura. Un
  test che scrive da un tasto e poi legge lo stato deve aspettarla:
  `await functions.settle(workspace, APP, NB)`.
- **Il campo `notebook`.** Le righe lette da una collezione del quaderno portano un campo
  `notebook` in più: chi riscrive un record per intero (`set`) lo toglie prima, come `_card` di
  «Come sto» ([7](07-dati.md)).
- **Il workspace è globale.** `paths.set_workspace_dir` vale per tutto il processo: rimetti
  quello di prima alla fine, o il test dopo lavora nel tuo.
- **`lib/` in un test.** Per leggere dal test le tabelle di `lib/`, caricalo con un nome suo
  (`importlib.util.spec_from_file_location("viaggio_lib", …)`, come `tests/test_viaggio_app.py`):
  due app che si chiamano entrambe `lib` nello stesso pytest si pestano i piedi.
- **`ctx.now` nel banco ha il fuso dell'orologio finto** (`+01:00`); sul telefono è UTC. Non
  confrontarlo come testo.

## Cosa provare

- ogni tappa che si chiude, e una che **non** si chiude con una risposta a metà;
- ogni `ctx.Refuse`: che arrivi, e che dica cosa fare;
- ogni `say`: quando c'è, e soprattutto quando **non** c'è (la sera con il check-in già fatto);
- `wants` dopo ogni passaggio: il momento giusto, quello di domani, l'elenco vuoto alla fine;
- che ogni frase di `says` sia usata dal codice e ogni funzione del manifest sia in `run.py`
  (i test del catalogo lo controllano leggendo i file).

Poi la prova sull'emulatore: [9. Provarla](09-provarla.md).
