"""Auth0 RS256 JWT validation with a local signing key and mocked JWKS."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from user_admin_service.adapters.auth0 import jwt_adapter
from user_admin_service.adapters.auth0.jwt_adapter import Auth0JwtAdapter, Auth0JwtError
from user_admin_service.adapters.claim_keys import (
    AUDIENCE,
    CLAIM_APPS,
    CLAIM_ORG_ID,
    CLAIM_PERMISSIONS,
    CLAIM_ROLES,
)

_DOMAIN = "example.auth0.com"
_ISSUER = f"https://{_DOMAIN}/"


@pytest.fixture
def rsa_keys() -> tuple[object, object]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


@pytest.fixture(autouse=True)
def _clear_jwks_cache() -> None:
    jwt_adapter._jwks_client.cache_clear()


def _claims(**overrides: object) -> dict[str, object]:
    now = datetime.now(UTC)
    payload: dict[str, object] = {
        "sub": "auth0|admin",
        "email": "admin@example.com",
        "aud": AUDIENCE,
        "iss": _ISSUER,
        "exp": now + timedelta(minutes=5),
        "iat": now,
        CLAIM_ROLES: ["admin"],
        CLAIM_PERMISSIONS: ["admin:users"],
        CLAIM_APPS: ["usm"],
        CLAIM_ORG_ID: "org_local",
    }
    payload.update(overrides)
    return payload


def _rs256_token(private_key: object, **overrides: object) -> str:
    return jwt.encode(
        _claims(**overrides),
        private_key,
        algorithm="RS256",
        headers={"kid": "test-key"},
    )


def _mock_jwks(monkeypatch: pytest.MonkeyPatch, public_key: object) -> None:
    class _FakeJwksClient:
        def get_signing_key_from_jwt(self, token: str) -> SimpleNamespace:
            del token
            return SimpleNamespace(key=public_key)

    monkeypatch.setattr(jwt_adapter, "_jwks_client", lambda jwks_url: _FakeJwksClient())


def test_auth0_adapter_accepts_valid_rs256_token(
    monkeypatch: pytest.MonkeyPatch,
    rsa_keys: tuple[object, object],
) -> None:
    private_key, public_key = rsa_keys
    _mock_jwks(monkeypatch, public_key)
    token = _rs256_token(private_key)

    principal = Auth0JwtAdapter(domain=_DOMAIN, audience=AUDIENCE).authenticate(token)

    assert principal.sub == "auth0|admin"
    assert principal.email == "admin@example.com"
    assert principal.roles == ["admin"]
    assert principal.permissions == ["admin:users"]
    assert principal.apps == ["usm"]
    assert principal.org_id == "org_local"


def test_auth0_adapter_rejects_wrong_issuer(
    monkeypatch: pytest.MonkeyPatch,
    rsa_keys: tuple[object, object],
) -> None:
    private_key, public_key = rsa_keys
    _mock_jwks(monkeypatch, public_key)
    token = _rs256_token(private_key, iss="https://other.auth0.com/")

    with pytest.raises(Auth0JwtError, match="Invalid Auth0 token"):
        Auth0JwtAdapter(domain=_DOMAIN, audience=AUDIENCE).authenticate(token)


def test_auth0_adapter_rejects_wrong_audience(
    monkeypatch: pytest.MonkeyPatch,
    rsa_keys: tuple[object, object],
) -> None:
    private_key, public_key = rsa_keys
    _mock_jwks(monkeypatch, public_key)
    token = _rs256_token(private_key, aud="https://api.other.local")

    with pytest.raises(Auth0JwtError, match="Invalid Auth0 token"):
        Auth0JwtAdapter(domain=_DOMAIN, audience=AUDIENCE).authenticate(token)


def test_auth0_adapter_rejects_hs256_algorithm(
    rsa_keys: tuple[object, object],
) -> None:
    del rsa_keys
    token = jwt.encode(
        _claims(),
        "not-an-rsa-key-with-enough-length",
        algorithm="HS256",
    )

    with pytest.raises(Auth0JwtError, match="Invalid Auth0 token"):
        Auth0JwtAdapter(domain=_DOMAIN, audience=AUDIENCE).authenticate(token)


def test_auth0_adapter_rejects_missing_required_claim(
    monkeypatch: pytest.MonkeyPatch,
    rsa_keys: tuple[object, object],
) -> None:
    private_key, public_key = rsa_keys
    _mock_jwks(monkeypatch, public_key)
    payload = _claims()
    del payload["sub"]
    token = jwt.encode(
        payload,
        private_key,
        algorithm="RS256",
        headers={"kid": "test-key"},
    )

    with pytest.raises(Auth0JwtError, match="Invalid Auth0 token"):
        Auth0JwtAdapter(domain=_DOMAIN, audience=AUDIENCE).authenticate(token)


def test_auth0_adapter_rejects_expired_token(
    monkeypatch: pytest.MonkeyPatch,
    rsa_keys: tuple[object, object],
) -> None:
    private_key, public_key = rsa_keys
    _mock_jwks(monkeypatch, public_key)
    token = _rs256_token(
        private_key,
        exp=datetime.now(UTC) - timedelta(minutes=1),
    )

    with pytest.raises(Auth0JwtError, match="Invalid Auth0 token"):
        Auth0JwtAdapter(domain=_DOMAIN, audience=AUDIENCE).authenticate(token)


def test_auth0_adapter_rejects_jwks_lookup_failure(
    monkeypatch: pytest.MonkeyPatch,
    rsa_keys: tuple[object, object],
) -> None:
    private_key, _public_key = rsa_keys
    token = _rs256_token(private_key)

    class _FailingJwksClient:
        def get_signing_key_from_jwt(self, unused_token: str) -> SimpleNamespace:
            del unused_token
            raise jwt.PyJWKClientError("JWKS lookup failed")

    monkeypatch.setattr(
        jwt_adapter,
        "_jwks_client",
        lambda jwks_url: _FailingJwksClient(),
    )

    with pytest.raises(Auth0JwtError, match="Invalid Auth0 token"):
        Auth0JwtAdapter(domain=_DOMAIN, audience=AUDIENCE).authenticate(token)


def test_auth0_adapter_rejects_invalid_claim_mapping(
    monkeypatch: pytest.MonkeyPatch,
    rsa_keys: tuple[object, object],
) -> None:
    private_key, public_key = rsa_keys
    _mock_jwks(monkeypatch, public_key)
    token = _rs256_token(private_key, **{CLAIM_ROLES: "admin"})

    with pytest.raises(Auth0JwtError, match="Invalid https://elaiz.app/roles claim"):
        Auth0JwtAdapter(domain=_DOMAIN, audience=AUDIENCE).authenticate(token)


def test_auth0_adapter_rejects_blank_domain() -> None:
    with pytest.raises(Auth0JwtError, match="Auth0 authentication is not configured"):
        Auth0JwtAdapter(domain="", audience=AUDIENCE).authenticate("token")
