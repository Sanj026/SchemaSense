from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_demo_ui(monkeypatch):
    ui = pytest.importorskip("streamlit.testing.v1")
    monkeypatch.setenv("SCHEMASENSE_OFFLINE", "1")
    monkeypatch.setenv("API_BASE_URL", "http://testserver")
    with TestClient(app) as client:
        monkeypatch.setattr("requests.Session", lambda: client)
        page = ui.AppTest.from_file(str(Path("app/frontend.py").resolve()), default_timeout=15).run()

        def click(label):
            next(b for b in page.button if label in b.label).click().run()
            assert not page.exception and not page.error

        click("Use Demo Database")
        next(t for t in page.text_input if "Ask anything" in t.label).input("Average track duration")
        click("Generate SQL")
        click("Execute Query")
        assert page.session_state["execution_result"]["data"] == [{"milliseconds": 195000}]
        page.radio[0].set_value("Counterexample lab").run()
        assert not page.exception
        assert page.get("iframe") or page.get("html")

