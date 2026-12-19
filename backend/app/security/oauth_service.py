"""
Standards-Compliant Google OAuth 2.0 / OIDC and Sign in with Apple Verification.
Enforces state, nonce, PKCE (Google), ES256 client secret (Apple), and ID token verification.
Never auto-links existing password accounts solely by matching email.
"""
import base64
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlencode

import httpx
import jwt
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from app.config import get_settings

APPLE_JWKS_URL = "https://appleid.apple.com/auth/keys"
_APPLE_JWK_CLIENT: Optional[jwt.PyJWKClient] = None


def _get_apple_jwk_client() -> jwt.PyJWKClient:
    global _APPLE_JWK_CLIENT
    if _APPLE_JWK_CLIENT is None:
        _APPLE_JWK_CLIENT = jwt.PyJWKClient(APPLE_JWKS_URL)
    return _APPLE_JWK_CLIENT


def is_google_configured() -> bool:
    s = get_settings()
    return bool(s.GOOGLE_CLIENT_ID and s.GOOGLE_CLIENT_SECRET)


def is_apple_configured() -> bool:
    s = get_settings()
    return bool(s.APPLE_SERVICES_ID and s.APPLE_TEAM_ID and s.APPLE_KEY_ID and s.APPLE_PRIVATE_KEY_PEM)


def generate_pkce_pair() -> Tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def build_google_authorize_url(*, state: str, nonce: str, code_challenge: str) -> str:
    s = get_settings()
    params = {
        "client_id": s.GOOGLE_CLIENT_ID,
        "redirect_uri": s.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "access_type": "online",
        "prompt": "select_account",
    }
    return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"


async def exchange_google_code(*, code: str, code_verifier: str) -> Dict[str, Any]:
    s = get_settings()
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": s.GOOGLE_CLIENT_ID,
                "client_secret": s.GOOGLE_CLIENT_SECRET,
                "redirect_uri": s.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
                "code_verifier": code_verifier,
            },
        )
        resp.raise_for_status()
        return resp.json()


def verify_google_id_token(raw_id_token: str, *, expected_nonce: str) -> Dict[str, Any]:
    s = get_settings()
    if not s.GOOGLE_CLIENT_ID:
        raise ValueError("Google OAuth is not configured.")
    claims = google_id_token.verify_oauth2_token(
        raw_id_token,
        google_requests.Request(),
        audience=s.GOOGLE_CLIENT_ID,
    )
    if claims.get("iss") not in ("https://accounts.google.com", "accounts.google.com"):
        raise ValueError("Invalid Google token issuer.")
    if claims.get("nonce") != expected_nonce:
        raise ValueError("Invalid Google OIDC nonce.")
    if not claims.get("sub"):
        raise ValueError("Missing Google subject identifier.")
    return {
        "provider": "google",
        "issuer": claims["iss"],
        "subject": claims["sub"],
        "email": (claims.get("email") or "").strip().lower() or None,
        "email_verified": bool(claims.get("email_verified", False)),
        "name": claims.get("name") or "",
    }


def generate_apple_client_secret() -> str:
    s = get_settings()
    if not is_apple_configured():
        raise ValueError("Apple Sign-In is not configured.")
    now = datetime.now(timezone.utc)
    pem = (s.APPLE_PRIVATE_KEY_PEM or "").replace("\\n", "\n")
    payload = {
        "iss": s.APPLE_TEAM_ID,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=5)).timestamp()),
        "aud": "https://appleid.apple.com",
        "sub": s.APPLE_SERVICES_ID,
    }
    return jwt.encode(payload, pem, algorithm="ES256", headers={"kid": s.APPLE_KEY_ID})


def build_apple_authorize_url(*, state: str, nonce: str) -> str:
    s = get_settings()
    nonce_hash = hashlib.sha256(nonce.encode("utf-8")).hexdigest()
    params = {
        "client_id": s.APPLE_SERVICES_ID,
        "redirect_uri": s.APPLE_REDIRECT_URI,
        "response_type": "code",
        "response_mode": "form_post",
        "scope": "name email",
        "state": state,
        "nonce": nonce_hash,
    }
    return f"https://appleid.apple.com/auth/authorize?{urlencode(params)}"


async def exchange_apple_code(*, code: str) -> Dict[str, Any]:
    s = get_settings()
    client_secret = generate_apple_client_secret()
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            "https://appleid.apple.com/auth/token",
            data={
                "client_id": s.APPLE_SERVICES_ID,
                "client_secret": client_secret,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": s.APPLE_REDIRECT_URI,
            },
        )
        resp.raise_for_status()
        return resp.json()


def verify_apple_id_token(raw_id_token: str, *, expected_nonce: str) -> Dict[str, Any]:
    s = get_settings()
    if not s.APPLE_SERVICES_ID:
        raise ValueError("Apple Sign-In is not configured.")
    jwk_client = _get_apple_jwk_client()
    signing_key = jwk_client.get_signing_key_from_jwt(raw_id_token)
    claims = jwt.decode(
        raw_id_token,
        signing_key.key,
        algorithms=["RS256"],
        audience=s.APPLE_SERVICES_ID,
        issuer="https://appleid.apple.com",
        options={"require": ["exp", "iss", "aud", "sub"]},
    )
    expected_hash = hashlib.sha256(expected_nonce.encode("utf-8")).hexdigest()
    token_nonce = claims.get("nonce")
    if token_nonce not in (expected_nonce, expected_hash):
        raise ValueError("Invalid Apple OIDC nonce.")
    return {
        "provider": "apple",
        "issuer": claims["iss"],
        "subject": claims["sub"],
        "email": (claims.get("email") or "").strip().lower() or None,
        "email_verified": str(claims.get("email_verified", "false")).lower() in ("true", "1"),
        "is_private_email": str(claims.get("is_private_email", "false")).lower() in ("true", "1"),
    }
