import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.database.session import AsyncSessionLocal
from app.main import app
from app.models.auth import AuthActionToken, ExternalIdentity, User, UserSession, WorkspaceInvitation
from app.security.email_service import hash_action_token
from app.security.provisioning import provision_user_and_workspace
from app.security.rate_limiter import rate_limiter

TEST_PW = "AuroraGatewayTest!2026"


@pytest.mark.asyncio
async def test_capabilities_reflect_policy(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "AUTH_ALLOW_PUBLIC_REGISTRATION", False)
    monkeypatch.setattr(s, "AUTH_ALLOW_SELF_SERVICE_WORKSPACE", False)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        res = await ac.get("/api/v1/auth/capabilities")
        assert res.status_code == 200
        body = res.json()
        assert body["public_registration_enabled"] is False
        assert body["self_service_workspace_enabled"] is False
        assert body["smtp_configured"] is False


@pytest.mark.asyncio
async def test_registration_blocked_when_policy_disabled(monkeypatch):
    rate_limiter.reset()
    s = get_settings()
    monkeypatch.setattr(s, "AUTH_ALLOW_PUBLIC_REGISTRATION", False)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        res = await ac.post(
            "/api/v1/auth/register",
            json={"full_name": "Blocked User", "email": f"blocked_{uuid.uuid4().hex[:8]}@aurora.local", "password": TEST_PW},
        )
        assert res.status_code == 403


@pytest.mark.asyncio
async def test_email_registration_verification_and_login_flow(monkeypatch):
    rate_limiter.reset()
    s = get_settings()
    monkeypatch.setattr(s, "AUTH_ALLOW_PUBLIC_REGISTRATION", True)
    monkeypatch.setattr(s, "AUTH_ALLOW_SELF_SERVICE_WORKSPACE", True)

    email = f"reg_{uuid.uuid4().hex[:8]}@aurora.local"
    captured_tokens = []

    def _capture_send(to_email, subject, text_body):
        captured_tokens.append(text_body)
        return {"delivered": False, "reason": "smtp_not_configured"}

    with patch("app.api.v1.endpoints.auth_gateway.send_auth_email", side_effect=_capture_send):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            # 1. Register
            reg = await ac.post(
                "/api/v1/auth/register",
                json={"full_name": "Gateway Tester", "email": email.upper(), "password": TEST_PW},
            )
            assert reg.status_code in (200, 201), reg.text
            assert reg.json()["status"] == "verification_required"
            assert reg.json()["email_delivered"] is False

            # 2. Duplicate registration returns 409
            dup = await ac.post(
                "/api/v1/auth/register",
                json={"full_name": "Gateway Tester", "email": email, "password": TEST_PW},
            )
            assert dup.status_code == 409

            # 3. Unverified user cannot log in
            unverified_login = await ac.post(
                "/api/v1/auth/login",
                json={"email": email, "password": TEST_PW},
            )
            assert unverified_login.status_code == 403
            assert "verification" in unverified_login.json()["detail"].lower()

            # Extract raw verification token from email body
            assert len(captured_tokens) == 1
            raw_token = captured_tokens[0].split("token=")[-1].split()[0].strip()

            # 4. Verify email succeeds once
            ver = await ac.post("/api/v1/auth/verify-email", json={"token": raw_token})
            assert ver.status_code == 200, ver.text
            assert ver.json()["status"] == "verified"

            # 5. Reusing verification token fails
            reuse = await ac.post("/api/v1/auth/verify-email", json={"token": raw_token})
            assert reuse.status_code == 400

            # 6. Login succeeds and enters onboarding (0 workspaces)
            login_res = await ac.post("/api/v1/auth/login", json={"email": email, "password": TEST_PW})
            assert login_res.status_code == 200, login_res.text
            assert login_res.json()["onboarding_required"] is True
            assert "aurora_onboarding_token" in ac.cookies

            # 7. Onboarding creates workspace when allowed
            ws_res = await ac.post(
                "/api/v1/auth/onboarding/create-workspace",
                json={"name": f"My WS {uuid.uuid4().hex[:6]}"},
            )
            assert ws_res.status_code == 200, ws_res.text
            assert "access_token" in ws_res.json()
            assert ws_res.json()["context"]["role"] == "admin"


