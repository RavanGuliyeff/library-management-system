"""Use-case based tests for UC-01 Check out, UC-02 Return, UC-03 Renew, UC-04 Reserve, UC-05 Holds,
UC-06 Fines, plus NFR-04 (concurrent check-out)."""

from datetime import date, timedelta

import pytest
from sqlalchemy.orm import Session

from lms.errors import ConflictError
from lms.models import CopyStatus, UserRole
from lms.services.actor import Actor
from lms.services.circulation import CirculationService

# ------------------------------------------------------------------ UC-01 check out


def test_checkout_student_and_staff_due_dates(api):  # TC-I16 (AC-11.1, BR-02, CR-01)
    student, _ = api.member("Student")
    staff, _ = api.member("Staff")
    _, barcodes = api.title(copies=2)
    r1 = api.checkout(student, barcodes[0])
    r2 = api.checkout(staff, barcodes[1])
    assert r1.status_code == r2.status_code == 201
    assert r1.json()["due_date"] == "2026-12-15"   # 14 days
    assert r2.json()["due_date"] == "2026-12-29"   # 28 days
    title = api.client.get("/titles", params={"q": r1.json()["title"]}).json()[0]
    assert title["available_copies"] == 0


@pytest.mark.parametrize(("category", "limit"), [("Student", 3), ("Staff", 6)])
def test_checkout_loan_limit(api, category, limit):  # TC-I17 (AC-11.2, BR-01)
    member_id, _ = api.member(category)
    _, barcodes = api.title(copies=limit + 1)
    for barcode in barcodes[:limit]:
        assert api.checkout(member_id, barcode).status_code == 201
    r = api.checkout(member_id, barcodes[limit])
    assert r.status_code == 422 and r.json()["rule"] == "BR-01"


def make_fine(api, member_id: int, days_late: int) -> None:
    """Borrow and return a copy late, producing a fine of days_late x 0.20 AZN."""
    _, [barcode] = api.title()
    api.checkout(member_id, barcode)
    api.clock.advance(14 + days_late)
    api.give_back(barcode)


def test_checkout_fine_threshold(api):  # TC-I18 (AC-11.3, BR-03 BVA through the API)
    member_id, _ = api.member()
    make_fine(api, member_id, 25)  # 5.00 AZN
    _, [barcode] = api.title()
    r = api.checkout(member_id, barcode)
    assert r.status_code == 422 and r.json()["rule"] == "BR-03"
    pay = api.client.post(f"/members/{member_id}/payments", headers=api.auth(api.lib),
                          json={"amount": "0.01"})
    assert pay.json()["unpaid"] == "4.99"
    assert api.checkout(member_id, barcode).status_code == 201


def test_checkout_blocked_by_expired_membership(api):  # TC-I19 (AC-11.4)
    member_id, _ = api.member(expires="2026-11-30")
    _, [barcode] = api.title()
    r = api.checkout(member_id, barcode)
    assert r.status_code == 422 and "expired" in r.json()["detail"]


def test_checkout_blocked_by_overdue_loan(api):  # TC-I20 (AC-11.4)
    member_id, _ = api.member()
    _, barcodes = api.title(copies=2)
    api.checkout(member_id, barcodes[0])
    api.clock.advance(15)
    r = api.checkout(member_id, barcodes[1])
    assert r.status_code == 422 and "overdue" in r.json()["detail"]


def test_checkout_copy_already_on_loan(api):  # TC-I21 (AC-11.5)
    a, _ = api.member()
    b, _ = api.member()
    _, [barcode] = api.title()
    api.checkout(a, barcode)
    r = api.checkout(b, barcode)
    assert r.status_code == 422 and r.json()["rule"] == "BR-04"


def test_checkout_unknown_member_or_copy(api):  # TC-I22
    member_id, _ = api.member()
    assert api.checkout(member_id, "NOPE").status_code == 404
    _, [barcode] = api.title()
    assert api.checkout(999, barcode).status_code == 404


# ------------------------------------------------------------------ UC-02 return


