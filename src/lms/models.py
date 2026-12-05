"""Domain entities (SQLAlchemy ORM classes with their business behaviour).

The entities hold the rules that only need their own data (domain model pattern); rules that need
queries over many rows are coordinated by the services in ``lms.services``.
"""

from __future__ import annotations

import enum
from datetime import date, datetime, timedelta

from sqlalchemy import Column, Date, DateTime, Enum, ForeignKey, Index, Integer, String, Table, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from lms import rules
from lms.errors import BusinessRuleError, InvalidInputError


class Base(DeclarativeBase):
    pass


def _enum(enum_cls: type[enum.Enum]) -> Enum:
    # Stored as readable text with a CHECK constraint, not as a native enum.
    return Enum(enum_cls, native_enum=False, create_constraint=True, length=20,
                values_callable=lambda e: [m.value for m in e])


# --------------------------------------------------------------------------- accounts


class UserRole(enum.StrEnum):
    LIBRARIAN = "Librarian"
    MEMBER = "Member"


class UserAccount(Base):
    """Login identity of a librarian or member (FR-01). Only a password hash is stored (NFR-02)."""

    __tablename__ = "user_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[UserRole] = mapped_column(_enum(UserRole))

    member: Mapped[Member | None] = relationship(back_populates="account")

    @staticmethod
    def normalize_email(email: str) -> str:
        return email.strip().lower()


# --------------------------------------------------------------------------- members


class MemberCategory(Base):
    """Lending policy per member category (CR-01: BR-01, BR-02). Stored as data, not code."""

    __tablename__ = "member_categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    loan_limit: Mapped[int] = mapped_column(Integer)
    loan_period_days: Mapped[int] = mapped_column(Integer)


class Member(Base):
    """A registered member (FR-08) and the borrowing-eligibility rules BR-01 and BR-03."""

    __tablename__ = "members"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200))
    user_account_id: Mapped[int] = mapped_column(ForeignKey("user_accounts.id"), unique=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("member_categories.id"))
    membership_expires_on: Mapped[date] = mapped_column(Date)
    is_suspended: Mapped[bool] = mapped_column(default=False)

    account: Mapped[UserAccount] = relationship(back_populates="member")
    category: Mapped[MemberCategory] = relationship()
    loans: Mapped[list[Loan]] = relationship(back_populates="member")

    def suspend(self) -> None:
        self.is_suspended = True

    def reactivate(self) -> None:
        self.is_suspended = False

    def ensure_can_borrow(
        self, *, active_loans: int, unpaid_fine_cents: int, has_overdue_loan: bool, today: date
    ) -> None:
        """BR-03 is checked before BR-01, so a blocked member hears the real reason first."""
        if self.is_suspended:
            raise BusinessRuleError("BR-03", "The member account is suspended.")
        if self.membership_expires_on < today:
            raise BusinessRuleError("BR-03", "The membership has expired.")
        if has_overdue_loan:
            raise BusinessRuleError("BR-03", "The member has an overdue loan.")
        if unpaid_fine_cents >= rules.FINE_BLOCK_THRESHOLD_CENTS:
            raise BusinessRuleError(
                "BR-03",
                f"Unpaid fines of {rules.format_azn(unpaid_fine_cents)} AZN reach the limit of "
                f"{rules.format_azn(rules.FINE_BLOCK_THRESHOLD_CENTS)} AZN.",
            )
        if active_loans >= self.category.loan_limit:
            raise BusinessRuleError(
                "BR-01",
                f"The member has {active_loans} active loans; the limit for "
                f"{self.category.code} is {self.category.loan_limit}.",
            )


# --------------------------------------------------------------------------- catalogue

title_authors = Table(
    "title_authors",
    Base.metadata,
    Column("title_id", ForeignKey("titles.id", ondelete="CASCADE"), primary_key=True),
    Column("author_id", ForeignKey("authors.id"), primary_key=True),
)


class Author(Base):
    __tablename__ = "authors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)


class Title(Base):
    """A bibliographic work identified by ISBN (FR-03). Physical items are copies."""

    __tablename__ = "titles"

    id: Mapped[int] = mapped_column(primary_key=True)
    isbn: Mapped[str] = mapped_column(String(13), unique=True)
    name: Mapped[str] = mapped_column(String(300), index=True)
    publication_year: Mapped[int] = mapped_column(Integer)

    authors: Mapped[list[Author]] = relationship(secondary=title_authors, lazy="selectin")
    copies: Mapped[list[Copy]] = relationship(back_populates="title")


