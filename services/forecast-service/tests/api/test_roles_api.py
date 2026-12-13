from uuid import uuid4

from tests.api.conftest import auth


async def test_role_override_and_reset(client):
    user_id = uuid4()
    admin = auth(uuid4(), "admin")

    me = await client.get("/api/v1/forecast/roles/me", headers=auth(user_id, "user"))
    assert me.status_code == 200
    assert me.json()["role"] == "user"

    updated = await client.put(
        f"/api/v1/forecast/roles/{user_id}", json={"role": "analyst"}, headers=admin
    )
    assert updated.status_code == 200
    assert updated.json()["role"] == "analyst"

    # JWT остаётся с ролью user, но локальное переопределение даёт analyst
    me = await client.get("/api/v1/forecast/roles/me", headers=auth(user_id, "user"))
    assert me.json()["role"] == "analyst"
    train = await client.post(
        "/api/v1/forecast/models/train",
        json={"ticker": "AAPL", "model_type": "auto"},
        headers=auth(user_id, "user"),
    )
    assert train.status_code == 202

    reset = await client.delete(f"/api/v1/forecast/roles/{user_id}", headers=admin)
    assert reset.status_code == 204
    me = await client.get("/api/v1/forecast/roles/me", headers=auth(user_id, "user"))
    assert me.json()["role"] == "user"


async def test_invalid_role_rejected(client):
    response = await client.put(
        f"/api/v1/forecast/roles/{uuid4()}",
        json={"role": "superuser"},
        headers=auth(uuid4(), "admin"),
    )
    assert response.status_code == 422
