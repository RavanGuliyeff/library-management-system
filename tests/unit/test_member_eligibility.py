"""BR-01 / BR-03 borrowing eligibility.

Technique 1 — decision table (one rule per column; conditions in the order the code checks them):

| Rule            | R1 | R2 | R3 | R4 | R5 | R6 |
|-----------------|----|----|----|----|----|----|
| suspended       | Y  | N  | N  | N  | N  | N  |
| expired         | -  | Y  | N  | N  | N  | N  |
| overdue loan    | -  | -  | Y  | N  | N  | N  |
| fines >= 5.00   | -  | -  | -  | Y  | N  | N  |
| loans >= limit  | -  | -  | -  | -  | Y  | N  |
| outcome         |BR-03|BR-03|BR-03|BR-03|BR-01| OK |

Technique 2 — BVA on fines (4.99 / 5.00), loan limit (limit-1 / limit) and expiry date (today / yesterday).
"""

from datetime import timedelta

import pytest

from lms.errors import BusinessRuleError
from tests.helpers import STAFF, STUDENT, TODAY, make_member


def check(member, *, loans=0, fines=0, overdue=False):
    member.ensure_can_borrow(active_loans=loans, unpaid_fine_cents=fines, has_overdue_loan=overdue,
                             today=TODAY)


@pytest.mark.parametrize(
    ("tc", "suspended", "expired", "overdue", "fines", "loans", "expected"),
    [
        ("TC-U21", True, True, True, 900, 9, "BR-03"),     # R1
        ("TC-U22", False, True, True, 900, 9, "BR-03"),    # R2
        ("TC-U23", False, False, True, 900, 9, "BR-03"),   # R3
        ("TC-U24", False, False, False, 900, 9, "BR-03"),  # R4
        ("TC-U25", False, False, False, 0, 3, "BR-01"),    # R5
        ("TC-U26", False, False, False, 0, 0, None),       # R6
    ],
)
def test_decision_table(tc, suspended, expired, overdue, fines, loans, expected):
    expires = TODAY - timedelta(days=1) if expired else TODAY + timedelta(days=365)
    member = make_member(STUDENT, suspended=suspended, expires_on=expires)
    if expected is None:
        check(member, loans=loans, fines=fines, overdue=overdue)
        return
    with pytest.raises(BusinessRuleError) as err:
        check(member, loans=loans, fines=fines, overdue=overdue)
    assert err.value.rule_code == expected


@pytest.mark.parametrize(("tc", "fines", "allowed"), [("TC-U27", 499, True), ("TC-U28", 500, False)])
def test_fine_threshold_boundary(tc, fines, allowed):
    member = make_member()
    if allowed:
        check(member, fines=fines)
    else:
        with pytest.raises(BusinessRuleError, match="limit"):
            check(member, fines=fines)


@pytest.mark.parametrize(
    ("tc", "category", "loans", "allowed"),
    [
        ("TC-U29", STUDENT, 2, True),   # limit - 1
        ("TC-U30", STUDENT, 3, False),  # limit
        ("TC-U31", STAFF, 5, True),     # limit - 1 (CR-01)
        ("TC-U32", STAFF, 6, False),    # limit (CR-01)
    ],
)
def test_loan_limit_boundary(tc, category, loans, allowed):
    member = make_member(category)
    if allowed:
        check(member, loans=loans)
    else:
        with pytest.raises(BusinessRuleError) as err:
            check(member, loans=loans)
        assert err.value.rule_code == "BR-01"


@pytest.mark.parametrize(("tc", "offset", "allowed"), [("TC-U33", 0, True), ("TC-U34", -1, False)])
def test_membership_expiry_boundary(tc, offset, allowed):
    member = make_member(expires_on=TODAY + timedelta(days=offset))
    if allowed:
        check(member)
    else:
        with pytest.raises(BusinessRuleError, match="expired"):
            check(member)


def test_suspend_and_reactivate():
    member = make_member()
    member.suspend()
    assert member.is_suspended
    member.reactivate()
    assert not member.is_suspended
