"""Reservation life cycle (state transitions) and BR-06 / BR-08 rules."""

from datetime import datetime, timedelta

import pytest

from lms.errors import BusinessRuleError
from lms.models import Copy, CopyStatus, Reservation, ReservationStatus
from lms.rules import ensure_can_reserve
from tests.helpers import TODAY


def waiting() -> Reservation:
    return Reservation(title_id=1, member_id=1, created_at=datetime(2026, 12, 1),
                       status=ReservationStatus.WAITING)


def test_mark_ready_sets_hold_expiry():  # TC-U62 (BR-08)
    r = waiting()
    r.mark_ready(Copy(barcode="B", status=CopyStatus.ON_HOLD), TODAY)
    assert r.status == ReservationStatus.READY_FOR_PICKUP
    assert r.hold_expires_on == TODAY + timedelta(days=3)


@pytest.mark.parametrize(("tc", "day", "expired"),
                         [("TC-U63", 3, False), ("TC-U64", 4, True)])  # BVA: last valid day / first expired
def test_hold_expiry_boundary(tc, day, expired):
    r = waiting()
    r.mark_ready(Copy(barcode="B", status=CopyStatus.ON_HOLD), TODAY)
    assert r.is_hold_expired(TODAY + timedelta(days=day)) is expired


def test_life_cycle_and_invalid_actions():  # TC-U65
    r = waiting()
    with pytest.raises(BusinessRuleError):
        r.fulfil()          # Waiting -> Fulfilled is not allowed
    with pytest.raises(BusinessRuleError):
        r.expire()          # Waiting -> Expired is not allowed
    r.mark_ready(Copy(barcode="B", status=CopyStatus.ON_HOLD), TODAY)
    r.fulfil()
    assert r.status == ReservationStatus.FULFILLED and not r.is_active
    with pytest.raises(BusinessRuleError):
        r.cancel()          # final state


def test_cancel_and_expire():  # TC-U66
    r = waiting()
    r.cancel()
    assert r.status == ReservationStatus.CANCELLED
    r2 = waiting()
    r2.mark_ready(Copy(barcode="B", status=CopyStatus.ON_HOLD), TODAY)
    r2.expire()
    assert r2.status == ReservationStatus.EXPIRED


# BR-06 decision table
@pytest.mark.parametrize(
    ("tc", "available", "borrows", "already", "count", "allowed"),
    [
        ("TC-U67", True, False, False, 0, False),
        ("TC-U68", False, True, False, 0, False),
        ("TC-U69", False, False, True, 0, False),
        ("TC-U70", False, False, False, 3, False),  # BVA: at the limit
        ("TC-U71", False, False, False, 2, True),   # BVA: limit - 1
    ],
)
def test_br06_decision_table(tc, available, borrows, already, count, allowed):
    kwargs = dict(any_copy_available=available, member_borrows_title=borrows,
                  member_already_reserved=already, member_active_reservations=count)
    if allowed:
        ensure_can_reserve(**kwargs)
    else:
        with pytest.raises(BusinessRuleError) as err:
            ensure_can_reserve(**kwargs)
        assert err.value.rule_code == "BR-06"
