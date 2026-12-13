import uuid
import pytest
from app.domain.entities import User, UserProfile
from app.domain.value_objects import Email, HashedPassword, Role


def make_user(
    email:           str             = "test@example.com",
    role:            str             = Role.USER,
    first_name:      str | None      = "Lisa",
    last_name:       str | None      = "Test",
    hashed_password: HashedPassword | None = None,
    is_active:       bool            = True,
    is_verified:     bool            = False,
) -> User:
    return User(
        id=uuid.uuid4(),
        email=Email(email),
        role=Role(role),
        profile=UserProfile(first_name=first_name, last_name=last_name),
        hashed_password=hashed_password or HashedPassword.from_plain("password123"),
        is_active=is_active,
        is_verified=is_verified,
    )


class TestUser:

    def test_verify_correct_password(self):
        user = make_user()
        assert user.verify_password("password123") is True

    def test_verify_wrong_password(self):
        user = make_user()
        assert user.verify_password("wrongpass") is False

    def test_oauth_user_has_no_password(self):
        user = make_user(hashed_password=None)
        # переопределяем явно чтобы убрать дефолтный пароль
        user_oauth = User(
            id=uuid.uuid4(),
            email=Email("oauth@example.com"),
            role=Role(Role.USER),
            profile=UserProfile(),
            hashed_password=None,
            is_active=True,
            is_verified=True,
        )
        assert user_oauth.verify_password("anything") is False
        assert user_oauth.is_oauth_only() is True

    def test_deactivate_user(self):
        user = make_user()
        user.deactivate()
        assert user.is_active is False

    def test_verify_email(self):
        user = make_user(is_verified=False)
        user.verify_email()
        assert user.is_verified is True

    def test_full_name_in_profile(self):
        user = make_user(first_name="Lisa", last_name="Test")
        assert user.profile.full_name == "Lisa Test"

    def test_full_name_none_when_empty(self):
        user = User(
            id=uuid.uuid4(),
            email=Email("test@example.com"),
            role=Role(Role.USER),
            profile=UserProfile(),  # без имени
            hashed_password=HashedPassword.from_plain("password123"),
            is_active=True,
            is_verified=False,
        )
        assert user.profile.full_name is None

    def test_update_profile(self):
        user = make_user()
        user.update_profile(bio="Developer", avatar_url="https://example.com/avatar.jpg")
        assert user.profile.bio == "Developer"
        assert user.profile.avatar_url == "https://example.com/avatar.jpg"

    def test_is_admin(self):
        admin = make_user(role=Role.ADMIN)
        user  = make_user(role=Role.USER)
        assert admin.is_admin() is True
        assert user.is_admin()  is False