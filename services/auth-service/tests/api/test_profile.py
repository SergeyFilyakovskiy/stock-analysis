def _register(client, email="cabinet@example.com"):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SmokeTest#2026x", "first_name": "Cab", "last_name": "Inet"},
    )
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_update_profile(client):
    token = _register(client)
    response = client.patch(
        "/api/v1/auth/me/profile",
        json={"first_name": "New", "last_name": "Name", "bio": "hello", "avatar_url": None},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["first_name"] == "New"
    assert body["bio"] == "hello"
    assert body["full_name"] == "New Name"

    me = client.get("/api/v1/auth/me", headers=_auth(token))
    assert me.json()["first_name"] == "New"


def test_update_profile_requires_token(client):
    assert client.patch("/api/v1/auth/me/profile", json={"bio": "x"}).status_code == 401


def test_change_password(client):
    token = _register(client, "pwd@example.com")
    wrong = client.post(
        "/api/v1/auth/me/password",
        json={"current_password": "wrong-password", "new_password": "NewPass#2026x"},
        headers=_auth(token),
    )
    assert wrong.status_code == 403

    ok = client.post(
        "/api/v1/auth/me/password",
        json={"current_password": "SmokeTest#2026x", "new_password": "NewPass#2026x"},
        headers=_auth(token),
    )
    assert ok.status_code == 204, ok.text

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "pwd@example.com", "password": "NewPass#2026x"},
    )
    assert login.status_code == 200


def test_change_password_validation(client):
    token = _register(client, "pwd2@example.com")
    response = client.post(
        "/api/v1/auth/me/password",
        json={"current_password": "SmokeTest#2026x", "new_password": "short"},
        headers=_auth(token),
    )
    assert response.status_code == 422