class CopyStatus(enum.StrEnum):
    AVAILABLE = "Available"
    ON_LOAN = "OnLoan"
    ON_HOLD = "OnHold"
    LOST = "Lost"
    WITHDRAWN = "Withdrawn"


# State machine of a copy (docs/02-analysis-and-design.md). Every transition maps to a requirement.
ALLOWED_COPY_TRANSITIONS: dict[CopyStatus, frozenset[CopyStatus]] = {
    CopyStatus.AVAILABLE: frozenset({CopyStatus.ON_LOAN, CopyStatus.ON_HOLD, CopyStatus.LOST,
                                     CopyStatus.WITHDRAWN}),
    CopyStatus.ON_LOAN: frozenset({CopyStatus.AVAILABLE, CopyStatus.ON_HOLD, CopyStatus.LOST}),
    CopyStatus.ON_HOLD: frozenset({CopyStatus.ON_LOAN, CopyStatus.ON_HOLD, CopyStatus.AVAILABLE}),
    CopyStatus.LOST: frozenset(),
    CopyStatus.WITHDRAWN: frozenset(),
}


class Copy(Base):
    """One physical item of a title, identified by a unique barcode (FR-04)."""

    __tablename__ = "copies"

    id: Mapped[int] = mapped_column(primary_key=True)
    title_id: Mapped[int] = mapped_column(ForeignKey("titles.id"), index=True)
    barcode: Mapped[str] = mapped_column(String(50), unique=True)
    status: Mapped[CopyStatus] = mapped_column(_enum(CopyStatus), default=CopyStatus.AVAILABLE)
    # Optimistic concurrency (NFR-04): SQLAlchemy adds "WHERE version = ?" to every UPDATE.
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    title: Mapped[Title] = relationship(back_populates="copies")

    __mapper_args__ = {"version_id_col": version}

    @staticmethod
    def can_transition(source: CopyStatus, target: CopyStatus) -> bool:
        return target in ALLOWED_COPY_TRANSITIONS[source]

    def transition_to(self, target: CopyStatus) -> None:
        if not Copy.can_transition(self.status, target):
            raise BusinessRuleError(
                "COPY-STATE", f"A copy cannot change from {self.status.value} to {target.value}."
            )
        self.status = target

    def ensure_can_be_lent_to(self, member_id: int, hold_member_id: int | None) -> None:
        """BR-04: lendable if Available, or OnHold for the same member."""
        if self.status == CopyStatus.AVAILABLE:
            return
        if self.status == CopyStatus.ON_HOLD and hold_member_id == member_id:
            return
        reason = ("is on hold for another member" if self.status == CopyStatus.ON_HOLD
                  else f"is {self.status.value}")
        raise BusinessRuleError("BR-04", f"Copy {self.barcode} {reason} and cannot be lent.")


# --------------------------------------------------------------------------- circulation


class Loan(Base):
    """Lending of one copy to one member (FR-11 to FR-13)."""

    __tablename__ = "loans"

    id: Mapped[int] = mapped_column(primary_key=True)
    copy_id: Mapped[int] = mapped_column(ForeignKey("copies.id"))
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    checked_out_on: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date)
    returned_on: Mapped[date | None] = mapped_column(Date, default=None)
    renewal_count: Mapped[int] = mapped_column(Integer, default=0)
    fine_cents: Mapped[int] = mapped_column(Integer, default=0)
    # Audit fields (NFR-08)
    checked_out_at: Mapped[datetime] = mapped_column(DateTime)
    checked_out_by: Mapped[int] = mapped_column(ForeignKey("user_accounts.id"))
    returned_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    returned_by: Mapped[int | None] = mapped_column(ForeignKey("user_accounts.id"), default=None)

    copy: Mapped[Copy] = relationship()
    member: Mapped[Member] = relationship(back_populates="loans")

    __table_args__ = (
        # NFR-04: at most one open loan per copy, enforced by the database itself.
        Index("ux_loans_open_copy", "copy_id", unique=True,
              sqlite_where=text("returned_on IS NULL")),
    )

    @classmethod
    def open(cls, *, copy: Copy, member: Member, today: date, now: datetime, actor_id: int) -> Loan:
        """BR-02: due date = check-out date + loan period of the member's category."""
        return cls(
            copy=copy,
            member=member,
            checked_out_on=today,
            due_date=today + timedelta(days=member.category.loan_period_days),
            renewal_count=0,
            fine_cents=0,
            checked_out_at=now,
            checked_out_by=actor_id,
        )

    @property
    def is_active(self) -> bool:
        return self.returned_on is None

    def is_overdue(self, today: date) -> bool:
        return self.is_active and today > self.due_date

    def renew(self, *, today: date, title_has_active_reservation: bool, loan_period_days: int) -> None:
        """BR-05: max 2 renewals, not overdue, nobody waiting; extends from the current due date."""
        if not self.is_active:
            raise BusinessRuleError("BR-05", "A returned loan cannot be renewed.")
        if self.renewal_count >= rules.MAX_RENEWALS:
            raise BusinessRuleError("BR-05", f"The loan was already renewed {rules.MAX_RENEWALS} times.")
        if self.is_overdue(today):
            raise BusinessRuleError("BR-05", "An overdue loan cannot be renewed.")
        if title_has_active_reservation:
            raise BusinessRuleError("BR-05", "Another member has reserved this title.")
        self.due_date = self.due_date + timedelta(days=loan_period_days)
        self.renewal_count += 1

    def close(self, *, today: date, now: datetime, actor_id: int) -> int:
        """FR-12: closes the loan and records the fine (BR-07). Returns the fine in qepik."""
        if not self.is_active:
            raise BusinessRuleError("LOAN-CLOSED", "This loan is already returned.")
        self.returned_on = today
        self.returned_at = now
        self.returned_by = actor_id
        self.fine_cents = rules.calculate_fine_cents(self.due_date, today)
        return self.fine_cents


