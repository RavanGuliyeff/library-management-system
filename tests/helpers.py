"""Shared test helpers."""

from datetime import UTC, date, datetime, timedelta

from lms.models import Member, UserAccount, UserRole

TODAY = date(2026, 12, 1)


class FixedClock:
    """A clock the test controls (replaces SystemClock)."""

    def __init__(self, today: date = TODAY) -> None:
        self._today = today

    def today(self) -> date:
        return self._today

    def utcnow(self) -> datetime:
        noon = datetime(self._today.year, self._today.month, self._today.day, 12, tzinfo=UTC)
        return noon.replace(tzinfo=None)

    def advance(self, days: int) -> None:
        self._today += timedelta(days=days)

    def set(self, today: date) -> None:
        self._today = today


def make_member(*, suspended: bool = False, expires_on: date = date(2027, 12, 31)) -> Member:
    account = UserAccount(email="m@test.az", role=UserRole.MEMBER, password_hash="x")
    return Member(full_name="Test Member", account=account,
                  membership_expires_on=expires_on, is_suspended=suspended)
