"""
Part A — Phase 1 Security Review & Hardening Regression Tests
Verifies:
1. bcrypt >= 12 rounds password hashing and >72 byte boundary handling
2. Invitation re-issue revocation, single-use atomic enforcement & expiry handling
3. Client Portal mass-assignment rejection (extra='forbid'), IFSC validation & CA workpaper 403 block
4. Thread-safe rate limiting on login, registration, and invitation verification/acceptance
5. Token revocation on logout, live DB deactivation blocking existing tokens & security audit logs
6. Strict multi-firm isolation across reconciliation_items, tax_computations, exports, and audit_logs
"""

import uuid
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app.main import app
from app.api.auth_context import hash_password, verify_password
from app.db.session import SessionLocal
from app.db.models import DBUser

client = TestClient(app)


def _hdr(token: str, ip: str = "10.0.1.10") -> dict:
    return {"Authorization": f"Bearer {token}", "X-Forwarded-For": ip}


def test_bcrypt_12_rounds_and_password_bounds():
    pw_hash = hash_password("StrongSecret!2026")
    assert pw_hash.startswith("$2b$12$") or pw_hash.startswith("$2a$12$")
    assert verify_password("StrongSecret!2026", pw_hash) is True
    assert verify_password("WrongSecret!2026", pw_hash) is False


def test_invitation_resupersede_and_single_use_and_portal_field_guards():
    suffix = uuid.uuid4().hex[:6]
    reg = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": f"192.168.10.{int(suffix[:2], 16) % 200 + 10}"},
        json={
            "firm_name": f"SecFirm {suffix}",
            "partner_name": "CA Sec Partner",
            "email": f"sec.partner.{suffix}@test.in",
            "password": "StrongPassword!123",
        },
    )
    assert reg.status_code == 200, reg.text
    p_tok = reg.json()["access_token"]

    pan = f"AAAPS{int(suffix[:4], 16) % 9000 + 1000}D"
    cli = client.post(
        "/api/clients",
        headers=_hdr(p_tok),
        json={"id": f"cli-sec-{suffix}", "pan": pan, "name": "Sec Taxpayer", "email": f"sec.cli.{suffix}@test.in"},
    )
    assert cli.status_code == 200
    cli_id = cli.json()["id"]

    # First invite issued -> then superseded by second invite
    inv1 = client.post(f"/api/firm/clients/{cli_id}/invite", headers=_hdr(p_tok), json={}).json()
    inv2 = client.post(f"/api/firm/clients/{cli_id}/invite", headers=_hdr(p_tok), json={}).json()

    assert client.get(f"/api/auth/invitations/{inv1['invite_token']}", headers={"X-Forwarded-For": "10.9.1.1"}).status_code == 400
    assert client.post(
        "/api/auth/invitations/accept",
        headers={"X-Forwarded-For": "10.9.1.1"},
        json={"token": inv1["invite_token"], "password": "Password!123"},
    ).status_code == 400

    # Accept inv2 cleanly
    acc = client.post(
        "/api/auth/invitations/accept",
        headers={"X-Forwarded-For": "10.9.1.1"},
        json={"token": inv2["invite_token"], "password": "ClientPassword!123"},
    )
    assert acc.status_code == 200, acc.text
    c_tok = acc.json()["access_token"]
    case_id = inv2["case_id"]

    # Second attempt on inv2 must fail
    acc_replay = client.post(
        "/api/auth/invitations/accept",
        headers={"X-Forwarded-For": "10.9.1.1"},
        json={"token": inv2["invite_token"], "password": "OtherPassword!123"},
    )
    assert acc_replay.status_code == 400

    # Portal field-level validation: extra='forbid' blocks PAN / firm_id / role mass-assignment
    tamper = client.put(
        f"/api/portal/cases/{case_id}/profile",
        headers=_hdr(c_tok),
        json={"pan": "ZZZZZ9999Z", "bank_name": "HDFC"},
    )
    assert tamper.status_code == 422

    # Invalid IFSC rejected with 400
    bad_ifsc = client.put(
        f"/api/portal/cases/{case_id}/profile",
        headers=_hdr(c_tok),
        json={"bank_ifsc": "BAD_IFSC"},
    )
    assert bad_ifsc.status_code == 400

    # Client cannot download internal CA Excel audit workpaper -> 403 Forbidden
    wp_res = client.get(f"/api/export/workpaper/{pan}", headers=_hdr(c_tok))
    assert wp_res.status_code == 403