@pytest.mark.parametrize(("days_after_due", "fine"), [(0, "0.00"), (3, "0.60"), (60, "10.00")])
def test_return_fines(api, days_after_due, fine):  # TC-I23 (AC-12.1 to AC-12.3)
    member_id, _ = api.member()
    _, [barcode] = api.title()
    api.checkout(member_id, barcode)
    api.clock.advance(14 + days_after_due)
    r = api.give_back(barcode)
    assert r.status_code == 200
    assert r.json()["fine"] == fine and r.json()["copy_status"] == "Available"
    assert api.client.get(f"/members/{member_id}/fines", headers=api.auth(api.lib)).json()["unpaid"] == fine


def test_return_copy_not_on_loan(api):  # TC-I24
    _, [barcode] = api.title()
    r = api.give_back(barcode)
    assert r.status_code == 422 and r.json()["rule"] == "LOAN-NONE"


# ------------------------------------------------------------------ UC-04 reserve + UC-05 holds


def test_reservation_queue_and_hold_fifo(api):  # TC-I25 (AC-14.1, AC-15.1)
    borrower, _ = api.member()
    r1_id, r1_token = api.member()
    r2_id, r2_token = api.member()
    title_id, [barcode] = api.title()
    api.checkout(borrower, barcode)

    first = api.reserve(r1_token, title_id)
    second = api.reserve(r2_token, title_id)
    assert first.json()["queue_position"] == 1 and second.json()["queue_position"] == 2

    ret = api.give_back(barcode).json()
    assert ret["copy_status"] == "OnHold" and ret["held_for_member_id"] == r1_id

    mine = api.client.get(f"/members/{r1_id}/reservations", headers=api.auth(r1_token)).json()
    assert mine[0]["status"] == "ReadyForPickup" and mine[0]["hold_expires_on"] == "2026-12-04"
    theirs = api.client.get(f"/members/{r2_id}/reservations", headers=api.auth(r2_token)).json()
    assert theirs[0]["status"] == "Waiting" and theirs[0]["queue_position"] == 1

    # the copy is held for R1: R2 cannot take it, R1 can (AC-11.5, AC-11.6)
    assert api.checkout(r2_id, barcode).json()["rule"] == "BR-04"
    assert api.checkout(r1_id, barcode).status_code == 201
    assert api.client.get(f"/members/{r1_id}/reservations", headers=api.auth(r1_token)).json() == []


def test_reserve_rejected_when_copy_available(api):  # TC-I26 (AC-14.2)
    _, token = api.member()
    title_id, _ = api.title()
    r = api.reserve(token, title_id)
    assert r.status_code == 422 and r.json()["rule"] == "BR-06"


def test_reserve_rejected_twice_or_when_borrowing(api):  # TC-I27 (AC-14.3)
    member_id, token = api.member()
    title_id, [barcode] = api.title()
    api.checkout(member_id, barcode)
    assert api.reserve(token, title_id).json()["rule"] == "BR-06"   # borrows it
    other_id, other_token = api.member()
    assert api.reserve(other_token, title_id).status_code == 201
    assert api.reserve(other_token, title_id).json()["rule"] == "BR-06"  # already reserved


def test_reserve_limit_three(api):  # TC-I28 (AC-14.3, BR-06 limit)
    borrower, _ = api.member("Staff")
    _, token = api.member()
    titles = []
    for _ in range(4):
        title_id, [barcode] = api.title()
        api.checkout(borrower, barcode)
        titles.append(title_id)
    for title_id in titles[:3]:
        assert api.reserve(token, title_id).status_code == 201
    r = api.reserve(token, titles[3])
    assert r.status_code == 422 and "3 active reservations" in r.json()["detail"]


def test_librarian_reserves_for_member(api):  # TC-I29
    borrower, _ = api.member()
    member_id, _ = api.member()
    title_id, [barcode] = api.title()
    api.checkout(borrower, barcode)
    r = api.client.post("/reservations", headers=api.auth(api.lib), json={"title_id": title_id})
    assert r.status_code == 400 and r.json()["rule"] == "VAL-MEMBER"
    r = api.client.post("/reservations", headers=api.auth(api.lib),
                        json={"title_id": title_id, "member_id": member_id})
    assert r.status_code == 201 and r.json()["member_id"] == member_id


