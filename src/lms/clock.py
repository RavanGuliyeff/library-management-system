"""Clock abstraction. Rules depend on dates, so the clock is injected and replaced in tests."""

from datetime import UTC, date, datetime
from typing import Protocol


class Clock(Protocol):
    def today(self) -> date: ...

    def utcnow(self) -> datetime: ...


class SystemClock:
    def today(self) -> date:
        return date.today()

    def utcnow(self) -> datetime:
        # SQLite has no time zones: timestamps are stored as naive UTC.
        return datetime.now(UTC).replace(tzinfo=None)
