"""Pure business rules from the requirements (Section 4). No database access here."""

from datetime import date

from lms.errors import BusinessRuleError, InvalidInputError

# BR-01: maximum number of active loans per member
MAX_ACTIVE_LOANS = 5
# BR-02: loan period in days
LOAN_PERIOD_DAYS = 14
# BR-03: unpaid fines at or above this amount block borrowing (stored in qepik, 1 AZN = 100 qepik).
FINE_BLOCK_THRESHOLD_CENTS = 500
# BR-05
MAX_RENEWALS = 2
# BR-06
MAX_ACTIVE_RESERVATIONS = 3
# BR-07
FINE_PER_DAY_CENTS = 20
MAX_FINE_PER_LOAN_CENTS = 1000
# BR-08
HOLD_DAYS = 3


def calculate_fine_cents(due_date: date, return_date: date) -> int:
    """BR-07: 0.20 AZN per overdue calendar day, at most 10.00 AZN per loan."""
    overdue_days = (return_date - due_date).days
    if overdue_days <= 0:
        return 0
    return min(overdue_days * FINE_PER_DAY_CENTS, MAX_FINE_PER_LOAN_CENTS)


def normalize_isbn(raw: str) -> str:
    return raw.replace("-", "").replace(" ", "").strip().upper()


def is_valid_isbn(normalized: str) -> bool:
    """13 digits (ISBN-13) or 9 digits + digit/'X' (ISBN-10). The check digit is not verified."""
    if len(normalized) == 13:
        return normalized.isascii() and normalized.isdigit()
    if len(normalized) == 10:
        head, last = normalized[:9], normalized[9]
        return head.isascii() and head.isdigit() and (last.isdigit() or last == "X")
    return False


def validate_isbn(raw: str) -> str:
    normalized = normalize_isbn(raw or "")
    if not is_valid_isbn(normalized):
        raise InvalidInputError(
            "VAL-ISBN", "ISBN must have 10 or 13 characters (digits; an ISBN-10 may end with X)."
        )
    return normalized


def ensure_can_reserve(
    *,
    any_copy_available: bool,
    member_borrows_title: bool,
    member_already_reserved: bool,
    member_active_reservations: int,
) -> None:
    """BR-06: reservation is only for titles with no available copy, once per title, max 3."""
    if any_copy_available:
        raise BusinessRuleError("BR-06", "A copy of this title is available; borrow it instead.")
    if member_borrows_title:
        raise BusinessRuleError("BR-06", "The member already borrows a copy of this title.")
    if member_already_reserved:
        raise BusinessRuleError("BR-06", "The member already has an active reservation for this title.")
    if member_active_reservations >= MAX_ACTIVE_RESERVATIONS:
        raise BusinessRuleError(
            "BR-06", f"The member already has {MAX_ACTIVE_RESERVATIONS} active reservations."
        )


def format_azn(cents: int) -> str:
    return f"{cents / 100:.2f}"