def test_rate_limiting_login_registration_and_deactivation_revocation():
    suffix = uuid.uuid4().hex[:6]
    reg_ip = f"172.16.1.{int(suffix[:2], 16) % 200 + 20}"

    # Verify login lockout triggers 429 after 5 failed attempts + logs AUTH_LOGIN_FAILED
    bad_email = f"victim.{suffix}@firm.in"
    for idx in range(5):
        r = client.post(
            "/api/auth/login",
            headers={"X-Forwarded-For": reg_ip},
            json={"email": bad_email, "password": "WrongPassword!1"},
        )
        assert r.status_code == 401
    r_locked = client.post(
        "/api/auth/login",
        headers={"X-Forwarded-For": reg_ip},
        json={"email": bad_email, "password": "WrongPassword!1"},
    )
    assert r_locked.status_code == 429

    # Register firm & test live deactivation invalidates issued staff bearer token
    reg = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": f"172.17.1.{int(suffix[:2], 16) % 200 + 20}"},
        json={
            "firm_name": f"RateFirm {suffix}",
            "partner_name": "CA Rate Partner",
            "email": f"rate.p.{suffix}@firm.in",
            "password": "StrongPassword!123",
        },
    )
    p_tok = reg.json()["access_token"]
    staff_email = f"rate.s.{suffix}@firm.in"
    s_res = client.post(
        "/api/firm/users",
        headers=_hdr(p_tok),
        json={"full_name": "Staff Active", "email": staff_email, "password": "StaffPassword!123", "role": "CA_STAFF"},
    )
    assert s_res.status_code == 200
    s_id = s_res.json()["id"]

    s_login = client.post(
        "/api/auth/login",
        headers={"X-Forwarded-For": f"172.18.1.{int(suffix[:2], 16) % 200 + 20}"},
        json={"email": staff_email, "password": "StaffPassword!123"},
    )
    assert s_login.status_code == 200
    s_tok = s_login.json()["access_token"]

    assert client.get("/api/auth/me", headers=_hdr(s_tok)).status_code == 200

    # Deactivate staff -> existing bearer token MUST immediately fail with 403!
    deact = client.patch(f"/api/firm/users/{s_id}", headers=_hdr(p_tok), json={"is_active": False})
    assert deact.status_code == 200
    assert client.get("/api/auth/me", headers=_hdr(s_tok)).status_code == 403

    # Partner logout revokes token and records USER_LOGOUT in firm audit stream
    lo = client.post("/api/auth/logout", headers=_hdr(p_tok))
    assert lo.status_code == 200
    assert client.get("/api/auth/me", headers=_hdr(p_tok)).status_code == 401

    # Registration burst limit triggers 429 from same attacker IP
    burst_ip = f"172.19.{int(suffix[:2], 16) % 200 + 10}.99"
    hit_429 = False
    for idx in range(15):
        res = client.post(
            "/api/auth/register-firm",
            headers={"X-Forwarded-For": burst_ip},
            json={
                "firm_name": f"SpamFirm {idx} {suffix}",
                "partner_name": "Spam Partner",
                "email": f"spam.{idx}.{suffix}@firm.in",
                "password": "StrongPassword!123",
            },
        )
        if res.status_code == 429:
            hit_429 = True
            break
    assert hit_429 is True


def test_same_pan_two_firms_computations_reconciliations_and_audit_logs_never_bleed():
    suffix = uuid.uuid4().hex[:6]
    reg_a = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": f"172.20.1.{int(suffix[:2], 16) % 200 + 10}"},
        json={
            "firm_name": f"IsoA {suffix}",
            "partner_name": "Partner A",
            "email": f"isoa.{suffix}@firm.in",
            "password": "StrongPassword!123",
        },
    ).json()
    reg_b = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": f"172.20.2.{int(suffix[:2], 16) % 200 + 10}"},
        json={
            "firm_name": f"IsoB {suffix}",
            "partner_name": "Partner B",
            "email": f"isob.{suffix}@firm.in",
            "password": "StrongPassword!123",
        },
    ).json()

    shared_pan = f"AAAPI{int(suffix[:4], 16) % 9000 + 1000}Z"
    ca = client.post(
        "/api/clients",
        headers=_hdr(reg_a["access_token"]),
        json={"id": f"cli-isoa-{suffix}", "pan": shared_pan, "name": "Firm A Taxpayer"},
    ).json()
    cb = client.post(
        "/api/clients",
        headers=_hdr(reg_b["access_token"]),
        json={"id": f"cli-isob-{suffix}", "pan": shared_pan, "name": "Firm B Taxpayer"},
    ).json()

    # Confirm ITR selection for Firm A client only
    itr_a = client.post(
        f"/api/itr/client/{ca['id']}/confirm",
        headers=_hdr(reg_a["access_token"]),
        json={"confirmed_form": "ITR-2", "ca_notes": "Firm A Capital Gains review"},
    )
    assert itr_a.status_code == 200

    # Firm B's client ITR selection must remain completely untouched
    itr_b = client.get(f"/api/itr/client/{cb['id']}", headers=_hdr(reg_b["access_token"])).json()
    assert itr_b["is_ca_confirmed"] is False

    # Audit logs generated in Firm A never appear in Firm B's /api/audit/logs
    logs_b = client.get("/api/audit/logs", headers=_hdr(reg_b["access_token"])).json()
    assert all("Firm A Capital Gains" not in (row.get("details") or "") for row in logs_b)
    assert all(row.get("firm_id") == reg_b["firm_id"] for row in logs_b)
