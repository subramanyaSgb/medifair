from fastapi import Request
from fastapi.telemetry import get_telemetry_data
from fastapi.testclient import TestClient

from app.framework import create_app
from app.main import app


def test_factory_never_enables_native_request_telemetry(monkeypatch):
    monkeypatch.setenv("FASTAPI_OTEL_AUTO_CONFIGURE", "true")
    test_app = create_app(title="Private request test")

    @test_app.post("/")
    def inspect_request(request: Request, body: dict):
        return {"instrumented": "fastapi.telemetry" in request.scope or get_telemetry_data() is not None}

    with TestClient(test_app) as client:
        response = client.post("/", json={"fixture": "SYNTHETIC"})
    assert response.status_code == 200
    assert response.json() == {"instrumented": False}


def test_health_is_served_after_clean_install():
    with TestClient(app) as client:
        response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
