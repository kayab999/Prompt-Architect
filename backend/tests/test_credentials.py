"""
Credential storage guarantees (G8).

Secrets must be created with restrictive permissions from the moment they
exist (mkstemp + os.replace), never written world-readable and chmod-ed after.
Updates to an existing key must keep working.
"""

import os
import stat

import pytest

from app import config


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits only")
def test_groq_key_created_0600(tmp_path, monkeypatch):
    key_file = tmp_path / ".groq_key"
    monkeypatch.setattr(config, "GROQ_KEY_FILE", key_file)

    config.save_groq_key("gsk_test_key_1")

    assert key_file.read_text() == "gsk_test_key_1"
    assert stat.S_IMODE(key_file.stat().st_mode) == 0o600


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits only")
def test_groq_key_update_preserves_0600(tmp_path, monkeypatch):
    key_file = tmp_path / ".groq_key"
    monkeypatch.setattr(config, "GROQ_KEY_FILE", key_file)

    config.save_groq_key("gsk_first")
    config.save_groq_key("gsk_second")

    assert key_file.read_text() == "gsk_second"
    assert stat.S_IMODE(key_file.stat().st_mode) == 0o600


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits only")
def test_atomic_write_leaves_no_temp_files(tmp_path):
    target = tmp_path / ".system_key"

    config._atomic_write_private(target, "value")

    leftovers = [p.name for p in tmp_path.iterdir() if p.name != target.name]
    assert leftovers == []
    assert stat.S_IMODE(target.stat().st_mode) == 0o600


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits only")
def test_atomic_write_replaces_without_partial_content(tmp_path):
    target = tmp_path / ".groq_key"
    target.write_text("old")

    config._atomic_write_private(target, "new")

    assert target.read_text() == "new"


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits only")
def test_secure_data_dir_tightens_to_0700(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    os.chmod(data_dir, 0o775)

    config._secure_data_dir(data_dir)

    assert stat.S_IMODE(data_dir.stat().st_mode) == 0o700


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits only")
def test_secure_data_dir_rejects_foreign_owner(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    st = data_dir.stat()
    monkeypatch.setattr(os, "geteuid", lambda: st.st_uid + 1)

    with pytest.raises(RuntimeError, match="not the current user"):
        config._secure_data_dir(data_dir)


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits only")
def test_harden_private_file_tightens_to_0600(tmp_path):
    secret = tmp_path / ".system_key"
    secret.write_text("value")
    os.chmod(secret, 0o644)

    config._harden_private_file(secret)

    assert stat.S_IMODE(secret.stat().st_mode) == 0o600


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits only")
def test_harden_private_file_rejects_foreign_owner(tmp_path, monkeypatch):
    secret = tmp_path / ".system_key"
    secret.write_text("value")
    st = secret.stat()
    monkeypatch.setattr(os, "geteuid", lambda: st.st_uid + 1)

    with pytest.raises(RuntimeError, match="not the current user"):
        config._harden_private_file(secret)
