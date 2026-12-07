"""Il nome di un quaderno, come lo vuole Jenny (``jenny/session/keys.py``).

È l'unico pezzo di Jenny, fuori dal formato, che la build raggiunge (``_links`` controlla
il nome del quaderno che un flusso crea). ``tests/test_format_sync.py`` lo confronta con
quello di Jenny quando ``JENNY_SRC`` c'è.
"""

from __future__ import annotations

import re

_PROJECT_NAME_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")


def is_valid_project_name(name: str) -> bool:
    """True se *name* puo' essere il nome di un progetto."""
    return bool(_PROJECT_NAME_RE.match(name)) and ".." not in name
