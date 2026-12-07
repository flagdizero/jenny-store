"""``python -m tools.bottega <comando>``: la CLI della bottega, sul Mac.

- ``keygen <nome>``: una coppia di chiavi (``test`` resta in chiaro nel repo);
- ``new <id> --kind app|skill [--from <cartella>] [--seed c] [--part-of <id>]
  [--notebook]``: lo scheletro di un pezzo, già valido (``new.py``);
- ``check [id…]``: i controlli di ``check.py`` su uno, alcuni o tutti i pezzi;
- ``build``: ``dist/v1/p/<id>/<versione>.jenny`` e ``dist/v1/c/<sha>.<ext>`` (copertine e icone);
- ``sign --key <nome>``: build, controllo delle versioni già pubblicate, indice e firma,
  registro in ``state/published-<nome>.json``. Con la chiave vera scrive la vetrina,
  ``site/v1/``, e ogni pezzo dice da quale commit viene: va lanciato su un albero
  committato, poi si committa e si fa push, e la CI di GitHub verifica e pubblica. Con
  ``test`` scrive ``dist/v1/``, per le prove sul container del Mac;
- ``verify [--base <commit>]``: la vetrina è il codice che dice di essere (``verify.py``);
- ``publish --url <server> [--trial]``: carica su un server della bottega (``publish.py``):
  ``site/v1/``, o ``dist/v1/`` con ``--trial``;
- ``retire <id> --key <nome> --reason <testo> [--security]``: lo toglie dalla vetrina al prossimo ``sign``;
- ``entries``: le voci dell'indice che il codice di adesso costruisce, in JSON (la usa ``verify``);
- ``sync-format``: riallinea la copia del formato a ``JENNY_SRC`` (``format_sync.py``).
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CATALOG = REPO / "catalog"
DIST = REPO / "dist" / "v1"
SITE = REPO / "site" / "v1"


def _cmd_keygen(args: argparse.Namespace) -> int:
    from tools.bottega import keys

    priv, pub = keys.generate(REPO, args.name)
    print(f"private: {priv}\npublic:  {pub}")
    if args.name != keys.TEST_KEY:
        print("Keep a copy of the private key offline (password manager or a USB key).")
    return 0


def _selected(ids: list[str]) -> list[Path]:
    from tools.bottega.build import pieces

    all_pieces = pieces(CATALOG)
    if not ids:
        return all_pieces
    by_name = {p.name: p for p in all_pieces}
    out = []
    for i in ids:
        # Un id del catalogo, o la cartella di un pezzo fuori dal catalogo (gli esempi della
        # guida, una bozza): si controlla uguale, e non si firma mai da lì.
        folder = Path(i)
        if i in by_name:
            out.append(by_name[i])
        elif (folder / "package.json").is_file():
            out.append(folder.resolve())
        else:
            raise SystemExit(f"no such piece: {i}")
    return out


def _cmd_new(args: argparse.Namespace) -> int:
    from tools.bottega.new import create

    folder = create(CATALOG, args.id, args.kind, source=args.source, seeds=tuple(args.seed),
                    part_of=args.part_of, notebook=args.notebook)
    print(f"created {folder.relative_to(REPO)}: fill package.json and the payload, then "
          f"`check {args.id}`")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    from tools.bottega.check import check

    failed = 0
    for folder in _selected(args.ids):
        report, _ = check(folder)
        mark = "FAIL" if report.errors else "ok  "
        print(f"{mark} {report.id}")
        for line in report.errors:
            print(f"     error: {line}")
        for line in report.warnings:
            print(f"     warn:  {line}")
        failed += bool(report.errors)
    return 1 if failed else 0


def _write_dist(pieces, out: Path = DIST) -> None:
    """Pacchetti e immagini in *out*. Un file che c'è già non si riscrive mai con altri byte."""
    from tools.bottega.index import cover_name, icon_name

    files: dict[Path, bytes] = {}
    for b in pieces:
        files[out / "p" / b.id / f"{b.version}.jenny"] = b.data
        for image in (cover_name(b), icon_name(b)):
            if image is not None:
                files[out / image[0]] = image[1]
    clashes = [str(path) for path, data in files.items()
               if path.is_file() and path.read_bytes() != data]
    if clashes:
        raise SystemExit("already published with other bytes: " + ", ".join(clashes))
    for path, data in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def _build_checked():
    from tools.bottega.check import check

    out = []
    for folder in _selected([]):
        report, built = check(folder)
        if report.errors or built is None:
            raise SystemExit(f"{report.id}: " + "; ".join(report.errors))
        out.append(built)
    return out


def _cmd_build(_args: argparse.Namespace) -> int:
    pieces = _build_checked()
    _write_dist(pieces)
    for b in pieces:
        print(f"{b.id} {b.version} {len(b.data)} bytes {b.sha256[:12]}")
    return 0