def setup_hold(api):
    borrower, _ = api.member()
    r1_id, r1_token = api.member()
    r2_id, r2_token = api.member()
    title_id, [barcode] = api.title()
    api.checkout(borrower, barcode)
    res1 = api.reserve(r1_token, title_id).json()
    api.reserve(r2_token, title_id)
    api.give_back(barcode)  # held for r1 until 2026-12-04
    return barcode, res1, (r1_id, r1_token), (r2_id, r2_token)


@pytest.mark.parametrize(("days", "expired"), [(3, 0), (4, 1)])
def test_expire_holds_boundary(api, days, expired):  # TC-I30 (FR-16, BR-08 BVA)
    barcode, _, (r1_id, _), (r2_id, r2_token) = setup_hold(api)
    api.clock.advance(days)
    r = api.client.post("/holds/expire", headers=api.auth(api.lib))
    assert r.json()["expired"] == expired
    if expired:
        mine = api.client.get(f"/members/{r2_id}/reservations", headers=api.auth(r2_token)).json()
        assert mine[0]["status"] == "ReadyForPickup"
        assert api.checkout(r2_id, barcode).status_code == 201


def test_expire_hold_with_empty_queue_makes_copy_available(api):  # TC-I31 (FR-16)
    borrower, _ = api.member()
    _, token = api.member()
    title_id, [barcode] = api.title()
    api.checkout(borrower, barcode)
    api.reserve(token, title_id)
    api.give_back(barcode)
    api.clock.advance(4)
    api.client.post("/holds/expire", headers=api.auth(api.lib))
    hit = api.client.get("/titles", params={"q": "Book"}).json()
    assert any(t["id"] == title_id and t["available_copies"] == 1 for t in hit)


def test_cancel_ready_reservation_passes_copy_on(api):  # TC-I32 (FR-17)
    barcode, res1, (r1_id, r1_token), (r2_id, r2_token) = setup_hold(api)
    r = api.client.delete(f"/reservations/{res1['id']}", headers=api.auth(r1_token))
    assert r.status_code == 200 and r.json()["status"] == "Cancelled"
    assert api.checkout(r2_id, barcode).status_code == 201


def test_member_cannot_cancel_others_reservation(api):  # TC-I33 (FR-02)
    _, res1, _, (_, r2_token) = setup_hold(api)
    r = api.client.delete(f"/reservations/{res1['id']}", headers=api.auth(r2_token))
    assert r.status_code == 403


def test_new_copy_goes_to_waiting_member(api):  # TC-I34 (regression for DEF-01)
    borrower, _ = api.member()
    member_id, token = api.member()
    title_id, [barcode] = api.title()
    api.checkout(borrower, barcode)
    api.reserve(token, title_id)
    r = api.client.post(f"/titles/{title_id}/copies", headers=api.auth(api.lib), json={"barcode": "NEW-1"})
    assert r.json()["status"] == "OnHold"
    other, _ = api.member()
    assert api.checkout(other, "NEW-1").json()["rule"] == "BR-04"
    assert api.checkout(member_id, "NEW-1").status_code == 201


# ------------------------------------------------------------------ UC-03 renew


def test_renew_twice_then_rejected(api):  # TC-I35 (AC-13.1, AC-13.2)
    member_id, token = api.member()
    _, [barcode] = api.title()
    loan = api.checkout(member_id, barcode).json()
    r1 = api.client.post(f"/loans/{loan['id']}/renew", headers=api.auth(token))
    r2 = api.client.post(f"/loans/{loan['id']}/renew", headers=api.auth(token))
    r3 = api.client.post(f"/loans/{loan['id']}/renew", headers=api.auth(token))
    assert r1.json()["due_date"] == "2026-12-29" and r2.json()["due_date"] == "2027-01-12"
    assert r3.status_code == 422 and r3.json()["rule"] == "BR-05"


