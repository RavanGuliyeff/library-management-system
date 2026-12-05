"""BR-07 fines — boundary value analysis (BVA) on the number of overdue days.

Boundaries: 0 days (on time) / 1 day (first fined day) and 50 days (cap reached: 50 x 0.20 = 10.00)
/ 51 days (cap applies).
"""

from datetime import date, timedelta

import pytest

from lms.rules import calculate_fine_cents

DUE = date(2026, 12, 1)


@pytest.mark.parametrize(
    ("tc", "days_late", "expected_cents"),
    [
        ("TC-U01", -5, 0),    # returned early
        ("TC-U02", -1, 0),    # just before due date
        ("TC-U03", 0, 0),     # on the due date (AC-12.1)
        ("TC-U04", 1, 20),    # first overdue day
        ("TC-U05", 3, 60),    # AC-12.2
        ("TC-U06", 49, 980),  # just below the cap
        ("TC-U07", 50, 1000), # exactly at the cap
        ("TC-U08", 51, 1000), # just above the cap
        ("TC-U09", 60, 1000), # AC-12.3
    ],
)
def test_fine_by_days_late(tc, days_late, expected_cents):
    assert calculate_fine_cents(DUE, DUE + timedelta(days=days_late)) == expected_cents
