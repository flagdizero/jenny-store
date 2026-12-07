# jenny-store — istruzioni per chi ci lavora (anche un agente)

Il repo della bottega di Jenny: i pezzi (`catalog/`), la CLI che li costruisce, controlla e firma
(`tools/bottega/`), la vetrina che Jenny scarica (`site/`, servita da GitHub Pages) e il server
di prima (`server/`, finché i telefoni di prova non leggono GitHub). **Pubblico** (open source,
AGPL-3.0): niente dati personali in nessun file. Ogni pezzo è gratis (dal 07/12/2026).

## Prima di fare un'app, una skill o un flusso

- **Una Jenny App**: leggi [docs/jenny-app/README.md](docs/jenny-app/README.md). Basta quella
  guida: non serve aprire il codice di Jenny. Esempi interi, provati sul telefono, in
  [docs/jenny-app/esempi/](docs/jenny-app/esempi/).
- **Caricare o aggiornare un pezzo**: [docs/caricare-un-pezzo.md](docs/caricare-un-pezzo.md).
- **La vetrina su GitHub, la verifica e il passaggio da hps**: [docs/github.md](docs/github.md).
  Il contratto col telefono: [docs/api.md](docs/api.md). Il server di prima:
  [docs/operations.md](docs/operations.md).

## Comandi

```bash
.venv/bin/python -m tools.bottega new jenny.<nome> --kind app|skill|flow   # scheletro
.venv/bin/python -m tools.bottega check [id|cartella …]                    # controlli di Jenny
.venv/bin/python -m tools.bottega verify                                  # la vetrina = il codice
.venv/bin/python -m pytest -q tests && .venv/bin/ruff check .              # prima di un commit
```

Il corso di tedesco ha il sorgente in `course-src/de-a1/` (un file per unità): i dati dell'app
(`catalog/jenny.corso-tedesco/payload/data/`) si rifanno con `python3 tools/build_course.py`, e
`tests/test_corso_build.py` fallisce se non sono rifatti. Fino al 07/12/2026 stavano nel repo di Jenny.

`check` usa il codice di Jenny da `JENNY_SRC` (default: il worktree `flows` del repo di Jenny).
`build`, `sign` e `verify` usano la copia del formato in `tools/bottega/jenny_format.py`.

## Regole

- Una versione pubblicata non cambia mai i suoi byte: si alza `version`. Un file in `site/v1/`
  non si tocca e non si cancella mai (lo scrive solo `sign`; la CI lo controlla).
- `tools/bottega/jenny_format.py` è generato: si riallinea con `sync-format`, mai a mano.
- `sign --key main-2026` chiede la passphrase: la lancia il proprietario, non un agente.
- Mai segreti nel repo: `server/secrets/`, `.env`, le chiavi private stanno fuori (`.gitignore`).
- Prove sul telefono solo su jenny_s22 (controlla `adb emu avd name`); il Titan solo col sì.
