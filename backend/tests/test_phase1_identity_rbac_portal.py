"""
Phase 1 Integration & Security Isolation Tests:
- Multi-firm registration, composite (firm_id, pan) isolation, and cross-firm 403 guards
- CA_PARTNER vs CA_STAFF assignment boundaries and Partner-only approval enforcement
- Client Portal invitation lifecycle, DPDP consent, bank confirmation, token revocation (logout)
- Strict Client Portal serialization boundary (no internal CA notes / audit controls leaked)
"""

import uuid
import pytest
from fastapi.testclient import TestClient
from app.main import app


client = TestClient(app)


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_multi_firm_isolation_and_same_pan_allowed_across_firms():
    suffix = uuid.uuid4().hex[:6]
    # Register Firm A
    reg_a = client.post(
        "/api/auth/register-firm",
        json={
            "firm_name": f"Alpha Associates {suffix}",
            "icai_frn": f"A{suffix}N".upper(),
            "partner_name": "CA Alpha Partner",
            "email": f"partner.alpha.{suffix}@test.in",
            "password": "StrongPassword!123",
        },
    )
    assert reg_a.status_code == 200, reg_a.text
    token_a = reg_a.json()["access_token"]
    firm_a_id = reg_a.json()["firm_id"]

    # Register Firm B
    reg_b = client.post(
        "/api/auth/register-firm",
        json={
            "firm_name": f"Beta Advisors {suffix}",
            "icai_frn": f"B{suffix}N".upper(),
            "partner_name": "CA Beta Partner",
            "email": f"partner.beta.{suffix}@test.in",
            "password": "StrongPassword!123",
        },
    )
    assert reg_b.status_code == 200, reg_b.text
    token_b = reg_b.json()["access_token"]
    firm_b_id = reg_b.json()["firm_id"]
    assert firm_a_id != firm_b_id

    shared_pan = f"ABCDE{int(suffix[:4], 16) % 9000 + 1000}F"

    # Both Firm A and Firm B onboard a taxpayer with the exact same PAN independently
    cli_a_res = client.post(
        "/api/clients",
        headers=_auth_header(token_a),
        json={
            "id": f"cli-a-{suffix}",
            "pan": shared_pan,
            "name": "Client Alpha Taxpayer",
            "email": f"client.a.{suffix}@example.com",
            "mobile": "+91 98111 00001",
        },
    )
    assert cli_a_res.status_code == 200, cli_a_res.text
    cli_a_id = cli_a_res.json()["id"]

    cli_b_res = client.post(
        "/api/clients",
        headers=_auth_header(token_b),
        json={
            "id": f"cli-b-{suffix}",
            "pan": shared_pan,
            "name": "Client Beta Taxpayer",
            "email": f"client.b.{suffix}@example.com",
            "mobile": "+91 98111 00002",
        },
    )
    assert cli_b_res.status_code == 200, cli_b_res.text
    cli_b_id = cli_b_res.json()["id"]
    assert cli_a_id != cli_b_id

    # Firm A sees only Firm A client; Firm B sees only Firm B client
    list_a = client.get("/api/clients", headers=_auth_header(token_a)).json()
    assert [c["id"] for c in list_a] == [cli_a_id]
    assert list_a[0]["name"] == "Client Alpha Taxpayer"

    list_b = client.get("/api/clients", headers=_auth_header(token_b)).json()
    assert [c["id"] for c in list_b] == [cli_b_id]
    assert list_b[0]["name"] == "Client Beta Taxpayer"

    # Cross-firm client_id access MUST fail with 403
    assert client.get(f"/api/documents/client/{cli_a_id}", headers=_auth_header(token_b)).status_code == 403
    assert client.get(f"/api/reconcile/client/{cli_a_id}", headers=_auth_header(token_b)).status_code == 403
    assert client.get(f"/api/calculate/client/{cli_a_id}", headers=_auth_header(token_b)).status_code == 403
    assert client.post(f"/api/firm/clients/{cli_a_id}/invite", json={}, headers=_auth_header(token_b)).status_code == 403


