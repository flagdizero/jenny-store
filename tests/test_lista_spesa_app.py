"""La lista della spesa nel nocciolo vero di Jenny: aggiungere senza doppioni, ricordare quel
che si compra (da lì vengono i suggerimenti dello schermo), svuotare i presi."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from tools.bottega import jenny as jenny_src

SRC = Path(__file__).resolve().parents[1] / "catalog/jenny.lista-spesa/payload"
APP = "lista-spesa"

executor = jenny_src.module("jenny.apps.executor")
paths = jenny_src.module("jenny.config.paths")
helpers = jenny_src.module("jenny.utils.helpers")


@pytest.fixture
def ws(tmp_path: Path):
    try:
        before = paths.get_workspace_path()
    except RuntimeError:
        before = None
    workspace = tmp_path / "workspace"
    shutil.copytree(SRC, workspace / "apps" / APP, ignore=shutil.ignore_patterns("__pycache__"))
    helpers.sync_workspace_templates(workspace, silent=True)
    paths.set_workspace_dir(str(workspace))
    try:
        yield workspace
    finally:
        if before is not None:
            paths.set_workspace_dir(str(before))


async def _call(workspace: Path, fn: str, by=None, **args):
    kwargs = {"by": by} if by else {}
    out = await executor.call_function(workspace, APP, fn, args, **kwargs)
    return out.get("result", out)


async def _jenny(workspace: Path, fn: str, **args):
    return await _call(workspace, fn, by=executor.BY_JENNY, **args)


async def _refused(workspace: Path, fn: str, **args) -> str:
    with pytest.raises(Exception) as exc:  # noqa: PT011 - il rifiuto arriva come errore dell'esecutore
        await _jenny(workspace, fn, **args)
    return str(exc.value)


async def _list(workspace: Path) -> list[dict]:
    return (await _jenny(workspace, "items.query"))["records"]


async def _known(workspace: Path) -> dict[str, int]:
    return {k["what"]: k["times"] for k in (await _jenny(workspace, "known.query"))["records"]}


async def test_adding_puts_it_on_the_list_and_remembers_it(ws) -> None:
    await _jenny(ws, "add", what="Pomodori", qty="1 kg")
    await _jenny(ws, "add", what="  latte  ")
    assert [(i["what"], i["qty"], i["done"]) for i in await _list(ws)] == [
        ("Pomodori", "1 kg", False), ("latte", "", False)]
    assert await _known(ws) == {"Pomodori": 1, "latte": 1}


async def test_the_same_thing_twice_is_refused_while_it_is_to_buy(ws) -> None:
    await _jenny(ws, "add", what="Caffè")
    refused = await _refused(ws, "add", what="caffe ")
    assert "already on the list" in refused or "già in lista" in refused
    assert len(await _list(ws)) == 1
    assert await _known(ws) == {"Caffè": 1}


async def test_a_bought_thing_goes_back_on_the_list_and_counts_again(ws) -> None:
    first = (await _jenny(ws, "add", what="Pane"))["record"]
    await _jenny(ws, "items.update", id=first["id"], done=True)
    await _jenny(ws, "add", what="pane", qty="2")
    items = await _list(ws)
    assert [(i["id"], i["qty"], i["done"]) for i in items] == [(first["id"], "2", False)]
    assert await _known(ws) == {"pane": 2}


async def test_clearing_takes_off_only_the_bought_and_the_memory_stays(ws) -> None:
    for what in ("Uova", "Limoni", "Pasta"):
        await _jenny(ws, "add", what=what)
    items = {i["what"]: i["id"] for i in await _list(ws)}
    await _call(ws, "items.update", id=items["Uova"], done=True)
    await _call(ws, "items.update", id=items["Limoni"], done=True)
    assert (await _call(ws, "clear_bought"))["cleared"] == 2
    assert [i["what"] for i in await _list(ws)] == ["Pasta"]
    assert await _known(ws) == {"Uova": 1, "Limoni": 1, "Pasta": 1}


async def test_an_empty_name_is_refused(ws) -> None:
    assert await _refused(ws, "add", what="   ")
    assert await _list(ws) == []
