# jenny-store

The shop of [Jenny](https://github.com/flagdizero/jenny-android-ai-agent), the AI agent that
lives on your Android phone: the apps, skills and guided notebooks you can add from her shop.
**Every piece is free and its code is here**, in [`catalog/`](catalog/).

What Jenny downloads is [`site/v1/`](site/v1/), served by GitHub Pages at
`flagdizero.github.io/jenny-store`. Its `index.json` is signed, and for each piece it names the
commit and the folder it was built from. Before anything is published, GitHub rebuilds every piece from that commit and
checks it is the same file, byte for byte ([the workflow](.github/workflows/shop.yml)). Check it
yourself:

```bash
git clone https://github.com/flagdizero/jenny-store && cd jenny-store
pip install cryptography
python -m tools.bottega verify
```

---

La bottega di Jenny: i pezzi (app, skill, flussi), la CLI che li costruisce, li controlla e li
firma, e la vetrina che Jenny scarica. Ogni pezzo è gratis (dal 07/12/2026) e open source.

```
catalog/<id>/     un pezzo: package.json, payload/, listing/, bench/, e parts/<id>/ le sue parti
site/v1/          la vetrina: index.json firmato, p/<id>/<versione>.jenny, c/<sha>.<ext>
tools/bottega/    la CLI (python -m tools.bottega …), con la copia del formato .jenny
keys/             chiavi pubbliche; test.private.pem è la chiave di prova, in chiaro apposta
state/            published-<chiave>.json: versioni pubblicate, da quale commit, ultimo serial
server/           il server di prima, su hps: resta finché i telefoni di prova non leggono GitHub
```

**Per fare una Jenny App: [docs/jenny-app/README.md](docs/jenny-app/README.md).**
**Per caricare un pezzo nuovo o aggiornarne uno: [docs/caricare-un-pezzo.md](docs/caricare-un-pezzo.md).**
Il contratto col telefono è in [docs/api.md](docs/api.md); come la vetrina sta su GitHub, e il
passaggio dal server di hps, in [docs/github.md](docs/github.md).

## La CLI

```bash
python -m tools.bottega check                 # tutti i pezzi, o: check jenny.viaggio
python -m tools.bottega sign --key main-2026  # indice + firma in site/v1/, registro in state/
python -m tools.bottega verify                # la vetrina è il codice che dice di essere
```

`check` usa anche il codice di Jenny (il manifest di un'app, il rilevatore d'italiano): punta a
un checkout del ramo `flows` con `JENNY_SRC`. `build`, `sign` e `verify` no: il formato `.jenny`
è copiato in `tools/bottega/jenny_format.py` (`sync-format` lo riallinea).

Regole:
- **una versione non cambia mai i suoi byte**: si alza `version` in `package.json`;
- **un file pubblicato in `site/v1/` non cambia e non si cancella mai**: la CI lo controlla;
- `sign` si firma su codice committato: ogni pezzo dice da quale commit viene;
- ogni pezzo è **gratis**: `price` e `paid` non si scrivono;
- la chiave vera sta in `~/.jenny-store/<nome>.private.pem`, cifrata, con una copia offline.

## Licenza

[AGPL-3.0](LICENSE), come Jenny.
