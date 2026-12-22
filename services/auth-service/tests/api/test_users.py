import asyncio

from app.core.dependencies import require_admin
from app.domain.value_objects import Role
from app.main import app


def _register(client, email):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SmokeTest#2026x", "first_name": "T", "last_name": "U"},
    )
    assert response.status_code == 201, response.text


def test_users_endpoints_admin_only(client, fake_user_repo):
    _register(client, "users-test@example.com")
    _register(client, "users-target@example.com")
    assert client.get("/api/v1/auth/users").status_code == 401

    user = asyncio.run(fake_user_repo.get_by_email("users-test@example.com"))
    target = asyncio.run(fake_user_repo.get_by_email("users-target@example.com"))
    user.role = Role(Role.ADMIN)
    asyncio.run(fake_user_repo.save(user))
    app.dependency_overrides[require_admin] = lambda: user.id
    try:
        listed = client.get("/api/v1/auth/users")
        assert listed.status_code == 200, listed.text
        assert len(listed.json()) == 2
        assert listed.json()[0]["email"] == "users-test@example.com"

        patched = client.patch(f"/api/v1/auth/users/{target.id}/role", json={"role": "analyst"})
        assert patched.status_code == 200, patched.text
        assert patched.json()["role"] == "analyst"
    finally:
        app.dependency_overrides.pop(require_admin, None)