class ReservationStatus(enum.StrEnum):
    WAITING = "Waiting"
    READY_FOR_PICKUP = "ReadyForPickup"
    FULFILLED = "Fulfilled"
    CANCELLED = "Cancelled"
    EXPIRED = "Expired"


ACTIVE_RESERVATION_STATUSES = (ReservationStatus.WAITING, ReservationStatus.READY_FOR_PICKUP)


class Reservation(Base):
    """A member's place in the FIFO queue for a title (FR-14 to FR-17). FIFO order = id order."""

    __tablename__ = "reservations"

    id: Mapped[int] = mapped_column(primary_key=True)
    title_id: Mapped[int] = mapped_column(ForeignKey("titles.id"), index=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[ReservationStatus] = mapped_column(_enum(ReservationStatus))
    held_copy_id: Mapped[int | None] = mapped_column(ForeignKey("copies.id"), default=None)
    hold_expires_on: Mapped[date | None] = mapped_column(Date, default=None)

    title: Mapped[Title] = relationship()
    held_copy: Mapped[Copy | None] = relationship()

    @property
    def is_active(self) -> bool:
        return self.status in ACTIVE_RESERVATION_STATUSES

    def _require(self, *allowed: ReservationStatus) -> None:
        if self.status not in allowed:
            raise BusinessRuleError(
                "RES-STATE", f"Reservation is {self.status.value}; this action is not possible."
            )

    def mark_ready(self, copy: Copy, today: date) -> None:
        """FR-15 / BR-08: hold the copy for this member for HOLD_DAYS days."""
        self._require(ReservationStatus.WAITING)
        self.status = ReservationStatus.READY_FOR_PICKUP
        self.held_copy = copy
        self.hold_expires_on = today + timedelta(days=rules.HOLD_DAYS)

    def fulfil(self) -> None:
        self._require(ReservationStatus.READY_FOR_PICKUP)
        self.status = ReservationStatus.FULFILLED

    def cancel(self) -> None:
        self._require(*ACTIVE_RESERVATION_STATUSES)
        self.status = ReservationStatus.CANCELLED

    def is_hold_expired(self, today: date) -> bool:
        return (self.status == ReservationStatus.READY_FOR_PICKUP
                and self.hold_expires_on is not None and today > self.hold_expires_on)

    def expire(self) -> None:
        self._require(ReservationStatus.READY_FOR_PICKUP)
        self.status = ReservationStatus.EXPIRED


class FinePayment(Base):
    """A payment recorded by a librarian (FR-18). The balance is derived, never stored (3NF)."""

    __tablename__ = "fine_payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    amount_cents: Mapped[int] = mapped_column(Integer)
    paid_at: Mapped[datetime] = mapped_column(DateTime)
    recorded_by: Mapped[int] = mapped_column(ForeignKey("user_accounts.id"))

    @staticmethod
    def validate_amount(amount_cents: int, balance_cents: int) -> None:
        if amount_cents <= 0:
            raise InvalidInputError("VAL-AMOUNT", "Payment amount must be greater than 0.")
        if amount_cents > balance_cents:
            raise BusinessRuleError(
                "FINE-01",
                f"Payment {rules.format_azn(amount_cents)} AZN exceeds the unpaid balance "
                f"{rules.format_azn(balance_cents)} AZN.",
            )
