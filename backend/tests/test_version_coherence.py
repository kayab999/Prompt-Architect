"""Punto A — one version across backend metadata and packaged frontend.

A release candidate is only coherent if `/status`, the Python settings, the npm
package, the Tauri config and the Rust crate all report the same version.
"""

import json
import re

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)


def _read(relative_path: str) -> str:
    return (settings.PROJECT_ROOT / relative_path).read_text(encoding="utf-8")


def test_backend_version_matches_frontend_metadata():
    package = json.loads(_read("frontend/package.json"))
    tauri = json.loads(_read("frontend/src-tauri/tauri.conf.json"))
    cargo = _read("frontend/src-tauri/Cargo.toml")
    lock = _read("frontend/src-tauri/Cargo.lock")

    assert package["version"] == settings.APP_VERSION
    assert tauri["version"] == settings.APP_VERSION

    cargo_version = re.search(r'^version = "([^"]+)"', cargo, re.MULTILINE)
    assert cargo_version is not None
    assert cargo_version.group(1) == settings.APP_VERSION

    lock_entry = re.search(
        r'name = "prompt-architect-ui"\nversion = "([^"]+)"', lock
    )
    assert lock_entry is not None
    assert lock_entry.group(1) == settings.APP_VERSION


def test_status_reports_the_packaged_version():
    response = client.get("/status")
    assert response.status_code == 200
    data = response.json()
    package = json.loads(_read("frontend/package.json"))
    assert data["version"] == package["version"]
    assert data["version"] == settings.APP_VERSION
