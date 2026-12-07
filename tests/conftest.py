"""Shared fixtures.

Every test that touches the API runs against a *copy* of ``data/`` in a temp
directory, so uploads, cleanup missions and field reports never mutate the
committed ML outputs.
"""

import os
import shutil
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

DATA_SRC = os.path.join(ROOT, "data")
# Only the small JSON/GeoJSON files are needed by the API.
DATA_EXTS = (".json", ".geojson", ".csv")


@pytest.fixture()
def data_dir(tmp_path, monkeypatch):
    dst = tmp_path / "data"
    dst.mkdir()
    for name in os.listdir(DATA_SRC):
        if name.endswith(DATA_EXTS) and name != "community_photos.json":
            shutil.copy2(os.path.join(DATA_SRC, name), dst / name)
    d = str(dst)

    import backend.app as app_mod
    import ml.auto_retrain as retrain
    import ml.cleanup_tracker as cleanup
    import ml.community_validator as community
    import ml.route_optimizer as routes

    monkeypatch.setattr(app_mod, "DATA_DIR", d)
    monkeypatch.setattr(app_mod, "FIELD_REPORTS_PATH", os.path.join(d, "field_reports.json"))
    monkeypatch.setattr(retrain, "DATA_DIR", d)
    monkeypatch.setattr(retrain, "VERSIONS_PATH", os.path.join(d, "model_versions.json"))
    monkeypatch.setattr(retrain, "PHOTOS_PATH", os.path.join(d, "community_photos.json"))
    monkeypatch.setattr(cleanup, "DATA_DIR", d)
    monkeypatch.setattr(cleanup, "MISSIONS_PATH", os.path.join(d, "cleanup_missions.json"))
    monkeypatch.setattr(cleanup, "PHOTOS_DIR", os.path.join(d, "cleanup_photos"))
    monkeypatch.setattr(community, "DATA_DIR", d)
    monkeypatch.setattr(community, "PHOTOS_PATH", os.path.join(d, "community_photos.json"))
    monkeypatch.setattr(community, "UPLOADS_DIR", os.path.join(d, "community_uploads"))
    monkeypatch.setattr(routes, "DATA_DIR", d)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return dst


@pytest.fixture()
def client(data_dir):
    from fastapi.testclient import TestClient
    from backend.app import app
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def jpeg_bytes():
    # Minimal valid JPEG (1×1 px) — avoids a Pillow dependency in tests.
    return bytes.fromhex(
        "ffd8ffe000104a46494600010100000100010000ffdb004300080606070605080707070909080a0c"
        "140d0c0b0b0c1912130f141d1a1f1e1d1a1c1c20242e2720222c231c1c2837292c30313434341f27"
        "393d38323c2e333432ffc0000b080001000101011100ffc4001f0000010501010101010100000000"
        "000000000102030405060708090a0bffc400b5100002010303020403050504040000017d01020300"
        "041105122131410613516107227114328191a1082342b1c11552d1f02433627282090a161718191a"
        "25262728292a3435363738393a434445464748494a535455565758595a636465666768696a737475"
        "767778797a838485868788898a92939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9ba"
        "c2c3c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae1e2e3e4e5e6e7e8e9eaf1f2f3f4f5f6f7f8f9faffda"
        "0008010100003f00fbd0ffd9"
    )
