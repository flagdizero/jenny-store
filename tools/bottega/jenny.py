"""Il codice di Jenny: il formato da qui, i controlli da un suo checkout.

Il formato ``.jenny`` è la copia in ``jenny_format.py`` (``format_sync.py`` dice
perché e come si riallinea): la build la rifà chiunque abbia questo repo. I controlli
in più di ``check`` (il manifest di un'app, il rilevatore d'italiano) importano Jenny
dal checkout indicato da ``JENNY_SRC`` (di default il worktree del ramo ``flows``,
l'unico che ha la bottega): servono a chi scrive un pezzo, non a chi lo verifica.
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

DEFAULT_SRC = Path.home() / "Documents/GitHub/jenny-android-ai-agent/.claude/worktrees/flows"


def src() -> Path:
    root = Path(os.environ.get("JENNY_SRC") or DEFAULT_SRC).expanduser().resolve()
    if not (root / "jenny" / "store" / "package.py").is_file():
        raise SystemExit(f"JENNY_SRC={root} is not a Jenny checkout with the store "
                         "(jenny/store/package.py missing)")
    return root


def _ensure_path() -> None:
    root = str(src())
    if root not in sys.path:
        sys.path.insert(0, root)


def package() -> ModuleType:
    return importlib.import_module("tools.bottega.jenny_format")


def english_check():
    """Il rilevatore d'italiano dei test di Jenny (``_looks_italian``), o ``None``."""
    path = src() / "tests" / "skills" / "test_prompt_markdown_is_english.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("_jenny_english", path)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, "_looks_italian", None)


def module(name: str) -> ModuleType:
    """Un modulo qualsiasi di Jenny (``jenny.apps.manifest``…)."""
    _ensure_path()
    return importlib.import_module(name)
