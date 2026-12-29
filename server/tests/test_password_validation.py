import pytest
from pydantic import ValidationError

from app.schemas.auth import RegisterRequest
from app.services.auth_service import AuthService


def test_registration_rejects_password_below_minimum():
    with pytest.raises(ValidationError):
        RegisterRequest(
            username="valid-user",
            email="valid@example.com",
            password="12345678901",
        )


def test_registration_accepts_password_at_minimum():
    request = RegisterRequest(
        username="valid-user",
        email="valid@example.com",
        password="123456789012",
    )
    assert len(request.password) == 12


def test_registration_accepts_valid_password():
    request = RegisterRequest(
        username="valid-user",
        email="valid@example.com",
        password="intentra-valid-password",
    )
    assert request.password == "intentra-valid-password"


def test_auth_service_rejects_short_password_before_database_access():
    service = AuthService.__new__(AuthService)
    with pytest.raises(
        ValueError,
        match="Password must be at least 12 characters long",
    ):
        service.register("valid-user", "valid@example.com", "short")