def _cmd_sign(args: argparse.Namespace) -> int:
    from tools.bottega import git, keys
    from tools.bottega.index import (
        immutability_problems,
        load_state,
        make_index,
        record_sources,
        save_state,
    )

    trial = args.key == keys.TEST_KEY
    out = DIST if trial else SITE
    # Prima di chiedere la passphrase: il commit che l'indice citerà deve contenere tutto.
    commit = None if trial else git.clean_head(REPO, ("catalog", "tools"))
    pieces = _build_checked()
    state = load_state(REPO, args.key)
    problems = immutability_problems(state, pieces)
    if problems:
        raise SystemExit("\n".join(problems))
    if commit is not None:
        record_sources(state, pieces, commit=commit, repo=REPO)
    key = keys.load_private(REPO, args.key)
    serial = int(state["serial"]) + 1
    index = make_index(state, pieces, key=args.key, serial=serial)
    signature = keys.sign(key, index)
    public = keys.public_path(REPO, args.key)
    if not public.is_file() or not keys.verify(keys.load_public(public), index, signature):
        raise SystemExit(f"the signature does not verify with {public}")
    _write_dist(pieces, out)
    (out / "index.json").write_bytes(index)
    (out / "index.json.sig").write_bytes(signature)
    for b in pieces:
        state["versions"].setdefault(b.id, {})[b.version] = b.sha256
    state["serial"] = serial
    save_state(REPO, args.key, state)
    print(f"index {serial} signed with {args.key}: {len(pieces)} pieces in "
          f"{out.relative_to(REPO)}")
    if not trial:
        print("now: git add site state && git commit && git push — GitHub verifies and publishes")
    return 0


def _cmd_publish(args: argparse.Namespace) -> int:
    from tools.bottega.publish import publish

    return publish(DIST if args.trial else SITE, args.url)


def _cmd_verify(args: argparse.Namespace) -> int:
    from tools.bottega.verify import summary, verify

    result = verify(REPO, SITE, base=args.base)
    text = summary(result)
    if args.summary:
        with Path(args.summary).open("a", encoding="utf-8") as fh:
            fh.write(text)
    print(text)
    return 1 if result.problems else 0


def _cmd_entries(_args: argparse.Namespace) -> int:
    """Senza i controlli di ``check``: la verifica ricostruisce, non giudica."""
    import json

    from tools.bottega.build import build_all
    from tools.bottega.index import entry, source_path

    out = [{"path": source_path(b, REPO), "entry": entry(b)} for b in build_all(CATALOG)]
    print(json.dumps(out, ensure_ascii=False))
    return 0


def _cmd_sync_format(_args: argparse.Namespace) -> int:
    from tools.bottega import format_sync, jenny

    changed = format_sync.sync(jenny.src())
    print(f"{format_sync.COPY.name}: " + ("updated, run the tests" if changed else "already in step"))
    return 0


def _cmd_retire(args: argparse.Namespace) -> int:
    from tools.bottega.index import load_state, save_state

    state = load_state(REPO, args.key)
    state["retired"] = [r for r in state["retired"] if r.get("id") != args.id]
    upto = max(state["versions"].get(args.id, {"0": ""}), key=lambda v: tuple(
        int(x) for x in v.split(".")))
    state["retired"].append({"id": args.id, "upTo": upto, "security": args.security,
                             "reason": {"en": args.reason}})
    save_state(REPO, args.key, state)
    print(f"{args.id} retired up to {upto}: run sign and publish")
    return 0


def _cmd_clean(_args: argparse.Namespace) -> int:
    shutil.rmtree(REPO / "dist", ignore_errors=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bottega")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("keygen")
    p.add_argument("name")
    p.set_defaults(fn=_cmd_keygen)
    p = sub.add_parser("new")
    p.add_argument("id")
    p.add_argument("--kind", required=True, choices=["app", "skill"])
    p.add_argument("--from", dest="source", type=Path)
    p.add_argument("--seed", action="append", default=[],
                   help="a collection of data/ to ship as starting data (repeatable)")
    p.add_argument("--part-of", dest="part_of")
    p.add_argument("--notebook", action="store_true", help="an app that lives in notebooks")
    p.set_defaults(fn=_cmd_new)
    p = sub.add_parser("check")
    p.add_argument("ids", nargs="*")
    p.set_defaults(fn=_cmd_check)
    sub.add_parser("build").set_defaults(fn=_cmd_build)
    p = sub.add_parser("sign")
    p.add_argument("--key", required=True)
    p.set_defaults(fn=_cmd_sign)
    p = sub.add_parser("publish")
    p.add_argument("--url", required=True)
    p.add_argument("--trial", action="store_true", help="dist/v1 (signed with test), not site/v1")
    p.set_defaults(fn=_cmd_publish)
    p = sub.add_parser("verify")
    p.add_argument("--base", help="the commit published before: nothing it had may change")
    p.add_argument("--summary", help="append a Markdown summary here ($GITHUB_STEP_SUMMARY)")
    p.set_defaults(fn=_cmd_verify)
    sub.add_parser("entries").set_defaults(fn=_cmd_entries)
    sub.add_parser("sync-format").set_defaults(fn=_cmd_sync_format)
    p = sub.add_parser("retire")
    p.add_argument("id")
    p.add_argument("--reason", required=True)
    p.add_argument("--security", action="store_true")
    p.add_argument("--key", required=True)
    p.set_defaults(fn=_cmd_retire)
    sub.add_parser("clean").set_defaults(fn=_cmd_clean)
    args = parser.parse_args(argv)
    return int(args.fn(args) or 0)


if __name__ == "__main__":
    sys.exit(main())
