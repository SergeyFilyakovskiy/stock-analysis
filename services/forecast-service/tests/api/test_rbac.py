from uuid import uuid4

import pytest

from tests.api.conftest import auth, make_token

JOB_PAYLOAD = {"ticker": "AAPL", "model_type": "naive", "horizon": 5}
TRAIN_PAYLOAD = {"ticker": "AAPL", "model_type": "auto"}
BACKTEST_PAYLOAD = {"ticker": "AAPL", "model_type": "naive", "horizon": 3, "origins": 2}

# (method, path, json, ожидаемый статус для user/analyst/admin)
MATRIX = [
    ("POST", "/jobs", JOB_PAYLOAD, {"user": 202, "analyst": 202, "admin": 202}),
    ("GET", "/jobs", None, {"user": 403, "analyst": 403, "admin": 200}),
    ("GET", "/jobs/{job_id}", None, {"user": 403, "analyst": 403, "admin": 200}),
    ("GET", "/results/{forecast_id}", None, {"user": 403, "analyst": 403, "admin": 200}),
    ("GET", "/results/{forecast_id}/export", None, {"user": 403, "analyst": 403, "admin": 200}),
    ("GET", "/history", None, {"user": 200, "analyst": 200, "admin": 200}),
    ("GET", "/models", None, {"user": 200, "analyst": 200, "admin": 200}),
    ("GET", "/compare?ticker=AAPL", None, {"user": 403, "analyst": 200, "admin": 200}),
    ("POST", "/models/train", TRAIN_PAYLOAD, {"user": 403, "analyst": 202, "admin": 202}),
    ("POST", "/models/{model_id}/activate", None, {"user": 403, "analyst": 403, "admin": 200}),
    ("POST", "/models/{model_id}/archive", None, {"user": 403, "analyst": 403, "admin": 200}),
    ("POST", "/backtests", BACKTEST_PAYLOAD, {"user": 403, "analyst": 202, "admin": 202}),
    ("GET", "/backtests/{run_id}", None, {"user": 403, "analyst": 403, "admin": 200}),
    ("GET", "/roles/me", None, {"user": 200, "analyst": 200, "admin": 200}),
    ("GET", "/roles", None, {"user": 403, "analyst": 403, "admin": 200}),
    ("PUT", "/roles/{other_user}", {"role": "analyst"}, {"user": 403, "analyst": 403, "admin": 200}),
    ("DELETE", "/roles/{other_user}", None, {"user": 403, "analyst": 403, "admin": 204}),
]


@pytest.mark.parametrize("role", ["user", "analyst", "admin"])
@pytest.mark.parametrize("method,path,payload,expected", MATRIX)
async def test_rbac_matrix(client, seed, role, method, path, payload, expected):
    url = "/api/v1/forecast" + path.format(**vars(seed))
    response = await client.request(
        method, url, json=payload, headers=auth(uuid4(), role)
    )
    assert response.status_code == expected[role], response.text


@pytest.mark.parametrize("path", ["/jobs", "/history", "/models", "/roles/me"])
async def test_missing_token_returns_401(client, path):
    response = await client.get("/api/v1/forecast" + path)
    assert response.status_code == 401


async def test_invalid_token_returns_401(client):
    response = await client.get(
        "/api/v1/forecast/history", headers={"Authorization": "Bearer not-a-jwt"}
    )
    assert response.status_code == 401


async def test_refresh_token_rejected(client):
    token = make_token(uuid4(), role="admin", token_type="refresh")
    response = await client.get(
        "/api/v1/forecast/history", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


async def test_expired_token_rejected(client):
    token = make_token(uuid4(), expires_in=-60)
    response = await client.get(
        "/api/v1/forecast/history", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


async def test_unknown_role_rejected(client):
    response = await client.get(
        "/api/v1/forecast/history", headers=auth(uuid4(), role="superuser")
    )
    assert response.status_code == 403


@pytest.mark.parametrize("role", ["user", "analyst", "admin"])
async def test_own_job_readable_by_any_role(client, role):
    user_id = uuid4()
    created = await client.post(
        "/api/v1/forecast/jobs", json=JOB_PAYLOAD, headers=auth(user_id, role)
    )
    assert created.status_code == 202
    job_id = created.json()["id"]
    response = await client.get(f"/api/v1/forecast/jobs/{job_id}", headers=auth(user_id, role))
    assert response.status_code == 200
    assert response.json()["id"] == job_id