@pytest.mark.asyncio
async def test_expired_verification_token_rejected():
    async with AsyncSessionLocal() as db:
        email = f"exp_{uuid.uuid4().hex[:8]}@aurora.local"
        u = User(
            email=email,
            full_name="Expired Token User",
            password_hash="x",
            is_active=True,
            is_system_admin=False,
            email_verified=False,
        )
        db.add(u)
        await db.flush()
        raw_tok = f"tok_{uuid.uuid4().hex}"
        db.add(
            AuthActionToken(
                user_id=u.id,
                purpose="verify_email",
                token_hash=hash_action_token(raw_tok),
                expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
            )
        )
        await db.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        res = await ac.post("/api/v1/auth/verify-email", json={"token": raw_tok})
        assert res.status_code == 400


@pytest.mark.asyncio
async def test_password_reset_revokes_active_sessions():
    rate_limiter.reset()
    email = f"reset_{uuid.uuid4().hex[:8]}@aurora.local"
    ws_slug = f"ws-rst-{uuid.uuid4().hex[:6]}"
    async with AsyncSessionLocal() as db:
        await provision_user_and_workspace(
            db,
            email=email,
            full_name="Reset User",
            password=TEST_PW,
            workspace_slug=ws_slug,
            workspace_name="Reset Workspace",
            role="analyst",
            grant_olist_dataset=True,
        )

    captured_reset = []

    def _capture_reset(to_email, subject, text_body):
        captured_reset.append(text_body)
        return {"delivered": False, "reason": "smtp_not_configured"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # 1. Login to create active session
        login_res = await ac.post("/api/v1/auth/login", json={"email": email, "password": TEST_PW, "workspace_slug": ws_slug})
        assert login_res.status_code == 200
        old_token = login_res.json()["access_token"]

        me_before = await ac.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"})
        assert me_before.status_code == 200

        # 2. Forgot password (non-enumerating)
        with patch("app.api.v1.endpoints.auth_gateway.send_auth_email", side_effect=_capture_reset):
            fp = await ac.post("/api/v1/auth/forgot-password", json={"email": email})
            assert fp.status_code == 200
            fp_unknown = await ac.post("/api/v1/auth/forgot-password", json={"email": "nobody@aurora.local"})
            assert fp_unknown.status_code == 200
            assert fp.json()["message"] == fp_unknown.json()["message"]

        raw_tok = captured_reset[0].split("token=")[-1].split()[0].strip()

        # 3. Reset password
        new_pw = "NewAuroraPassword!2026"
        rp = await ac.post("/api/v1/auth/reset-password", json={"token": raw_tok, "new_password": new_pw})
        assert rp.status_code == 200, rp.text

        # 4. Old session token is revoked
        me_after = await ac.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"})
        assert me_after.status_code == 401

        # 5. Old password fails, new password works
        old_login = await ac.post("/api/v1/auth/login", json={"email": email, "password": TEST_PW, "workspace_slug": ws_slug})
        assert old_login.status_code == 401
        new_login = await ac.post("/api/v1/auth/login", json={"email": email, "password": new_pw, "workspace_slug": ws_slug})
        assert new_login.status_code == 200


@pytest.mark.asyncio
async def test_google_oauth_callback_and_no_auto_link(monkeypatch):
    rate_limiter.reset()
    s = get_settings()
    monkeypatch.setattr(s, "AUTH_ALLOW_PUBLIC_REGISTRATION", True)
    monkeypatch.setattr(s, "GOOGLE_CLIENT_ID", "test-google-client")
    monkeypatch.setattr(s, "GOOGLE_CLIENT_SECRET", "test-google-secret")
    monkeypatch.setattr(s, "GOOGLE_REDIRECT_URI", "http://test/api/v1/auth/oauth/google/callback")

    # Seed existing password account to test 409 no-auto-link
    existing_email = f"existing_g_{uuid.uuid4().hex[:8]}@aurora.local"
    async with AsyncSessionLocal() as db:
        await provision_user_and_workspace(
            db,
            email=existing_email,
            full_name="Existing User",
            password=TEST_PW,
            workspace_slug=f"ws-g-{uuid.uuid4().hex[:6]}",
            workspace_name="Google Conflict WS",
            role="analyst",
        )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # 1. Start Google OAuth
        start = await ac.get("/api/v1/auth/oauth/google/start", follow_redirects=False)
        assert start.status_code in (302, 307)
        loc = start.headers["location"]
        state_param = loc.split("state=")[1].split("&")[0]

        # 2. Invalid state rejected
        bad_state = await ac.get("/api/v1/auth/oauth/google/callback?code=abc&state=invalid_state")
        assert bad_state.status_code == 400

        # 3. Valid state + existing password email -> 409 Conflict (no auto-linking)
        start_conflict = await ac.get("/api/v1/auth/oauth/google/start", follow_redirects=False)
        state_conflict = start_conflict.headers["location"].split("state=")[1].split("&")[0]
        with patch(
            "app.api.v1.endpoints.auth_gateway.exchange_google_code",
            new=AsyncMock(return_value={"id_token": "fake-id-token"}),
        ), patch(
            "app.api.v1.endpoints.auth_gateway.verify_google_id_token",
            return_value={
                "issuer": "https://accounts.google.com",
                "subject": f"sub_{uuid.uuid4().hex[:8]}",
                "email": existing_email,
                "email_verified": True,
                "name": "Existing User",
            },
        ):
            conflict = await ac.get(f"/api/v1/auth/oauth/google/callback?code=abc&state={state_conflict}")
            assert conflict.status_code == 409

        # 4. New Google user -> onboarding cookie issued
        start2 = await ac.get("/api/v1/auth/oauth/google/start", follow_redirects=False)
        state2 = start2.headers["location"].split("state=")[1].split("&")[0]
        new_google_email = f"new_g_{uuid.uuid4().hex[:8]}@gmail.com"
        with patch(
            "app.api.v1.endpoints.auth_gateway.exchange_google_code",
            new=AsyncMock(return_value={"id_token": "fake-id-token-2"}),
        ), patch(
            "app.api.v1.endpoints.auth_gateway.verify_google_id_token",
            return_value={
                "issuer": "https://accounts.google.com",
                "subject": f"sub_{uuid.uuid4().hex[:8]}",
                "email": new_google_email,
                "email_verified": True,
                "name": "New Google User",
            },
        ):
            ok = await ac.get(
                f"/api/v1/auth/oauth/google/callback?code=abc&state={state2}",
                follow_redirects=False,
            )
            assert ok.status_code in (302, 303, 307)
            assert "aurora_onboarding_token" in ok.cookies

        # 5. Invalid provider token -> 401
        start3 = await ac.get("/api/v1/auth/oauth/google/start", follow_redirects=False)
        state3 = start3.headers["location"].split("state=")[1].split("&")[0]
        with patch(
            "app.api.v1.endpoints.auth_gateway.exchange_google_code",
            new=AsyncMock(return_value={"id_token": "bad-token"}),
        ), patch(
            "app.api.v1.endpoints.auth_gateway.verify_google_id_token",
            side_effect=ValueError("Invalid Google ID token"),
        ):
            bad_tok = await ac.get(f"/api/v1/auth/oauth/google/callback?code=abc&state={state3}")
            assert bad_tok.status_code == 401


@pytest.mark.asyncio
async def test_apple_oauth_private_relay_and_csrf_exemption(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "AUTH_ALLOW_PUBLIC_REGISTRATION", True)
    monkeypatch.setattr(s, "APPLE_SERVICES_ID", "com.aurora.service")
    monkeypatch.setattr(s, "APPLE_TEAM_ID", "TEAM123")
    monkeypatch.setattr(s, "APPLE_KEY_ID", "KEY123")
    monkeypatch.setattr(s, "APPLE_PRIVATE_KEY_PEM", "dummy-key")
    monkeypatch.setattr(s, "APPLE_REDIRECT_URI", "http://test/api/v1/auth/oauth/apple/callback")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        start = await ac.get("/api/v1/auth/oauth/apple/start", follow_redirects=False)
        assert start.status_code in (302, 307)
        state_param = start.headers["location"].split("state=")[1].split("&")[0]

        relay_email = f"{uuid.uuid4().hex[:8]}@privaterelay.appleid.com"
        with patch(
            "app.api.v1.endpoints.auth_gateway.exchange_apple_code",
            new=AsyncMock(return_value={"id_token": "apple-id-tok"}),
        ), patch(
            "app.api.v1.endpoints.auth_gateway.verify_apple_id_token",
            return_value={
                "issuer": "https://appleid.apple.com",
                "subject": f"apple_sub_{uuid.uuid4().hex[:8]}",
                "email": relay_email,
                "email_verified": True,
            },
        ):
            # Simulate cross-origin form_post from appleid.apple.com even with a stale cookie
            res = await ac.post(
                "/api/v1/auth/oauth/apple/callback",
                data={"code": "apple_code", "state": state_param},
                headers={"Origin": "https://appleid.apple.com"},
                cookies={"aurora_access_token": "stale_cookie"},
                follow_redirects=False,
            )
            assert res.status_code == 303
            assert "aurora_onboarding_token" in res.cookies


@pytest.mark.asyncio
async def test_workspace_invitation_and_rbac_isolation(monkeypatch):
    rate_limiter.reset()
    s = get_settings()
    monkeypatch.setattr(s, "AUTH_ALLOW_PUBLIC_REGISTRATION", True)
    monkeypatch.setattr(s, "AUTH_ALLOW_SELF_SERVICE_WORKSPACE", False)

    admin_email = f"inv_admin_{uuid.uuid4().hex[:8]}@aurora.local"
    analyst_email = f"inv_analyst_{uuid.uuid4().hex[:8]}@aurora.local"
    invited_email = f"invited_{uuid.uuid4().hex[:8]}@aurora.local"
    ws_slug = f"ws-inv-{uuid.uuid4().hex[:6]}"

    async with AsyncSessionLocal() as db:
        await provision_user_and_workspace(
            db,
            email=admin_email,
            full_name="Invite Admin",
            password=TEST_PW,
            workspace_slug=ws_slug,
            workspace_name="Invite Workspace",
            role="admin",
        )
        await provision_user_and_workspace(
            db,
            email=analyst_email,
            full_name="NonAdmin Analyst",
            password=TEST_PW,
            workspace_slug=ws_slug,
            workspace_name="Invite Workspace",
            role="analyst",
        )
        # Create verified invited user with 0 workspaces
        db.add(
            User(
                email=invited_email,
                full_name="Invited User",
                password_hash=User.__table__.c.password_hash.type.python_type if False else __import__("app.security.passwords", fromlist=["hash_password"]).hash_password(TEST_PW),
                is_active=True,
                is_system_admin=False,
                email_verified=True,
            )
        )
        await db.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # 1. Analyst cannot issue invitation (403)
        analyst_login = await ac.post("/api/v1/auth/login", json={"email": analyst_email, "password": TEST_PW, "workspace_slug": ws_slug})
        analyst_hdr = {"Authorization": f"Bearer {analyst_login.json()['access_token']}"}
        deny_inv = await ac.post("/api/v1/auth/invitations", json={"invited_email": invited_email, "role": "viewer"}, headers=analyst_hdr)
        assert deny_inv.status_code == 403

        # 2. Admin issues invitation
        admin_login = await ac.post("/api/v1/auth/login", json={"email": admin_email, "password": TEST_PW, "workspace_slug": ws_slug})
        admin_hdr = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
        inv_res = await ac.post("/api/v1/auth/invitations", json={"invited_email": invited_email, "role": "analyst"}, headers=admin_hdr)
        assert inv_res.status_code == 200, inv_res.text
        inv_token = inv_res.json()["invitation_token"]

        # 3. Invited user logs in -> onboarding_required
        inv_user_ac = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        async with inv_user_ac:
            l_res = await inv_user_ac.post("/api/v1/auth/login", json={"email": invited_email, "password": TEST_PW})
            assert l_res.status_code == 200
            assert l_res.json()["onboarding_required"] is True

            # Self-service workspace creation blocked by policy
            deny_self = await inv_user_ac.post("/api/v1/auth/onboarding/create-workspace", json={"name": "Rogue WS"})
            assert deny_self.status_code == 403

            # Accept invitation succeeds and enters workspace as analyst
            acc = await inv_user_ac.post("/api/v1/auth/onboarding/accept-invite", json={"token": inv_token})
            assert acc.status_code == 200, acc.text
            assert acc.json()["context"]["workspace_slug"] == ws_slug
            assert acc.json()["context"]["role"] == "analyst"


@pytest.mark.asyncio
async def test_rate_limiting_and_csrf_protection(monkeypatch):
    rate_limiter.reset()
    s = get_settings()
    monkeypatch.setattr(s, "AUTH_ALLOW_PUBLIC_REGISTRATION", True)
    monkeypatch.setattr(s, "RATE_LIMIT_REGISTER_PER_MIN", 2)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # CSRF blocks cross-origin POST with cookie
        csrf_res = await ac.post(
            "/api/v1/auth/forgot-password",
            json={"email": "test@aurora.local"},
            headers={"Origin": "https://evil.example.com"},
            cookies={"aurora_access_token": "some_cookie"},
        )
        assert csrf_res.status_code == 403

        # Rate limiting blocks 3rd registration attempt
        email = f"rl_{uuid.uuid4().hex[:8]}@aurora.local"
        for i in range(2):
            await ac.post("/api/v1/auth/register", json={"full_name": "RL", "email": email, "password": TEST_PW})
        r3 = await ac.post("/api/v1/auth/register", json={"full_name": "RL", "email": email, "password": TEST_PW})
        assert r3.status_code == 429


@pytest.mark.asyncio
async def test_oauth_browser_binding_csrf_replay_and_concurrency(monkeypatch):
    import asyncio
    from app.models.auth import OAuthStateRecord
    from app.security.email_service import hash_action_token

    rate_limiter.reset()
    s = get_settings()
    monkeypatch.setattr(s, "AUTH_ALLOW_PUBLIC_REGISTRATION", True)
    monkeypatch.setattr(s, "GOOGLE_CLIENT_ID", "test-google-client")
    monkeypatch.setattr(s, "GOOGLE_CLIENT_SECRET", "test-google-secret")
    monkeypatch.setattr(s, "GOOGLE_REDIRECT_URI", "http://test/api/v1/auth/oauth/google/callback")

    # 1. Login CSRF: victim browser without binding cookie cannot consume attacker's state
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as attacker_ac:
        start = await attacker_ac.get("/api/v1/auth/oauth/google/start", follow_redirects=False)
        assert start.status_code == 302
        assert "aurora_oauth_binding" in start.cookies
        attacker_state = start.headers["location"].split("state=")[1].split("&")[0]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as victim_ac:
        no_cookie = await victim_ac.get(f"/api/v1/auth/oauth/google/callback?code=abc&state={attacker_state}")
        assert no_cookie.status_code == 400
        assert "binding" in no_cookie.json()["detail"].lower()

        # Cross-browser mismatched binding cookie is rejected AND burns the state
        victim_ac.cookies.set("aurora_oauth_binding", "wrong_binding_value", path="/api/v1/auth/oauth/google")
        mismatch = await victim_ac.get(f"/api/v1/auth/oauth/google/callback?code=abc&state={attacker_state}")
        assert mismatch.status_code == 400

    # Even attacker cannot replay the burned state
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as attacker_ac2:
        replay = await attacker_ac2.get(f"/api/v1/auth/oauth/google/callback?code=abc&state={attacker_state}")
        assert replay.status_code == 400

    # 2. Expired OAuth state rejected
    exp_state = f"exp_st_{uuid.uuid4().hex}"
    exp_bind = f"exp_bd_{uuid.uuid4().hex}"
    async with AsyncSessionLocal() as db:
        db.add(
            OAuthStateRecord(
                state=exp_state,
                provider="google",
                nonce="n1",
                browser_binding_hash=hash_action_token(exp_bind),
                expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
            )
        )
        await db.commit()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac_exp:
        ac_exp.cookies.set("aurora_oauth_binding", exp_bind, path="/api/v1/auth/oauth/google")
        exp_res = await ac_exp.get(f"/api/v1/auth/oauth/google/callback?code=abc&state={exp_state}")
        assert exp_res.status_code == 400

    # 3. Concurrent state consumption: only 1 of 2 parallel callbacks succeeds
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac_conc:
        s_conc = await ac_conc.get("/api/v1/auth/oauth/google/start", follow_redirects=False)
        st_conc = s_conc.headers["location"].split("state=")[1].split("&")[0]
        binding_val = s_conc.cookies.get("aurora_oauth_binding")

        with patch(
            "app.api.v1.endpoints.auth_gateway.exchange_google_code",
            new=AsyncMock(return_value={"id_token": "conc-tok"}),
        ), patch(
            "app.api.v1.endpoints.auth_gateway.verify_google_id_token",
            return_value={
                "issuer": "https://accounts.google.com",
                "subject": f"sub_conc_{uuid.uuid4().hex[:8]}",
                "email": f"conc_{uuid.uuid4().hex[:8]}@gmail.com",
                "email_verified": True,
                "name": "Concurrent User",
            },
        ):
            async def _hit():
                async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
                    c.cookies.set("aurora_oauth_binding", binding_val, path="/api/v1/auth/oauth/google")
                    return await c.get(f"/api/v1/auth/oauth/google/callback?code=abc&state={st_conc}", follow_redirects=False)

            r1, r2 = await asyncio.gather(_hit(), _hit())
            statuses = sorted([r1.status_code, r2.status_code])
            assert statuses == [302, 400], f"Expected [302, 400], got {statuses}"


@pytest.mark.asyncio
async def test_invitation_expiry_reuse_wrong_email_and_concurrency(monkeypatch):
    import asyncio
    from app.security.passwords import hash_password
    from app.security.email_service import hash_action_token

    rate_limiter.reset()
    s = get_settings()
    monkeypatch.setattr(s, "AUTH_ALLOW_SELF_SERVICE_WORKSPACE", False)

    admin_email = f"inv2_admin_{uuid.uuid4().hex[:8]}@aurora.local"
    target_email = f"inv2_target_{uuid.uuid4().hex[:8]}@aurora.local"
    other_email = f"inv2_other_{uuid.uuid4().hex[:8]}@aurora.local"
    ws_slug = f"ws-inv2-{uuid.uuid4().hex[:6]}"

    async with AsyncSessionLocal() as db:
        from app.models.auth import Workspace

        await provision_user_and_workspace(
            db,
            email=admin_email,
            full_name="Inv2 Admin",
            password=TEST_PW,
            workspace_slug=ws_slug,
            workspace_name="Inv2 Workspace",
            role="admin",
        )
        ws = (await db.execute(select(Workspace).where(Workspace.slug == ws_slug))).scalar_one()
        for em in (target_email, other_email):
            db.add(
                User(
                    email=em,
                    full_name="Invitee",
                    password_hash=hash_password(TEST_PW),
                    is_active=True,
                    is_system_admin=False,
                    email_verified=True,
                )
            )
        # Seed an expired invitation
        expired_tok = f"exp_inv_{uuid.uuid4().hex}"
        db.add(
            WorkspaceInvitation(
                workspace_id=ws.id,
                invited_email=target_email,
                role="analyst",
                token_hash=hash_action_token(expired_tok),
                expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
            )
        )
        await db.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as admin_ac:
        a_login = await admin_ac.post("/api/v1/auth/login", json={"email": admin_email, "password": TEST_PW, "workspace_slug": ws_slug})
        hdr = {"Authorization": f"Bearer {a_login.json()['access_token']}"}
        # Invalid role rejected
        bad_role = await admin_ac.post("/api/v1/auth/invitations", json={"invited_email": target_email, "role": "superadmin"}, headers=hdr)
        assert bad_role.status_code == 400
        # Valid invitation issued
        inv = await admin_ac.post("/api/v1/auth/invitations", json={"invited_email": target_email, "role": "analyst"}, headers=hdr)
        assert inv.status_code == 200
        live_tok = inv.json()["invitation_token"]

    # Wrong recipient rejected (403)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as other_ac:
        await other_ac.post("/api/v1/auth/login", json={"email": other_email, "password": TEST_PW})
        wrong_res = await other_ac.post("/api/v1/auth/onboarding/accept-invite", json={"token": live_tok})
        assert wrong_res.status_code == 403

    # Expired invitation rejected (400)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as target_ac:
        await target_ac.post("/api/v1/auth/login", json={"email": target_email, "password": TEST_PW})
        exp_res = await target_ac.post("/api/v1/auth/onboarding/accept-invite", json={"token": expired_tok})
        assert exp_res.status_code == 400

        # Concurrent redemption: only 1 succeeds
        ob_cookie = target_ac.cookies.get("aurora_onboarding_token")

        async def _accept():
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
                c.cookies.set("aurora_onboarding_token", ob_cookie)
                return await c.post("/api/v1/auth/onboarding/accept-invite", json={"token": live_tok})

        r1, r2 = await asyncio.gather(_accept(), _accept())
        assert sorted([r1.status_code, r2.status_code]) == [200, 400]

        # Reused invitation rejected (400)
        reuse_res = await target_ac.post("/api/v1/auth/onboarding/accept-invite", json={"token": live_tok})
        assert reuse_res.status_code == 400


def test_partial_provider_config_rejected_in_staging(monkeypatch):
    from app.config import Settings

    s = Settings(
        ENVIRONMENT="staging",
        DEBUG=False,
        AUTH_SECRET_KEY="x" * 40,
        GEMINI_API_KEY="dummy-gemini-key-placeholder-12345",
        POSTGRES_APP_USER="aurora_app",
        POSTGRES_APP_PASSWORD="strong_app_password_123",
        POSTGRES_ANALYTICS_USER="aurora_analytics",
        POSTGRES_ANALYTICS_PASSWORD="strong_analytics_password_123",
        GOOGLE_CLIENT_ID="only-client-id",
        GOOGLE_CLIENT_SECRET=None,
    )
    with pytest.raises(RuntimeError, match="Partial Google OAuth"):
        s.validate_production_safety()

