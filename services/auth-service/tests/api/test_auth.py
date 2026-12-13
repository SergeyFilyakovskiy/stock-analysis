import pytest
from fastapi.testclient import TestClient


def register(client, email="lisa@example.com", password="password123"):
    return client.post("/api/v1/auth/register", json={
        "email": email, "password": password
    })


class TestRegister:

    def test_register_success(self, client):
        response = register(client)
        assert response.status_code == 201
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    def test_register_duplicate_returns_409(self, client):
        register(client)
        response = register(client)
        assert response.status_code == 409

    def test_register_invalid_email_returns_422(self, client):
        response = client.post("/api/v1/auth/register", json={
            "email": "not-email", "password": "password123"
        })
        assert response.status_code == 422

    def test_register_weak_password_returns_422(self, client):
        response = client.post("/api/v1/auth/register", json={
            "email": "lisa@example.com", "password": "short"
        })
        assert response.status_code == 422


class TestLogin:

    def test_login_success(self, client):
        register(client)
        response = client.post("/api/v1/auth/login", json={
            "email": "lisa@example.com", "password": "password123"
        })
        assert response.status_code == 200
        assert "access_token" in response.json()

    def test_login_wrong_password_returns_401(self, client):
        register(client)
        response = client.post("/api/v1/auth/login", json={
            "email": "lisa@example.com", "password": "wrongpass"
        })
        assert response.status_code == 401

    def test_login_unknown_email_returns_401(self, client):
        response = client.post("/api/v1/auth/login", json={
            "email": "nobody@example.com", "password": "password123"
        })
        assert response.status_code == 401


class TestRefresh:

    def test_refresh_returns_new_tokens(self, client):
        tokens = register(client).json()

        response = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        )
        assert response.status_code == 200

    def test_refresh_invalid_token_returns_401(self, client):
        response = client.post("/api/v1/auth/refresh", json={
            "refresh_token": "invalid.token"
        })
        assert response.status_code == 401


class TestLogout:

    def test_logout_returns_204(self, client):
        tokens = register(client).json()
        response = client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        assert response.status_code == 204

    def test_logout_invalidates_token(self, client, fake_token_store):
        tokens = register(client).json()
        client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        # После logout /verify должен вернуть 401
        verify = client.get(
            "/api/v1/verify",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        assert verify.status_code == 401


class TestMe:

    def test_get_me_returns_profile(self, client):
        tokens = register(client, email="lisa@example.com").json()
        response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        assert response.status_code == 200
        assert response.json()["email"] == "lisa@example.com"

    def test_get_me_without_token_returns_401(self, client):
        response = client.get("/api/v1/auth/me")
        assert response.status_code == 401

    def test_get_me_after_logout_returns_401(self, client):
        tokens = register(client).json()
        client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        assert response.status_code == 401

    def test_get_me_invalid_token_returns_401(self, client):
        response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid.token"},
        )
        assert response.status_code == 401