"""Il server: la vetrina pubblica, tutta gratis, e l'amministrazione che non si lascia ingannare."""

from __future__ import annotations

import base64
import json
import shutil
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tools.bottega import keys
from tools.bottega.build import build_all
from tools.bottega.index import cover_name, icon_name, make_index

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "server"))

from store_server.app import create_admin_app, create_public_app  # noqa: E402
from store_server.config import Settings  # noqa: E402
from store_server.storage import Store  # noqa: E402

TOKEN = "t" * 40
STATE = {"serial": 0, "versions": {}, "retired": [], "featured": []}


@pytest.fixture(scope="module")
def pieces(tmp_path_factory):
    """Il catalogo vero piu' un pezzo fatto con `bottega new`, che si carica e non si mette
    sempre in vetrina."""
    from tools.bottega.new import create

    catalog = tmp_path_factory.mktemp("shop") / "catalog"
    shutil.copytree(REPO / "catalog", catalog)
    create(catalog, "jenny.gratis", "skill")
    return build_all(catalog)


@pytest.fixture
def env(tmp_path: Path):
    settings = Settings(data_dir=tmp_path / "data", keys_dir=REPO / "keys", accepted_keys=("test",),
                        admin_token=TOKEN, rate_per_minute=10_000)
    store = Store(settings.data_dir, settings.keys_dir, settings.accepted_keys)
    public = TestClient(create_public_app(store, settings))
    admin = TestClient(create_admin_app(store, settings),
                       headers={"Authorization": f"Bearer {TOKEN}"})
    return store, public, admin


def _upload(admin: TestClient, pieces, *, icons: bool = True) -> None:
    for b in pieces:
        assert admin.put(f"/admin/v1/p/{b.id}/{b.version}", content=b.data).status_code in (200, 201)
        for image in (cover_name(b), icon_name(b) if icons else None):
            if image is not None:
                name = image[0].removeprefix("c/")
                assert admin.put(f"/admin/v1/c/{name}", content=image[1]).status_code in (200, 201)


def _index(admin: TestClient, pieces, serial: int, *, key: str = "test", tamper: bool = False):
    body = make_index(STATE, pieces, key=key, serial=serial)
    signature = keys.sign(keys.load_private(REPO, "test"), body)
    if tamper:
        body = body.replace(b'"serial": ', b'"serial":  ', 1)
    payload = {"index": base64.b64encode(body).decode(), "signature": base64.b64encode(signature).decode()}
    return admin.put("/admin/v1/index", content=json.dumps(payload))


def test_a_published_shop_serves_index_signature_and_free_pieces(env, pieces) -> None:
    store, public, admin = env
    _upload(admin, pieces)
    assert _index(admin, pieces, 1).json() == {"ok": True, "serial": 1}
    index = public.get("/v1/index.json")
    assert index.status_code == 200 and index.headers["cache-control"] == "public, max-age=300"
    sig = public.get("/v1/index.json.sig").content
    assert keys.verify(keys.load_public(REPO / "keys" / "test.pub.pem"), index.content, sig)
    assert public.get("/v1/index.json", headers={"If-None-Match": index.headers["etag"]}).status_code == 304
    free = next(b for b in pieces if b.id == "jenny.gratis")
    got = public.get(f"/v1/p/{free.id}/{free.version}.jenny")
    assert got.status_code == 200 and got.content == free.data
    assert "immutable" in got.headers["cache-control"]
    assert store.stats()[0]["id"] == "jenny.gratis"


@pytest.mark.parametrize("pid", ["jenny.viaggio", "jenny.corso-tedesco", "jenny.come-sto",
                                 "jenny.conversazione"])
def test_every_listed_piece_is_free(env, pieces, pid) -> None:
    # Dal 07/12/2026 niente più 402: un pezzo in vetrina si scarica, e un vecchio telefono
    # che manda ancora la chiave del proprietario riceve lo stesso.
    _store, public, admin = env
    _upload(admin, pieces)
    _index(admin, pieces, 1)
    b = next(x for x in pieces if x.id == pid)
    for headers in ({}, {"X-Store-Owner": "o" * 40}):
        got = public.get(f"/v1/p/{pid}/{b.version}.jenny", headers=headers)
        assert got.status_code == 200 and got.content == b.data
        assert "immutable" in got.headers["cache-control"]


def test_a_file_never_listed_is_not_served(env, pieces) -> None:
    _store, public, admin = env
    _upload(admin, pieces)
    got = public.get("/v1/p/jenny.gratis/1.0.jenny")
    assert got.status_code == 404 and got.json()["error"] == "not_found"


