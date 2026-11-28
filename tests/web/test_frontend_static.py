"""US-30: a FastAPI serve o build do front, com fallback de SPA, sem encobrir a API."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))  # `web/` fica fora de `src/`

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from web.backend.app.frontend import MISSING_BUILD, mount_frontend

INDEX = "<!doctype html><div id=root></div>"


def _dist(tmp_path: Path) -> Path:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX, encoding="utf-8")
    (dist / "assets" / "index-abc.js").write_text("console.log('ok')", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "segredo.txt").write_text("não pode sair", encoding="utf-8")
    return dist


def _app(dist: Path) -> TestClient:
    app = FastAPI()
    router = APIRouter(prefix="/api")

    @router.get("/ping")
    def ping() -> dict:
        return {"ok": True}

    app.include_router(router)
    mount_frontend(app, dist)
    return TestClient(app)


def test_index_assets_and_root_files_are_served(tmp_path):
    client = _app(_dist(tmp_path))
    assert client.get("/").text == INDEX
    asset = client.get("/assets/index-abc.js")
    assert asset.status_code == 200
    assert asset.text == "console.log('ok')"
    assert "javascript" in asset.headers["content-type"]
    assert client.get("/favicon.svg").text == "<svg/>"


@pytest.mark.parametrize("route", ["/wizard", "/dashboard", "/trials/12"])
def test_react_routes_fall_back_to_the_index(tmp_path, route):
    response = _app(_dist(tmp_path)).get(route)
    assert response.status_code == 200
    assert response.text == INDEX


def test_api_routes_are_never_hidden_by_the_fallback(tmp_path):
    client = _app(_dist(tmp_path))
    assert client.get("/api/ping").json() == {"ok": True}
    missing = client.get("/api/nao-existe")
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Not Found"}
    assert client.get("/api").status_code == 404


def test_missing_asset_is_404_not_the_index(tmp_path):
    assert _app(_dist(tmp_path)).get("/assets/nao-existe.js").status_code == 404


@pytest.mark.parametrize("route", ["/../segredo.txt", "/%2e%2e/segredo.txt", "/..%2fsegredo.txt"])
def test_nothing_outside_dist_is_served(tmp_path, route):
    response = _app(_dist(tmp_path)).get(route)
    assert "não pode sair" not in response.text


def test_without_build_the_front_explains_and_the_api_still_works(tmp_path):
    client = _app(tmp_path / "sem-build")
    response = client.get("/dashboard")
    assert response.status_code == 503
    assert response.text == MISSING_BUILD
    assert "npm run build" in response.text
    assert client.get("/api/ping").json() == {"ok": True}


def test_real_app_registers_the_fallback_after_every_api_route():
    pytest.importorskip("rq")
    from web.backend.app.main import app

    paths = [route.path for route in app.routes if isinstance(route, APIRoute)]
    assert paths[-1] == "/{full_path:path}"
    assert all(path.startswith("/api") for path in paths[:-1])
    # Sem `with`, o TestClient não roda o lifespan (que aplica migrações no banco).
    response = TestClient(app).get("/api/rota-que-nao-existe")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}
