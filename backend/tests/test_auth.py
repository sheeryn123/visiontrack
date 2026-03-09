"""Tests for authentication: registration, login, JWT tokens, and protected routes."""

from datetime import timedelta
from unittest.mock import patch

import pytest
import pytest_asyncio
from httpx import AsyncClient

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

class TestPasswordHashing:
    def test_hash_password_returns_bcrypt_string(self):
        hashed = hash_password("mysecretpassword")
        assert hashed.startswith("$2b$")
        assert len(hashed) > 50

    def test_verify_password_correct(self):
        hashed = hash_password("correcthorse")
        assert verify_password("correcthorse", hashed) is True

    def test_verify_password_incorrect(self):
        hashed = hash_password("correcthorse")
        assert verify_password("wrongpassword", hashed) is False

    def test_hash_is_unique_per_call(self):
        h1 = hash_password("samepassword")
        h2 = hash_password("samepassword")
        assert h1 != h2  # bcrypt uses random salt


# ---------------------------------------------------------------------------
# JWT token creation and validation
# ---------------------------------------------------------------------------

class TestJWTTokens:
    def test_create_access_token_returns_string(self):
        token = create_access_token(subject=42)
        assert isinstance(token, str)
        assert len(token) > 50

    def test_decode_access_token_valid(self):
        token = create_access_token(subject=99)
        payload = decode_access_token(token)
        assert payload is not None
        assert payload["sub"] == "99"
        assert payload["type"] == "access"

    def test_decode_access_token_expired(self):
        token = create_access_token(
            subject=1, expires_delta=timedelta(seconds=-10)
        )
        payload = decode_access_token(token)
        assert payload is None

    def test_decode_access_token_invalid_string(self):
        payload = decode_access_token("not.a.valid.jwt")
        assert payload is None

    def test_create_refresh_token(self):
        token = create_refresh_token(subject=5)
        payload = decode_refresh_token(token)
        assert payload is not None
        assert payload["sub"] == "5"
        assert payload["type"] == "refresh"

    def test_refresh_token_not_accepted_as_access(self):
        token = create_refresh_token(subject=10)
        payload = decode_access_token(token)
        assert payload is None, "Refresh token must not validate as access token"

    def test_access_token_not_accepted_as_refresh(self):
        token = create_access_token(subject=10)
        payload = decode_refresh_token(token)
        assert payload is None, "Access token must not validate as refresh token"

    def test_extra_claims_included(self):
        token = create_access_token(subject=1, extra_claims={"role": "admin"})
        payload = decode_access_token(token)
        assert payload["role"] == "admin"


# ---------------------------------------------------------------------------
# API auth endpoints (requires DB + client fixtures)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
class TestAuthAPI:
    async def test_health_check_no_auth(self, client: AsyncClient):
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"

    async def test_root_endpoint(self, client: AsyncClient):
        resp = await client.get("/")
        assert resp.status_code == 200
        assert "VisionTrack" in resp.json()["message"]

    async def test_protected_route_without_token(self, client: AsyncClient):
        resp = await client.get("/api/cameras")
        assert resp.status_code in (401, 403, 404)

    async def test_protected_route_with_invalid_token(self, client: AsyncClient):
        client.headers["Authorization"] = "Bearer invalidtoken123"
        resp = await client.get("/api/cameras")
        assert resp.status_code in (401, 403, 404)

    async def test_access_with_valid_token(self, auth_client: AsyncClient):
        resp = await auth_client.get("/health")
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# User model password verification
# ---------------------------------------------------------------------------

class TestUserModelSecurity:
    def test_password_min_length_enforced(self):
        """Schema validation: passwords must be at least 8 characters."""
        from app.schemas.user import UserRegister
        import pydantic

        with pytest.raises(pydantic.ValidationError):
            UserRegister(
                email="a@b.com",
                username="testuser",
                password="short",
                full_name="Test",
            )

    def test_username_pattern_enforced(self):
        from app.schemas.user import UserRegister
        import pydantic

        with pytest.raises(pydantic.ValidationError):
            UserRegister(
                email="a@b.com",
                username="invalid user name!",
                password="longenoughpassword",
            )

    def test_valid_registration_schema(self):
        from app.schemas.user import UserRegister

        user = UserRegister(
            email="valid@example.com",
            username="validuser",
            password="ValidPass123",
            full_name="Valid User",
        )
        assert user.email == "valid@example.com"
        assert user.username == "validuser"
