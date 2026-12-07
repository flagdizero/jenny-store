"""La copia del formato ``.jenny`` che vive qui, e come si riallinea a Jenny.

La build deve poterla rifare chiunque abbia questo repo, anche senza il codice di
Jenny accanto: la verifica pubblica (``bottega verify``, sulla CI di GitHub) ricostruisce
ogni pacchetto e confronta l'impronta con l'indice firmato. Per questo il formato
(``jenny/store/package.py`` di Jenny) sta anche qui, in ``tools/bottega/jenny_format.py``,
generato da quel file con un solo cambio: l'unico import di Jenny che la build tocca
(``is_valid_project_name``) punta a ``tools/bottega/jenny_keys.py``.

``python -m tools.bottega sync-format`` riscrive la copia da ``JENNY_SRC``;
``tests/test_format_sync.py`` diventa rosso quando le due non sono più uguali.
"""

from __future__ import annotations

from pathlib import Path

HERE = Path(__file__).resolve().parent
COPY = HERE / "jenny_format.py"
SOURCE_REL = "jenny/store/package.py"

HEADER = (
    "# GENERATED from Jenny's jenny/store/package.py by `python -m tools.bottega sync-format`:\n"
    "# do not edit by hand. See tools/bottega/format_sync.py.\n"
)
# (in Jenny, qui) — gli import di Jenny che la build raggiunge.
REWRITES = (
    ("from jenny.session.keys import is_valid_project_name",
     "from tools.bottega.jenny_keys import is_valid_project_name"),
)


def render(source: str) -> str:
    """Il testo della copia, dal testo di Jenny."""
    for old, new in REWRITES:
        if old not in source:
            raise SystemExit(f"{SOURCE_REL} no longer says {old!r}: update format_sync.REWRITES")
        source = source.replace(old, new)
    return HEADER + source


def sync(jenny_src: Path) -> bool:
    """Riscrive la copia; ``True`` se è cambiata."""
    text = render((jenny_src / SOURCE_REL).read_text(encoding="utf-8"))
    if COPY.is_file() and COPY.read_text(encoding="utf-8") == text:
        return False
    COPY.write_text(text, encoding="utf-8")
    return True
