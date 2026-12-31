import pytest
from fastapi.testclient import TestClient

from app.main import FRONTEND, app


@pytest.mark.skipif(not FRONTEND.is_dir(), reason="o site não foi compilado")
@pytest.mark.parametrize("path", ["/", "/mes/2026-12"])
def test_page_is_always_revalidated(path: str) -> None:
    response = TestClient(app).get(path)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"