def test_a_piece_out_of_the_shop_is_still_served(env, pieces) -> None:
    """Chi l'ha già preso lo riscarica dopo un ripristino, anche quando esce dalla vetrina."""
    _store, public, admin = env
    _upload(admin, pieces)
    _index(admin, pieces, 1)
    _index(admin, [b for b in pieces if b.id != "jenny.gratis"], 2)
    assert public.get("/v1/p/jenny.gratis/1.0.jenny").status_code == 200


def test_the_old_paid_register_still_says_what_was_listed(tmp_path) -> None:
    root = tmp_path / "data"
    root.mkdir()
    (root / "paid.json").write_text(json.dumps({"jenny.viaggio": True, "jenny.gratis": False}))
    store = Store(root, REPO / "keys", ("test",))
    assert store.is_listed("jenny.viaggio") and store.is_listed("jenny.gratis")
    assert not store.is_listed("jenny.mai")


def test_a_version_cannot_change_its_bytes(env, pieces) -> None:
    _store, _public, admin = env
    b = pieces[0]
    assert admin.put(f"/admin/v1/p/{b.id}/{b.version}", content=b.data).status_code == 201
    assert admin.put(f"/admin/v1/p/{b.id}/{b.version}", content=b.data).status_code == 200
    other = admin.put(f"/admin/v1/p/{b.id}/{b.version}", content=b.data + b"x")
    assert other.status_code == 409 and other.json()["error"] == "version_taken"


def test_a_bad_signature_leaves_the_shop_as_it_was(env, pieces) -> None:
    store, _public, admin = env
    _upload(admin, pieces)
    _index(admin, pieces, 1)
    refused = _index(admin, pieces, 2, tamper=True)
    assert refused.status_code == 403 and refused.json()["error"] == "bad_signature"
    assert store.index is not None and store.index.serial == 1


def test_the_serial_only_goes_up(env, pieces) -> None:
    _store, _public, admin = env
    _upload(admin, pieces)
    _index(admin, pieces, 5)
    assert _index(admin, pieces, 5).json()["error"] == "old_serial"
    assert _index(admin, pieces, 4).json()["error"] == "old_serial"


def test_an_index_citing_a_missing_file_is_refused(env, pieces) -> None:
    _store, _public, admin = env
    _upload(admin, pieces[:-1])
    refused = _index(admin, pieces, 1)
    assert refused.status_code == 409 and refused.json()["error"] == "missing_file"


def test_an_index_citing_an_icon_not_uploaded_is_refused(env, pieces) -> None:
    _store, _public, admin = env
    assert any(icon_name(b) for b in pieces), "the catalog should carry square icons"
    _upload(admin, pieces, icons=False)
    refused = _index(admin, pieces, 1)
    assert refused.status_code == 409 and "icon" in refused.json()["message"]


def test_a_key_not_accepted_here_is_refused(env, pieces) -> None:
    _store, _public, admin = env
    _upload(admin, pieces)
    assert _index(admin, pieces, 1, key="main-2026").json()["error"] == "bad_key"


def test_admin_wants_its_token(env) -> None:
    _store, _public, admin = env
    bare = TestClient(admin.app)
    assert bare.get("/admin/v1/stats").status_code == 401
    assert bare.get("/admin/v1/stats", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert bare.get("/healthz").status_code == 200


def test_the_public_side_has_no_admin_routes_and_no_tricks(env, pieces) -> None:
    _store, public, admin = env
    _upload(admin, pieces)
    _index(admin, pieces, 1)
    assert public.put("/admin/v1/index", content=b"{}").status_code in (404, 405)
    assert public.get("/v1/p/..%2F..%2Fcurrent/1.0.jenny").status_code == 404
    assert public.get("/v1/c/notahash.svg").status_code == 404
    cover = public.get(f"/v1/c/{cover_name(pieces[0])[0].removeprefix('c/')}")
    assert cover.status_code == 200 and "default-src 'none'" in cover.headers["content-security-policy"]


def test_a_restart_finds_the_same_shop(env, pieces, tmp_path) -> None:
    store, _public, admin = env
    _upload(admin, pieces)
    _index(admin, pieces, 3)
    again = Store(store.root, store.keys_dir, store.accepted_keys)
    assert again.index is not None and again.index.serial == 3
    assert again.is_listed("jenny.viaggio") and again.is_listed("jenny.gratis")
