"""FR-03 to FR-06, FR-08, FR-09 and NFR-01 (performance)."""

import time

from sqlalchemy import insert

from lms.models import Title


def test_add_title_and_duplicate_isbn(api):  # TC-I08 (AC-03.1, AC-03.2)
    body = {"isbn": "978-0-13-468599-1", "name": "Effective Java", "publication_year": 2018,
            "authors": ["Joshua Bloch"]}
    r = api.client.post("/titles", headers=api.auth(api.lib), json=body)
    assert r.status_code == 201 and r.json()["isbn"] == "9780134685991"
    r2 = api.client.post("/titles", headers=api.auth(api.lib), json=body)
    assert r2.status_code == 409 and r2.json()["rule"] == "DUP-ISBN"


def test_add_copy_and_duplicate_barcode(api):  # TC-I09 (AC-04.1, AC-04.2)
    title_id, [barcode] = api.title(copies=1)
    r = api.client.post(f"/titles/{title_id}/copies", headers=api.auth(api.lib), json={"barcode": barcode})
    assert r.status_code == 409 and r.json()["rule"] == "DUP-BARCODE"
    r = api.client.post("/titles/9999/copies", headers=api.auth(api.lib), json={"barcode": "NEW"})
    assert r.status_code == 404


def test_search_is_public_case_insensitive_with_counts(api):  # TC-I10 (AC-05.1)
    title_id, barcodes = api.title(copies=2, name="Harry Potter and the Stone")
    member_id, _ = api.member()
    api.checkout(member_id, barcodes[0])
    r = api.client.get("/titles", params={"q": "HARRY"})  # no token: public
    assert r.status_code == 200
    [hit] = r.json()
    assert hit["id"] == title_id and hit["available_copies"] == 1 and hit["total_copies"] == 2


def test_search_by_author_and_isbn(api):  # TC-I11 (AC-05.2)
    api.client.post("/titles", headers=api.auth(api.lib), json={
        "isbn": "0306406152", "name": "Physics", "publication_year": 1990, "authors": ["Ada Byron"]})
    assert len(api.client.get("/titles", params={"q": "byron"}).json()) == 1
    assert api.client.get("/titles", params={"q": "0-306-40615-2"}).json()[0]["name"] == "Physics"


def test_mark_copy_lost_then_cannot_lend(api):  # TC-I12 (FR-06)
    title_id, [barcode] = api.title()
    copy_id = 1
    r = api.client.patch(f"/copies/{copy_id}/status", headers=api.auth(api.lib), json={"status": "Lost"})
    assert r.status_code == 200 and r.json()["status"] == "Lost"
    member_id, _ = api.member()
    r = api.checkout(member_id, barcode)
    assert r.status_code == 422 and r.json()["rule"] == "BR-04"
    r = api.client.patch(f"/copies/{copy_id}/status", headers=api.auth(api.lib), json={"status": "OnLoan"})
    assert r.status_code == 400


def test_register_member_and_duplicate_email(api):  # TC-I13 (AC-08.1, AC-08.2)
    body = {"full_name": "Aysel M", "email": "aysel@test.az", "password": "Password1!",
            "category": "Staff", "membership_expires_on": "2027-06-30"}
    r = api.client.post("/members", headers=api.auth(api.lib), json=body)
    assert r.status_code == 201 and r.json()["category"] == "Staff" and not r.json()["is_suspended"]
    body["email"] = "AYSEL@test.az"
    r = api.client.post("/members", headers=api.auth(api.lib), json=body)
    assert r.status_code == 409 and r.json()["rule"] == "DUP-EMAIL"


def test_register_member_unknown_category(api):  # TC-I14
    r = api.client.post("/members", headers=api.auth(api.lib), json={
        "full_name": "X", "email": "x@test.az", "password": "Password1!", "category": "Gold",
        "membership_expires_on": "2027-01-01"})
    assert r.status_code == 400 and r.json()["rule"] == "VAL-CATEGORY"


def test_suspend_blocks_and_reactivate_allows(api):  # TC-I15 (FR-09, AC-11.4)
    member_id, _ = api.member()
    _, barcodes = api.title(copies=1)
    api.client.post(f"/members/{member_id}/suspend", headers=api.auth(api.lib))
    r = api.checkout(member_id, barcodes[0])
    assert r.status_code == 422 and r.json()["rule"] == "BR-03"
    api.client.post(f"/members/{member_id}/reactivate", headers=api.auth(api.lib))
    assert api.checkout(member_id, barcodes[0]).status_code == 201


def test_search_performance_10000_titles(api, app):  # TC-N01 (NFR-01)
    with app.state.engine.begin() as conn:
        conn.execute(insert(Title), [
            {"isbn": f"977{i:010d}", "name": f"Generated title {i}", "publication_year": 2000}
            for i in range(10_000)])
    start = time.perf_counter()
    r = api.client.get("/titles", params={"q": "title 9999"})
    elapsed_ms = (time.perf_counter() - start) * 1000
    assert r.status_code == 200 and len(r.json()) >= 1
    assert elapsed_ms <= 300, f"search took {elapsed_ms:.0f} ms"
