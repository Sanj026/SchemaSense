from fastapi.testclient import TestClient

from app.main import app
from app.services.answer import consistent


def test_workflow(monkeypatch):
    monkeypatch.setenv("SCHEMASENSE_OFFLINE", "1")
    monkeypatch.setenv("SCHEMASENSE_API_KEY", "test")
    with TestClient(app) as client:
        assert client.get("/demo_preview").status_code == 401
        client.headers["Authorization"] = "Bearer test"
        assert client.get("/demo_preview").json()["success"]
        for route in ["generate", "regenerate_sql"]:
            sql = client.post("/" + route, json={"question": "Average track duration"}).json()["sql"]
            result = client.post("/execute", json={"sql": sql}).json()
            assert result["data"] == [{"milliseconds": 195000}]
        assert client.post("/generate", json={"question": "Show best artists"}).json()["type"] == "error"


def test_aggregate():
    assert not consistent("average salary", "SELECT MAX(salary) FROM employees", "postgresql")
    assert consistent("average salary", "SELECT AVG(salary) FROM employees", "postgresql")

def test_expiry_and_capacity():
    from unittest.mock import Mock

    import pytest

    from app.services.connections import Registry

    now = [0]
    registry = Registry(ttl=5, capacity=1, clock=lambda: now[0])
    engine = Mock()
    registry.add("a", engine)
    with pytest.raises(ValueError):
        registry.add("b", Mock())
    now[0] = 6
    assert registry.get("a") is None
    engine.dispose.assert_called_once()

