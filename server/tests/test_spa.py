"""B16: the built dashboard is served by the API app (spec 5.1).

"Any path that is not /api/... returns index.html so React Router works." The tests use a
temporary sample web/dist, never a real build, and a fresh app holding the real app's
routes, so the real app is left untouched for other tests.
"""

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import add_dashboard
from app.main import app as real_app

INDEX_HTML = "<!doctype html><title>Sprout sample</title><div id=root></div>"


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    path = tmp_path / "web" / "dist"
    (path / "assets").mkdir(parents=True)
    (path / "index.html").write_text(INDEX_HTML)
    (path / "assets" / "app.js").write_text("console.log('sample');")
    (tmp_path / "web" / "secret.txt").write_text("outside dist")
    return path


def app_with_dashboard(dist_dir: Path) -> FastAPI:
    """A fresh app with every real route and error handler, plus the dashboard."""
    fresh = FastAPI()
    # Leave out the real app's own dashboard route (present when web/dist was built).
    fresh.router.routes.extend(
        r for r in real_app.router.routes if getattr(r, "path", None) != "/{path:not_api_path}"
    )
    for key, handler in real_app.exception_handlers.items():
        fresh.add_exception_handler(key, handler)
    assert add_dashboard(fresh, dist_dir) is True
    return fresh


@pytest.mark.parametrize(
    "path", ["/", "/plants", "/plants/7", "/plants/7/settings", "/login?next=/plants", "/x.png"]
)
def test_non_api_paths_return_index_html(dist, path):
    response = TestClient(app_with_dashboard(dist)).get(path)
    assert response.status_code == 200
    assert response.text == INDEX_HTML
    assert response.headers["content-type"].startswith("text/html")


def test_built_static_files_are_served(dist):
    response = TestClient(app_with_dashboard(dist)).get("/assets/app.js")
    assert response.status_code == 200
    assert response.text == "console.log('sample');"


def test_files_outside_dist_are_not_served(dist):
    response = TestClient(app_with_dashboard(dist)).get("/..%2Fsecret.txt")
    assert "outside dist" not in response.text


@pytest.mark.parametrize(
    "method, path",
    [
        ("get", "/api/no-such-endpoint"),
        ("get", "/api"),
        ("get", "/api/plants/999999"),
        ("get", "/api/plants/abc"),
        ("get", "/api/species?q=basil"),
        ("post", "/api/readings"),
        ("post", "/api/no-such-endpoint"),
    ],
)
def test_api_paths_are_not_affected(db_session, dist, method, path):
    with_dashboard = getattr(TestClient(app_with_dashboard(dist)), method)(path)
    without = getattr(TestClient(real_app), method)(path)

    assert INDEX_HTML not in with_dashboard.text
    assert with_dashboard.status_code == without.status_code
    assert with_dashboard.json() == without.json()


def test_unknown_api_path_is_a_404_not_index_html(dist):
    response = TestClient(app_with_dashboard(dist)).get("/api/no-such-endpoint")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")


def test_missing_web_dist_is_skipped_without_crashing(tmp_path):
    fresh = FastAPI()
    assert add_dashboard(fresh, tmp_path / "web" / "dist") is False
    assert TestClient(fresh).get("/plants").status_code == 404
