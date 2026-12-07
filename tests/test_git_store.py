"""La bottega servita da git: firmare scrive ``site/v1/``, ``verify`` lo controlla.

Ogni prova è un repo vero in una cartella temporanea, con una chiave usa-e-getta
(``ci-test``, la passphrase da ``BOTTEGA_PASSPHRASE``, la privata nella ``HOME`` finta) e
un solo pezzo nel catalogo: firma, commit, verifica, come la CI.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tools.bottega import jenny

REPO = Path(__file__).resolve().parents[1]
PIECE = "jenny.note"
KEY = "ci-test"


def _jenny_src_or_skip() -> None:
    try:
        jenny.src()
    except SystemExit:
        pytest.skip("sign runs check, which needs JENNY_SRC")


def _env(home: Path) -> dict[str, str]:
    env = dict(os.environ, HOME=str(home), BOTTEGA_PASSPHRASE="a passphrase for the bench",
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t", JENNY_SRC=str(jenny.src()))
    env.pop("GIT_DIR", None)
    return env


def _run(repo: Path, env: dict[str, str], *args: str, ok: bool = True) -> subprocess.CompletedProcess:
    out = subprocess.run([sys.executable, "-m", "tools.bottega", *args], cwd=repo, env=env,
                         capture_output=True, text=True, check=False)
    if ok and out.returncode != 0:
        raise AssertionError(f"bottega {' '.join(args)}:\n{out.stdout}\n{out.stderr}")
    return out


def _git(repo: Path, env: dict[str, str], *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, env=env, capture_output=True, text=True,
                          check=True).stdout.strip()


@pytest.fixture
def shop(tmp_path: Path):
    """Un repo della bottega con un pezzo, la chiave ``ci-test`` e un primo commit."""
    _jenny_src_or_skip()
    repo, home = tmp_path / "repo", tmp_path / "home"
    home.mkdir()
    shutil.copytree(REPO / "tools", repo / "tools",
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(REPO / "catalog" / PIECE, repo / "catalog" / PIECE)
    (repo / "keys").mkdir()
    env = _env(home)
    _run(repo, env, "keygen", KEY)
    _git(repo, env, "init", "-q", "-b", "main")
    _git(repo, env, "add", ".")
    _git(repo, env, "commit", "-q", "-m", "start")
    return repo, env


def _publish(repo: Path, env: dict[str, str], message: str) -> str:
    _run(repo, env, "sign", "--key", KEY)
    _git(repo, env, "add", "site", "state")
    _git(repo, env, "commit", "-q", "-m", message)
    return _git(repo, env, "rev-parse", "HEAD")


def _bump(repo: Path, env: dict[str, str]) -> None:
    """Una versione nuova del pezzo, committata."""
    meta_path = repo / "catalog" / PIECE / "package.json"
    meta = json.loads(meta_path.read_text())
    major, minor = meta["version"].split(".")
    meta["version"] = f"{major}.{int(minor) + 1}"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2))
    _git(repo, env, "commit", "-qam", "bump")


def test_a_signed_shop_verifies_from_its_code(shop) -> None:
    repo, env = shop
    first = _git(repo, env, "rev-parse", "HEAD")
    _publish(repo, env, "publish 1")
    index = json.loads((repo / "site/v1/index.json").read_text())
    (entry,) = index["packages"]
    assert entry["source"] == {"repo": "https://github.com/flagdizero/jenny-store",
                               "commit": first, "path": f"catalog/{PIECE}"}
    out = _run(repo, env, "verify")
    assert "same bytes" in out.stdout and "Published." in out.stdout


def test_a_version_keeps_the_commit_it_first_came_from(shop) -> None:
    repo, env = shop
    first = _git(repo, env, "rev-parse", "HEAD")
    base = _publish(repo, env, "publish 1")
    (repo / "README.md").write_text("unrelated change\n")
    _git(repo, env, "add", "README.md")
    _git(repo, env, "commit", "-qm", "readme")
    _publish(repo, env, "publish 2")
    (entry,) = json.loads((repo / "site/v1/index.json").read_text())["packages"]
    assert entry["source"]["commit"] == first
    _run(repo, env, "verify", "--base", base)


def test_signing_refuses_uncommitted_code(shop) -> None:
    repo, env = shop
    (repo / "catalog" / PIECE / "payload" / "SKILL.md").write_text("changed\n")
    out = _run(repo, env, "sign", "--key", KEY, ok=False)
    assert out.returncode != 0 and "commit these first" in out.stderr
    assert not (repo / "site").exists()


def test_a_package_that_is_not_its_code_fails(shop) -> None:
    repo, env = shop
    _publish(repo, env, "publish 1")
    package = next((repo / "site/v1/p" / PIECE).glob("*.jenny"))
    package.write_bytes(package.read_bytes() + b"\0")
    out = _run(repo, env, "verify", ok=False)
    assert out.returncode == 1 and "is not the file the index describes" in out.stdout


def test_a_commit_that_builds_something_else_fails(shop) -> None:
    """Una voce che cita un commit il cui codice dà un altro pacchetto non passa."""
    from tools.bottega.verify import Result, _sources

    repo, env = shop
    _publish(repo, env, "publish 1")
    (entry,) = json.loads((repo / "site/v1/index.json").read_text())["packages"]
    target = next(p for p in sorted((repo / "catalog" / PIECE / "payload").rglob("*"))
                  if p.is_file())
    target.write_bytes(target.read_bytes() + b"\nsomething else\n")
    _git(repo, env, "commit", "-qam", "other code, same version")
    other = _git(repo, env, "rev-parse", "HEAD")
    result = Result()
    _sources(repo, {"packages": [{**entry, "source": {**entry["source"], "commit": other}}]},
             result)
    assert result.rows[0][3] == "DIFFERENT" and "sha256" in result.problems[0]
    result = Result()
    _sources(repo, {"packages": [{**entry, "source": {**entry["source"], "commit": "f" * 40}}]},
             result)
    assert result.rows[0][3] == "commit not found"


def test_a_published_file_never_changes_or_goes(shop) -> None:
    repo, env = shop
    base = _publish(repo, env, "publish 1")
    package = next((repo / "site/v1/p" / PIECE).glob("*.jenny"))
    package.unlink()
    _git(repo, env, "commit", "-qam", "drop a package")
    out = _run(repo, env, "verify", "--base", base, ok=False)
    assert "is gone" in out.stdout


def test_the_serial_must_rise(shop) -> None:
    repo, env = shop
    _publish(repo, env, "publish 1")
    _bump(repo, env)
    base = _publish(repo, env, "publish 2")
    # Rimettere l'indice 1 (firmato, valido) sopra il 2 è il trucco che il serial ferma.
    old = _git(repo, env, "rev-parse", "HEAD~2")
    for name in ("index.json", "index.json.sig"):
        data = subprocess.run(["git", "show", f"{old}:site/v1/{name}"], cwd=repo, env=env,
                              capture_output=True, check=True).stdout
        (repo / "site/v1" / name).write_bytes(data)
    _git(repo, env, "commit", "-qam", "roll back the index")
    out = _run(repo, env, "verify", "--base", base, ok=False)
    assert "is not above" in out.stdout


def test_the_test_key_never_publishes(shop, tmp_path: Path) -> None:
    from tools.bottega.verify import verify

    repo, env = shop
    _publish(repo, env, "publish 1")
    index = json.loads((repo / "site/v1/index.json").read_text())
    index["key"] = "test"
    (repo / "site/v1/index.json").write_text(json.dumps(index))
    result = verify(repo, repo / "site/v1")
    assert any("test key" in p for p in result.problems)
