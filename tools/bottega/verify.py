"""``bottega verify``: la vetrina (``site/v1/``) è esattamente il codice che dice di essere.

La lancia la CI di GitHub prima di ogni pubblicazione, e la può lanciare chiunque con un
clone del repo. Controlla, nell'ordine:

1. **la firma**: ``index.json.sig`` verifica i byte esatti di ``index.json`` con la
   chiave pubblica che l'indice nomina (``keys/<nome>.pub.pem``, le stesse scritte
   nell'APK); la chiave ``test`` non vale mai qui;
2. **i file**: ogni pacchetto, copertina e icona che l'indice cita c'è in ``site/v1/``,
   con la dimensione e l'impronta che l'indice dice;
3. **il codice**: ogni pezzo dice da quale commit e cartella viene (``source``); il
   commit sta nella storia di questo repo, e rifacendo la build **con il repo di quel
   commit** (formato e CLI compresi) esce la stessa voce dell'indice, byte per byte;
4. **niente si riscrive** (con ``--base``, il commit pubblicato prima): un file che
   c'era in ``site/v1/`` c'è ancora, uguale; il ``serial`` dell'indice è salito.

Il server che c'era prima faceva i controlli 2 e 4 a ogni caricamento; qui li fa la CI,
in pubblico, e in più il 3.
"""

from __future__ import annotations

import hashlib
import json
import subprocess  # noqa: S404 — il python di adesso, sulla CLI del commit
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tools.bottega import git, keys

INDEX_FILES = ("index.json", "index.json.sig")


@dataclass
class Result:
    problems: list[str] = field(default_factory=list)
    rows: list[tuple[str, str, str, str]] = field(default_factory=list)  # id, versione, commit, esito
    serial: int | None = None


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _signature(repo: Path, site: Path, index: dict[str, Any], raw: bytes, *,
               allow_test: bool) -> list[str]:
    name = index.get("key")
    if not isinstance(name, str) or not name.replace("-", "").isalnum():
        return [f"index.json names no usable key: {name!r}"]
    if name == keys.TEST_KEY and not allow_test:
        return ["index.json is signed with the test key, which phones refuse"]
    public = keys.public_path(repo, name)
    if not public.is_file():
        return [f"index.json is signed with {name}, but {public.relative_to(repo)} is missing"]
    signature = (site / "index.json.sig").read_bytes()
    if not keys.verify(keys.load_public(public), raw, signature):
        return [f"index.json.sig does not verify with {public.relative_to(repo)}"]
    return []


def _files(site: Path, index: dict[str, Any]) -> list[str]:
    problems = []
    for p in index.get("packages", []):
        refs = [{"url": p.get("url"), "size": p.get("size"), "sha256": p.get("sha256")}]
        refs += [r for r in (p.get("cover"), p.get("icon")) if r]
        for ref in refs:
            path = site / str(ref["url"])
            if not path.is_file():
                problems.append(f"{p.get('id')}: {ref['url']} is not in site/v1/")
                continue
            data = path.read_bytes()
            if len(data) != ref["size"] or _sha(data) != ref["sha256"]:
                problems.append(f"{p.get('id')}: {ref['url']} is not the file the index describes")
    return problems


def _rebuilt(repo: Path, commit: str) -> dict[tuple[str, str], dict[str, Any]]:
    """Le voci dell'indice che il repo a *commit* costruisce, per (cartella, id)."""
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp)
        git.export(repo, commit, tree)
        out = subprocess.run([sys.executable, "-m", "tools.bottega", "entries"], cwd=tree,  # noqa: S603
                             capture_output=True, text=True, check=False)
        if out.returncode != 0:
            raise SystemExit(f"the build at {commit[:12]} failed:\n{out.stderr.strip()[-2000:]}")
        return {(e["path"], e["entry"]["id"]): e["entry"] for e in json.loads(out.stdout)}


def _sources(repo: Path, index: dict[str, Any], result: Result) -> None:
    by_commit: dict[str, list[dict[str, Any]]] = {}
    for p in index.get("packages", []):
        source = p.get("source")
        if not isinstance(source, dict) or not isinstance(source.get("commit"), str):
            result.problems.append(f"{p.get('id')}: the index does not say which code it comes from")
            result.rows.append((p.get("id", "?"), p.get("version", "?"), "—", "no source"))
            continue
        by_commit.setdefault(source["commit"], []).append(p)
    for commit, packages in sorted(by_commit.items()):
        if not git.is_ancestor(repo, commit):
            for p in packages:
                result.problems.append(f"{p['id']}: commit {commit[:12]} is not in this repo's history")
                result.rows.append((p["id"], p["version"], commit[:12], "commit not found"))
            continue
        rebuilt = _rebuilt(repo, commit)
        for p in packages:
            want = {k: v for k, v in p.items() if k != "source"}
            got = rebuilt.get((p["source"].get("path"), p["id"]))
            if got is None:
                result.problems.append(f"{p['id']}: {p['source'].get('path')} at {commit[:12]} "
                                       "builds no such piece")
                verdict = "not in the code"
            elif got != want:
                diff = sorted(k for k in set(got) | set(want) if got.get(k) != want.get(k))
                result.problems.append(f"{p['id']} {p['version']}: the code at {commit[:12]} "
                                       f"builds something else ({', '.join(diff)})")
                verdict = "DIFFERENT"
            else:
                verdict = "same bytes"
            result.rows.append((p["id"], p["version"], commit[:12], verdict))


def _append_only(repo: Path, site: Path, base: str, index: dict[str, Any], raw: bytes) -> list[str]:
    rel = site.resolve().relative_to(repo.resolve()).as_posix()
    problems = []
    for path in git.files_at(repo, base, rel):
        name = path.removeprefix(rel + "/")
        if name in INDEX_FILES:
            continue
        before = git.blob(repo, base, path)
        now = repo / path
        if not now.is_file():
            problems.append(f"{name} was published and is gone: published files are never removed")
        elif before is not None and now.read_bytes() != before:
            problems.append(f"{name} was published with other bytes: raise the version instead")
    before_index = git.blob(repo, base, f"{rel}/index.json")
    if before_index is not None and before_index != raw:
        old = json.loads(before_index).get("serial", 0)
        if not isinstance(index.get("serial"), int) or index["serial"] <= old:
            problems.append(f"serial {index.get('serial')} is not above the one published "
                            f"before ({old}): phones would refuse it")
    return problems


def verify(repo: Path, site: Path, *, base: str | None = None,
           allow_test: bool = False) -> Result:
    result = Result()
    raw = (site / "index.json").read_bytes()
    index = json.loads(raw)
    result.serial = index.get("serial")
    result.problems += _signature(repo, site, index, raw, allow_test=allow_test)
    result.problems += _files(site, index)
    _sources(repo, index, result)
    if base and set(base) != {"0"}:  # il primo push di un ramo: GitHub dà 000…0
        result.problems += _append_only(repo, site, base, index, raw)
    return result


def summary(result: Result) -> str:
    """Il riassunto in Markdown, per ``$GITHUB_STEP_SUMMARY``."""
    lines = [f"## Shop index {result.serial}", "",
             "| piece | version | code (commit) | rebuilt from the code |",
             "|---|---|---|---|"]
    for pid, version, commit, verdict in result.rows:
        lines.append(f"| `{pid}` | {version} | `{commit}` | {verdict} |")
    lines.append("")
    if result.problems:
        lines += ["**Not published:**", ""] + [f"- {p}" for p in result.problems]
    else:
        lines.append("Every piece is the code it says it is. Published.")
    return "\n".join(lines) + "\n"
