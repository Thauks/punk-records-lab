import shutil

import pytest

from punk_records.fixture import fact, sample
from punk_records.vault import Conflict, Integrity, Vault, git_init


@pytest.fixture
def vault(tmp_path):
    v = Vault.create(tmp_path / "data", tmp_path / "keys")
    v.append(sample(), v.head)
    return v


@pytest.mark.recovery
def test_restore(vault, tmp_path):
    v = vault
    v.backup(tmp_path / "copy")
    state = tmp_path / "second"
    shutil.copytree(v.state, state)
    other = Vault.restore(tmp_path / "new", state, str(tmp_path / "copy"))
    assert other.rows == v.rows and other.revisions == v.revisions
    remote = tmp_path / "remote"
    git_init(remote)
    v.push(str(remote))
    v.append([fact(77, "local")], v.head)
    assert other.open().rows != v.rows
    with pytest.raises(ValueError):
        v.fetch(str(remote))
    v.push(str(remote))
    other.fetch(str(remote))
    assert other.open().rows == v.rows


@pytest.mark.privacy
def test_cipher(vault):
    v = vault
    data = v.encrypt(b"secret")
    for bad in [data[:-1], data[:-1] + bytes([data[-1] ^ 1])]:
        with pytest.raises(Integrity):
            v.decrypt(bad)
    for p in v.path.rglob("*"):
        if p.is_file():
            assert b"Confidential rehearsal" not in p.read_bytes()
    assert v.open().rows


def test_stale(vault):
    base = vault.head
    vault.append([fact(55, "local")], base)
    with pytest.raises(Conflict):
        vault.append([fact(56, "other")], base)
    vault.git("update-ref", "refs/heads/main", base)
    with pytest.raises(ValueError):
        vault.open()
