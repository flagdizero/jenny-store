"""Le chiavi della bottega: ECDSA P-256, firma staccata (DER) sui byte esatti dell'indice.

P-256 e non Ed25519 perché sul telefono si verifica con ``java.security.Signature``
(``SHA256withECDSA``) dalla JCA, che c'è da sempre, mentre Ed25519 in Android arriva solo
con l'API 33 e Jenny parte dalla 26. La firma è DER, il formato che la JCA dà e accetta.

- La chiave **di prova** (``keys/test.private.pem``) sta nel repo, in chiaro, apposta:
  la accettano solo le build debug di Jenny e i test.
- Le chiavi **vere** stanno in ``~/.jenny-store/<nome>.private.pem``, cifrate con una
  passphrase (``BOTTEGA_PASSPHRASE`` o chiesta a terminale), mai nel repo. Nel repo va
  solo la pubblica, ``keys/<nome>.pub.pem``.
"""

from __future__ import annotations

import getpass
import os
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

TEST_KEY = "test"
PRIVATE_HOME = Path.home() / ".jenny-store"


def private_path(repo: Path, name: str) -> Path:
    if name == TEST_KEY:
        return repo / "keys" / "test.private.pem"
    return PRIVATE_HOME / f"{name}.private.pem"


def public_path(repo: Path, name: str) -> Path:
    return repo / "keys" / f"{name}.pub.pem"


def _passphrase(confirm: bool = False) -> bytes:
    env = os.environ.get("BOTTEGA_PASSPHRASE")
    if env:
        return env.encode("utf-8")
    first = getpass.getpass("Passphrase: ")
    if confirm and getpass.getpass("Again: ") != first:
        raise SystemExit("the two passphrases differ")
    if len(first) < 12:
        raise SystemExit("a passphrase of at least 12 characters")
    return first.encode("utf-8")


def generate(repo: Path, name: str) -> tuple[Path, Path]:
    """Una coppia nuova. Rifiuta di sovrascrivere una chiave che c'è già."""
    priv, pub = private_path(repo, name), public_path(repo, name)
    if priv.exists() or pub.exists():
        raise SystemExit(f"key {name!r} already exists: {priv if priv.exists() else pub}")
    key = ec.generate_private_key(ec.SECP256R1())
    encryption: serialization.KeySerializationEncryption
    if name == TEST_KEY:
        encryption = serialization.NoEncryption()
    else:
        encryption = serialization.BestAvailableEncryption(_passphrase(confirm=True))
    priv.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    pub.parent.mkdir(parents=True, exist_ok=True)
    priv.write_bytes(key.private_bytes(serialization.Encoding.PEM,
                                       serialization.PrivateFormat.PKCS8, encryption))
    priv.chmod(0o600)
    pub.write_bytes(public_pem(key.public_key()))
    return priv, pub


def public_pem(public: ec.EllipticCurvePublicKey) -> bytes:
    return public.public_bytes(serialization.Encoding.PEM,
                               serialization.PublicFormat.SubjectPublicKeyInfo)


def load_private(repo: Path, name: str) -> ec.EllipticCurvePrivateKey:
    path = private_path(repo, name)
    if not path.is_file():
        raise SystemExit(f"no private key {name!r} at {path}")
    raw = path.read_bytes()
    password = None if name == TEST_KEY else _passphrase()
    key = serialization.load_pem_private_key(raw, password=password)
    if not isinstance(key, ec.EllipticCurvePrivateKey) or key.curve.name != "secp256r1":
        raise SystemExit(f"{path} is not a P-256 key")
    return key


def load_public(path: Path) -> ec.EllipticCurvePublicKey:
    key = serialization.load_pem_public_key(path.read_bytes())
    if not isinstance(key, ec.EllipticCurvePublicKey) or key.curve.name != "secp256r1":
        raise ValueError(f"{path} is not a P-256 public key")
    return key


def sign(key: ec.EllipticCurvePrivateKey, data: bytes) -> bytes:
    return key.sign(data, ec.ECDSA(hashes.SHA256()))


def verify(public: ec.EllipticCurvePublicKey, data: bytes, signature: bytes) -> bool:
    try:
        public.verify(signature, data, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        return False
    return True