def test_renew_blocked_by_reservation_and_overdue(api):  # TC-I36 (AC-13.3)
    member_id, token = api.member()
    _, other_token = api.member()
    title_id, [barcode] = api.title()
    loan = api.checkout(member_id, barcode).json()
    api.reserve(other_token, title_id)
    r = api.client.post(f"/loans/{loan['id']}/renew", headers=api.auth(token))
    assert r.status_code == 422 and "reserved" in r.json()["detail"]

    member2, token2 = api.member()
    _, [barcode2] = api.title()
    loan2 = api.checkout(member2, barcode2).json()
    api.clock.advance(15)
    r = api.client.post(f"/loans/{loan2['id']}/renew", headers=api.auth(token2))
    assert r.status_code == 422 and "overdue" in r.json()["detail"]


def test_member_cannot_renew_others_loan(api):  # TC-I37 (FR-02)
    a, _ = api.member()
    _, b_token = api.member()
    _, [barcode] = api.title()
    loan = api.checkout(a, barcode).json()
    assert api.client.post(f"/loans/{loan['id']}/renew", headers=api.auth(b_token)).status_code == 403
    assert api.client.post("/loans/999/renew", headers=api.auth(api.lib)).status_code == 404


# ------------------------------------------------------------------ UC-06 fines, views


def test_payments_and_overpayment(api):  # TC-I38 (FR-18)
    member_id, token = api.member()
    make_fine(api, member_id, 3)  # 0.60
    r = api.client.post(f"/members/{member_id}/payments", headers=api.auth(api.lib), json={"amount": "0.70"})
    assert r.status_code == 422 and r.json()["rule"] == "FINE-01"
    r = api.client.post(f"/members/{member_id}/payments", headers=api.auth(api.lib), json={"amount": "0.6"})
    assert r.json()["unpaid"] == "0.00"
    r = api.client.post(f"/members/{member_id}/payments", headers=api.auth(token), json={"amount": "0.10"})
    assert r.status_code == 403


def test_overdue_list_and_member_loans(api):  # TC-I39 (FR-19, FR-20)
    member_id, token = api.member()
    _, barcodes = api.title(copies=2)
    api.checkout(member_id, barcodes[0])
    api.clock.advance(10)
    api.checkout(member_id, barcodes[1])
    api.clock.advance(5)  # first loan is 1 day overdue
    overdue = api.client.get("/loans/overdue", headers=api.auth(api.lib)).json()
    assert [loan["barcode"] for loan in overdue] == [barcodes[0]]
    mine = api.client.get(f"/members/{member_id}/loans", headers=api.auth(token)).json()
    assert len(mine) == 2
    api.give_back(barcodes[0])
    history = api.client.get(f"/members/{member_id}/loans", params={"include_returned": True},
                             headers=api.auth(token)).json()
    assert len(history) == 2 and history[0]["returned_on"] is not None


# ------------------------------------------------------------------ NFR-04 concurrency


def test_concurrent_checkout_only_one_succeeds(api, app, clock):  # TC-N04 (NFR-04)
    a, _ = api.member()
    b, _ = api.member()
    _, [barcode] = api.title()
    librarian = Actor(user_id=1, role=UserRole.LIBRARIAN)
    factory = app.state.session_factory
    with factory() as s1, factory() as s2:
        service1, service2 = CirculationService(s1, clock), CirculationService(s2, clock)
        # both requests read the copy while it is still Available (keep references: the session's
        # identity map is weak, an unreferenced object would simply be re-read from the database) ...
        copy1 = service1._copy_by_barcode(barcode)
        copy2 = service2._copy_by_barcode(barcode)
        assert copy1.status == copy2.status == CopyStatus.AVAILABLE
        # ... then both try to lend it
        service1.check_out(member_id=a, barcode=barcode, actor=librarian)
        with pytest.raises(ConflictError):
            service2.check_out(member_id=b, barcode=barcode, actor=librarian)
    with Session(app.state.engine) as s:
        from lms.models import Loan
        assert s.query(Loan).count() == 1


def test_dates_are_consistent_with_clock(api):  # sanity check of the test clock
    assert api.clock.today() == date(2026, 12, 1)
    api.clock.advance(1)
    assert api.clock.today() == date(2026, 12, 1) + timedelta(days=1)
