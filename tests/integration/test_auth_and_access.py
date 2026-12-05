"""FR-01, FR-02, NFR-02, NFR-03, NFR-05 — use-case based and security tests through the API."""

import pytest

PROTECTED = [
    ("POST", "/titles"), ("POST", "/titles/1/copies"), ("PATCH", "/copies/1/status"),
    ("POST", "/members"), ("GET", "/members/1"), ("POST", "/members/1/suspend"),
    ("POST", "/members/1/reactivate"), ("GET", "/members/1/loans"), ("GET", "/members/1/reservations"),
    ("GET", "/members/1/fines"), ("POST", "/members/1/payments"), ("POST", "/loans"),
    ("POST", "/returns"), ("POST", "/loans/1/renew"), ("GET", "/loans/overdue"),
    ("POST", "/reservations"), ("DELETE", "/reservations/1"), ("POST", "/holds/expire"),
]


def test_login_success_returns_token(api):  # TC-I01 (AC-01.1)
    member_id, token = api.member()
    r = api.client.get(f"/members/{member_id}", headers=api.auth(token))
    assert r.status_code == 200 and r.json()["id"] == member_id


@pytest.mark.parametrize("email,password", [("librarian@library.local", "wrong"),
                                            ("nobody@library.local", "Librarian123!")])
def test_login_failure_same_message(api, email, password):  # TC-I02 (AC-01.2)
    r = api.client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 401
    assert r.json()["detail"] == "Invalid e-mail or password."


@pytest.mark.parametrize("method,path", PROTECTED)
def test_protected_endpoints_require_token(api, method, path):  # TC-N02 (AC-02.1, NFR-02)
    r = api.client.request(method, path, json={})
    assert r.status_code == 401
    assert r.headers["content-type"].startswith("application/problem+json")


def test_invalid_token_rejected(api):  # TC-I03
    r = api.client.get("/loans/overdue", headers=api.auth("not-a-token"))
    assert r.status_code == 401 and r.json()["rule"] == "AUTH-TOKEN"


def test_member_cannot_call_librarian_operations(api):  # TC-I04 (AC-02.2)
    _, token = api.member()
    r = api.client.post("/titles", headers=api.auth(token),
                        json={"isbn": "9780000000001", "name": "X", "publication_year": 2000,
                              "authors": ["A"]})
    assert r.status_code == 403 and r.json()["rule"] == "AUTH-ROLE"


def test_member_cannot_read_other_members_data(api):  # TC-N03 (AC-02.3, NFR-03)
    a_id, a_token = api.member()
    b_id, _ = api.member()
    for path in (f"/members/{b_id}", f"/members/{b_id}/loans", f"/members/{b_id}/fines",
                 f"/members/{b_id}/reservations"):
        r = api.client.get(path, headers=api.auth(a_token))
        assert r.status_code == 403, path
    assert api.client.get(f"/members/{a_id}/loans", headers=api.auth(a_token)).status_code == 200


def test_no_password_hash_in_responses(api):  # TC-I05 (NFR-03)
    member_id, _ = api.member()
    body = api.client.get(f"/members/{member_id}", headers=api.auth(api.lib)).text
    assert "password" not in body.lower() and "pbkdf2" not in body


def test_problem_details_format(api):  # TC-I06 (NFR-05)
    r = api.client.post("/titles", headers=api.auth(api.lib),
                        json={"isbn": "123", "name": "X", "publication_year": 2000, "authors": ["A"]})
    body = r.json()
    assert r.status_code == 400
    assert r.headers["content-type"].startswith("application/problem+json")
    assert {"type", "title", "status", "detail", "rule"} <= body.keys() and body["rule"] == "VAL-ISBN"


def test_request_validation_problem(api):  # TC-I07
    r = api.client.post("/loans", headers=api.auth(api.lib), json={"member_id": "abc"})
    assert r.status_code == 400 and r.json()["rule"] == "VAL-REQUEST"