def test_staff_assignment_scoping_and_partner_only_signoff_gate():
    suffix = uuid.uuid4().hex[:6]
    reg = client.post(
        "/api/auth/register-firm",
        json={
            "firm_name": f"Gamma Tax LLP {suffix}",
            "partner_name": "CA Gamma Partner",
            "email": f"partner.gamma.{suffix}@test.in",
            "password": "StrongPassword!123",
        },
    )
    assert reg.status_code == 200
    partner_token = reg.json()["access_token"]

    # Create CA_STAFF member
    staff_email = f"staff.gamma.{suffix}@test.in"
    staff_res = client.post(
        "/api/firm/users",
        headers=_auth_header(partner_token),
        json={
            "full_name": "Riya Kulkarni (Associate)",
            "email": staff_email,
            "password": "StaffPassword!123",
            "role": "CA_STAFF",
        },
    )
    assert staff_res.status_code == 200, staff_res.text
    staff_user_id = staff_res.json()["id"]

    # Staff login via real DB login endpoint
    staff_login = client.post(
        "/api/auth/login",
        json={"email": staff_email, "password": "StaffPassword!123"},
    )
    assert staff_login.status_code == 200, staff_login.text
    staff_token = staff_login.json()["access_token"]
    assert staff_login.json()["role"] == "CA_STAFF"

    # Partner creates two clients
    c1 = client.post(
        "/api/clients",
        headers=_auth_header(partner_token),
        json={"id": f"cli-g1-{suffix}", "pan": f"AAAPG{int(suffix[:4], 16) % 9000 + 1000}A", "name": "Assigned Client"},
    ).json()
    c2 = client.post(
        "/api/clients",
        headers=_auth_header(partner_token),
        json={"id": f"cli-g2-{suffix}", "pan": f"BBBPG{int(suffix[:4], 16) % 9000 + 1000}B", "name": "Unassigned Client"},
    ).json()

    # Before assignment, staff sees 0 cases & gets 403 on both clients
    assert client.get("/api/firm/cases", headers=_auth_header(staff_token)).json() == []
    assert client.get(f"/api/documents/client/{c1['id']}", headers=_auth_header(staff_token)).status_code == 403

    # Partner assigns staff strictly to Client 1's tax case
    cases = client.get("/api/firm/cases", headers=_auth_header(partner_token)).json()
    c1_case = next(tc for tc in cases if tc["client_id"] == c1["id"])

    # Staff cannot assign cases or add firm staff -> 403
    assert (
        client.post(
            f"/api/firm/cases/{c1_case['id']}/assign",
            headers=_auth_header(staff_token),
            json={"staff_user_id": staff_user_id},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/firm/users",
            headers=_auth_header(staff_token),
            json={"full_name": "Unauthorized", "email": f"u.{suffix}@test.in", "password": "Password!123"},
        ).status_code
        == 403
    )

    # Partner performs assignment
    assign_res = client.post(
        f"/api/firm/cases/{c1_case['id']}/assign",
        headers=_auth_header(partner_token),
        json={"staff_user_id": staff_user_id, "assignment_role": "STAFF"},
    )
    assert assign_res.status_code == 200, assign_res.text

    # Now staff sees ONLY c1_case in /api/firm/cases and c1 in /api/clients; c2 remains 403
    staff_cases = client.get("/api/firm/cases", headers=_auth_header(staff_token)).json()
    assert [tc["client_id"] for tc in staff_cases] == [c1["id"]]
    assert client.get(f"/api/documents/client/{c1['id']}", headers=_auth_header(staff_token)).status_code == 200
    assert client.get(f"/api/documents/client/{c2['id']}", headers=_auth_header(staff_token)).status_code == 403

    # Critical RBAC gate: CA_STAFF CANNOT sign off, return, or reject a return (Partner-only!)
    assert (
        client.post(
            f"/api/calculate/client/{c1['id']}/sign-off",
            headers=_auth_header(staff_token),
            json={"verification_notes": "Staff trying to self-approve"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/calculate/client/{c1['id']}/return-for-correction",
            headers=_auth_header(staff_token),
            json={"reason": "Staff attempting partner return"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/calculate/client/{c1['id']}/reject",
            headers=_auth_header(staff_token),
            json={"reason": "Staff attempting partner reject"},
        ).status_code
        == 403
    )


def test_client_portal_invite_acceptance_isolation_and_logout_revocation():
    suffix = uuid.uuid4().hex[:6]
    reg = client.post(
        "/api/auth/register-firm",
        json={
            "firm_name": f"Delta Chartered {suffix}",
            "partner_name": "CA Delta Partner",
            "email": f"partner.delta.{suffix}@test.in",
            "password": "StrongPassword!123",
        },
    )
    partner_token = reg.json()["access_token"]

    pan = f"CCCPD{int(suffix[:4], 16) % 9000 + 1000}C"
    client_email = f"taxpayer.{suffix}@gmail.com"
    cli_res = client.post(
        "/api/clients",
        headers=_auth_header(partner_token),
        json={
            "id": f"cli-delta-{suffix}",
            "pan": pan,
            "name": "Meera Deshmukh",
            "email": client_email,
            "mobile": "+91 98900 11223",
        },
    )
    assert cli_res.status_code == 200
    cli_id = cli_res.json()["id"]

    # Partner invites client to portal
    inv_res = client.post(
        f"/api/firm/clients/{cli_id}/invite",
        headers=_auth_header(partner_token),
        json={"email": client_email},
    )
    assert inv_res.status_code == 200, inv_res.text
    invite_token = inv_res.json()["invite_token"]
    case_id = inv_res.json()["case_id"]

    # Public preview works cleanly with masked PAN
    prev_res = client.get(f"/api/auth/invitations/{invite_token}")
    assert prev_res.status_code == 200
    assert prev_res.json()["client_name"] == "Meera Deshmukh"
    assert prev_res.json()["masked_pan"].startswith("CCXXXX")

    # Client accepts invite & sets password -> receives CLIENT session
    accept_res = client.post(
        "/api/auth/invitations/accept",
        json={"token": invite_token, "password": "ClientSecret!2026"},
    )
    assert accept_res.status_code == 200, accept_res.text
    client_token = accept_res.json()["access_token"]
    assert accept_res.json()["role"] == "CLIENT"

    # Re-accepting the same single-use invite fails cleanly
    assert (
        client.post(
            "/api/auth/invitations/accept",
            json={"token": invite_token, "password": "AnotherPassword!2026"},
        ).status_code
        == 400
    )

    # Client fetches /api/portal/me and /api/portal/cases/{case_id}
    me_res = client.get("/api/portal/me", headers=_auth_header(client_token))
    assert me_res.status_code == 200
    assert me_res.json()["client_id"] == cli_id
    assert len(me_res.json()["cases"]) == 1

    portal_case = client.get(f"/api/portal/cases/{case_id}", headers=_auth_header(client_token))
    assert portal_case.status_code == 200, portal_case.text
    body = portal_case.json()

    # Strict security check: CA internal fields must NEVER appear in Client Portal responses
    for forbidden_key in ("ca_notes", "review_notes", "ca_return_reason", "notice_risk", "verification_hash", "assigned_staff_id"):
        assert forbidden_key not in body

    # Client is blocked from CA firm / audit / staff routes -> 403
    assert client.get("/api/firm", headers=_auth_header(client_token)).status_code == 403
    assert client.get("/api/firm/cases", headers=_auth_header(client_token)).status_code == 403
    assert client.get("/api/audit/logs", headers=_auth_header(client_token)).status_code == 403

    # Client grants DPDP consent and confirms bank mandate via Client Portal
    consent_res = client.post(
        f"/api/portal/cases/{case_id}/consent",
        headers=_auth_header(client_token),
        json={"otp_confirmed": True},
    )
    assert consent_res.status_code == 200
    assert consent_res.json()["status"] == "ACTIVE"

    prof_res = client.put(
        f"/api/portal/cases/{case_id}/profile",
        headers=_auth_header(client_token),
        json={
            "mobile": "+91 98900 99999",
            "bank_name": "State Bank of India",
            "bank_ifsc": "SBIN0000300",
            "bank_account_no": "30019283746",
        },
    )
    assert prof_res.status_code == 200

    # Logout revokes token cleanly -> subsequent call returns 401
    logout_res = client.post("/api/auth/logout", headers=_auth_header(client_token))
    assert logout_res.status_code == 200
    assert client.get("/api/portal/me", headers=_auth_header(client_token)).status_code == 401
