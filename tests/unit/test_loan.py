"""Loan behaviour: BR-02 due date, BR-05 renewal (BVA on renewal count), BR-07 fine on return."""

from datetime import date, datetime, timedelta

import pytest

from lms.errors import BusinessRuleError
from lms.models import Copy, CopyStatus, Loan
from tests.helpers import STAFF, STUDENT, TODAY, make_member

NOW = datetime(2026, 12, 1, 12)


def open_loan(category=STUDENT, renewals=0) -> Loan:
    loan = Loan.open(copy=Copy(barcode="B", status=CopyStatus.ON_LOAN), member=make_member(category),
                     today=TODAY, now=NOW, actor_id=1)
    loan.renewal_count = renewals
    return loan


@pytest.mark.parametrize(("tc", "category", "days"), [("TC-U52", STUDENT, 14), ("TC-U53", STAFF, 28)])
def test_due_date_by_category(tc, category, days):
    assert open_loan(category).due_date == TODAY + timedelta(days=days)


@pytest.mark.parametrize(("tc", "renewals", "allowed"),
                         [("TC-U54", 0, True), ("TC-U55", 1, True), ("TC-U56", 2, False)])
def test_renewal_count_boundary(tc, renewals, allowed):
    loan = open_loan(renewals=renewals)
    due = loan.due_date
    if allowed:
        loan.renew(today=TODAY, title_has_active_reservation=False, loan_period_days=14)
        assert loan.due_date == due + timedelta(days=14)
        assert loan.renewal_count == renewals + 1
    else:
        with pytest.raises(BusinessRuleError) as err:
            loan.renew(today=TODAY, title_has_active_reservation=False, loan_period_days=14)
        assert err.value.rule_code == "BR-05"


def test_renewal_extends_from_due_date_not_today():
    loan = open_loan()
    loan.renew(today=TODAY + timedelta(days=10), title_has_active_reservation=False, loan_period_days=14)
    assert loan.due_date == TODAY + timedelta(days=28)


@pytest.mark.parametrize(("tc", "days_after_due", "allowed"),
                         [("TC-U57", 0, True), ("TC-U58", 1, False)])
def test_renewal_overdue_boundary(tc, days_after_due, allowed):
    loan = open_loan()
    today = loan.due_date + timedelta(days=days_after_due)
    if allowed:
        loan.renew(today=today, title_has_active_reservation=False, loan_period_days=14)
    else:
        with pytest.raises(BusinessRuleError, match="overdue"):
            loan.renew(today=today, title_has_active_reservation=False, loan_period_days=14)


def test_renewal_blocked_by_reservation():  # TC-U59
    with pytest.raises(BusinessRuleError, match="reserved"):
        open_loan().renew(today=TODAY, title_has_active_reservation=True, loan_period_days=14)


def test_returned_loan_cannot_be_renewed_or_closed_again():  # TC-U60
    loan = open_loan()
    loan.close(today=TODAY, now=NOW, actor_id=1)
    with pytest.raises(BusinessRuleError):
        loan.renew(today=TODAY, title_has_active_reservation=False, loan_period_days=14)
    with pytest.raises(BusinessRuleError):
        loan.close(today=TODAY, now=NOW, actor_id=1)


def test_close_records_fine_and_audit():  # TC-U61 (BR-07, NFR-08)
    loan = open_loan()
    returned = loan.due_date + timedelta(days=3)
    assert loan.close(today=returned, now=NOW, actor_id=5) == 60
    assert loan.returned_on == returned and loan.returned_by == 5 and loan.returned_at == NOW
    assert not loan.is_active
    assert not loan.is_overdue(date(2030, 1, 1))
