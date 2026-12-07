"""Il poco di git che serve alla firma e alla verifica."""

from __future__ import annotations

import io
import subprocess  # noqa: S404 — solo git, con argomenti nostri
import tarfile
from pathlib import Path


def run(repo: Path, *args: str) -> str:
    out = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True,  # noqa: S603, S607
                         check=False)
    if out.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {out.stderr.strip()}")
    return out.stdout.strip()


def clean_head(repo: Path, paths: tuple[str, ...]) -> str:
    """Il commit di adesso, se *paths* non hanno modifiche fuori da un commit.

    Un pezzo firmato dice da quale commit viene: firmare con file non committati
    darebbe un commit che non contiene il codice del pacchetto.
    """
    dirty = run(repo, "status", "--porcelain", "--untracked-files=all", "--", *paths)
    if dirty:
        raise SystemExit("commit these first, the index says which commit each piece comes "
                         "from:\n" + dirty)
    return run(repo, "rev-parse", "HEAD")


def is_ancestor(repo: Path, commit: str, of: str = "HEAD") -> bool:
    out = subprocess.run(["git", "merge-base", "--is-ancestor", commit, of], cwd=repo,  # noqa: S603, S607
                         capture_output=True, check=False)
    return out.returncode == 0


def blob(repo: Path, ref: str, path: str) -> bytes | None:
    """I byte di *path* a *ref*, o ``None`` se lì non c'era."""
    out = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=repo, capture_output=True,  # noqa: S603, S607
                         check=False)
    return out.stdout if out.returncode == 0 else None


def files_at(repo: Path, ref: str, prefix: str) -> list[str]:
    listed = run(repo, "ls-tree", "-r", "--name-only", ref, "--", prefix)
    return [line for line in listed.splitlines() if line]


def export(repo: Path, commit: str, target: Path) -> None:
    """L'albero intero del repo a *commit*, in *target* (senza ``.git``)."""
    out = subprocess.run(["git", "archive", "--format=tar", commit], cwd=repo,  # noqa: S603, S607
                         capture_output=True, check=False)
    if out.returncode != 0:
        raise SystemExit(f"git archive {commit}: {out.stderr.decode(errors='replace').strip()}")
    with tarfile.open(fileobj=io.BytesIO(out.stdout)) as tar:
        tar.extractall(target, filter="data")
