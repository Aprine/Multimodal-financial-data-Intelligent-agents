from fastapi.testclient import TestClient

from api.main import app


client = TestClient(app)


def test_health() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_dashboard_has_graph() -> None:
    response = client.get("/api/dashboard?ticker=AAPL")
    assert response.status_code == 200
    payload = response.json()
    assert payload["metrics"]["nodes"] >= 10
    assert payload["metrics"]["relations"] >= 10


def test_pricing_endpoint() -> None:
    response = client.post(
        "/api/analysis/price",
        json={"spot": 200, "strike": 200, "days_to_expiry": 30, "volatility": 0.25, "risk_free_rate": 0.045, "option_type": "call"},
    )
    assert response.status_code == 200
    assert response.json()["price"] > 0


def test_csv_import() -> None:
    response = client.post(
        "/api/data/import",
        files={"file": ("sample.csv", b"Date,Close\n2026-01-02,250.0\n", "text/csv")},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["rows"] == 1
    assert payload["columns"] == ["Date", "Close"]
