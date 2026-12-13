import pytest
from dataclasses import FrozenInstanceError
from app.domain.value_objects import Email, HashedPassword, Role


class TestEmail:

    def test_valid_email_normalized(self):
        email = Email("  Lisa@Gmail.COM  ")
        assert email.value == "lisa@gmail.com"

    def test_invalid_email_raises(self):
        with pytest.raises(ValueError, match="Invalid email"):
            Email("not-an-email")

    def test_empty_email_raises(self):
        with pytest.raises(ValueError):
            Email("")


class TestHashedPassword:

    def test_from_plain_hashes_password(self):
        hp = HashedPassword.from_plain("securepass123")
        assert hp.value != "securepass123"
        assert hp.value.startswith("$2b$")

    def test_verify_correct_password(self):
        hp = HashedPassword.from_plain("securepass123")
        assert hp.verify("securepass123") is True

    def test_verify_wrong_password(self):
        hp = HashedPassword.from_plain("securepass123")
        assert hp.verify("wrongpassword") is False

    def test_too_short_password_raises(self):
        with pytest.raises(ValueError, match="at least 8"):
            HashedPassword.from_plain("short")

    def test_from_hash_restores_value(self):
        hp1 = HashedPassword.from_plain("securepass123")
        hp2 = HashedPassword.from_hash(hp1.value)
        assert hp2.verify("securepass123") is True

    def test_repr_hides_value(self):
        hp = HashedPassword.from_plain("securepass123")
        assert "securepass123" not in repr(hp)
        assert "***" in repr(hp)

    def test_frozen_immutable(self):
        hp = HashedPassword.from_plain("securepass123")
        with pytest.raises(FrozenInstanceError):
            hp.value = "hacked"  # type: ignore[misc]


class TestRole:

    def test_valid_roles(self):
        assert Role(Role.USER).value == "user"
        assert Role(Role.ADMIN).value == "admin"

    def test_invalid_role_raises(self):
        with pytest.raises(ValueError, match="Invalid role"):
            Role("superuser")

    def test_is_admin(self):
        assert Role(Role.ADMIN).is_admin() is True
        assert Role(Role.USER).is_admin() is False