"""Circulation use cases: check-out, return, renewal, reservations, holds and fines (FR-11 to FR-20)."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from lms import rules
from lms.clock import Clock
from lms.errors import BusinessRuleError, ConflictError, NotFoundError
from lms.models import (
    ACTIVE_RESERVATION_STATUSES,
    Copy,
    CopyStatus,
    FinePayment,
    Loan,
    Member,
    Reservation,
    ReservationStatus,
    Title,
)
from lms.services.actor import Actor


@dataclass(frozen=True)
class ReturnResult:
    loan: Loan
    fine_cents: int
    copy_status: CopyStatus
    held_for_member_id: int | None


@dataclass(frozen=True)
class ReservationView:
    reservation: Reservation
    queue_position: int | None  # only for Waiting reservations


class CirculationService:
    def __init__(self, session: Session, clock: Clock) -> None:
        self.session = session
        self.clock = clock

    # ------------------------------------------------------------------ helpers

    def _member(self, member_id: int) -> Member:
        member = self.session.get(Member, member_id)
        if member is None:
            raise NotFoundError("NF-MEMBER", f"Member {member_id} not found.")
        return member

    def _copy_by_barcode(self, barcode: str) -> Copy:
        copy = self.session.scalar(select(Copy).where(Copy.barcode == barcode.strip()))
        if copy is None:
            raise NotFoundError("NF-COPY", f"No copy with barcode {barcode}.")
        return copy

    def _active_reservation_for_held_copy(self, copy_id: int) -> Reservation | None:
        return self.session.scalar(select(Reservation).where(
            Reservation.held_copy_id == copy_id,
            Reservation.status == ReservationStatus.READY_FOR_PICKUP,
        ))

    def _next_waiting(self, title_id: int) -> Reservation | None:
        """FIFO: the oldest waiting reservation (lowest id) is served first."""
        return self.session.scalar(
            select(Reservation)
            .where(Reservation.title_id == title_id, Reservation.status == ReservationStatus.WAITING)
            .order_by(Reservation.id)
            .limit(1)
        )

    def _commit(self) -> None:
        """Turns concurrent-update failures into 409 Conflict (NFR-04)."""
        try:
            self.session.commit()
        except (StaleDataError, IntegrityError) as exc:
            self.session.rollback()
            raise ConflictError(
                "CONCURRENCY", "The copy was changed by another request. Please try again."
            ) from exc

    def _pass_copy_to_next_reservation(self, copy: Copy, today: date) -> int | None:
        """FR-15/FR-16: hold the copy for the next member in the queue, or make it Available."""
        next_reservation = self._next_waiting(copy.title_id)
        if next_reservation is None:
            copy.transition_to(CopyStatus.AVAILABLE)
            return None
        copy.transition_to(CopyStatus.ON_HOLD)
        next_reservation.mark_ready(copy, today)
        return next_reservation.member_id

    # ------------------------------------------------------------------ fines

    def fine_balance_cents(self, member_id: int) -> int:
        """Unpaid fines = all loan fines − all payments. Derived, never stored."""
        fines = self.session.scalar(
            select(func.coalesce(func.sum(Loan.fine_cents), 0)).where(Loan.member_id == member_id)
        )
        paid = self.session.scalar(
            select(func.coalesce(func.sum(FinePayment.amount_cents), 0))
            .where(FinePayment.member_id == member_id)
        )
        return int(fines) - int(paid)

    def record_payment(self, *, member_id: int, amount_cents: int, actor: Actor) -> int:
        """FR-18. Returns the new balance."""
        actor.ensure_librarian()
        self._member(member_id)
        FinePayment.validate_amount(amount_cents, self.fine_balance_cents(member_id))
        self.session.add(FinePayment(member_id=member_id, amount_cents=amount_cents,
                                     paid_at=self.clock.utcnow(), recorded_by=actor.user_id))
        self._commit()
        return self.fine_balance_cents(member_id)

    # ------------------------------------------------------------------ check-out / return

    def check_out(self, *, member_id: int, barcode: str, actor: Actor) -> Loan:
        """FR-11 with BR-01 to BR-04."""
        actor.ensure_librarian()
        today = self.clock.today()
        member = self._member(member_id)
        copy = self._copy_by_barcode(barcode)

        active_loans = self.session.scalars(
            select(Loan).where(Loan.member_id == member_id, Loan.returned_on.is_(None))
        ).all()
        member.ensure_can_borrow(
            active_loans=len(active_loans),
            unpaid_fine_cents=self.fine_balance_cents(member_id),
            has_overdue_loan=any(loan.is_overdue(today) for loan in active_loans),
            today=today,
        )

        hold = None
        if copy.status == CopyStatus.ON_HOLD:
            hold = self._active_reservation_for_held_copy(copy.id)
        copy.ensure_can_be_lent_to(member_id, hold.member_id if hold else None)
        if hold is not None:
            hold.fulfil()  # AC-11.6

        copy.transition_to(CopyStatus.ON_LOAN)
        loan = Loan.open(copy=copy, member=member, today=today, now=self.clock.utcnow(),
                         actor_id=actor.user_id)
        self.session.add(loan)
        self._commit()
        return loan

    def return_copy(self, *, barcode: str, actor: Actor) -> ReturnResult:
        """FR-12 and FR-15."""
        actor.ensure_librarian()
        today = self.clock.today()
        copy = self._copy_by_barcode(barcode)
        loan = self.session.scalar(
            select(Loan).where(Loan.copy_id == copy.id, Loan.returned_on.is_(None))
        )
        if loan is None:
            raise BusinessRuleError("LOAN-NONE", f"Copy {copy.barcode} is not on loan.")

        fine = loan.close(today=today, now=self.clock.utcnow(), actor_id=actor.user_id)
        held_for = self._pass_copy_to_next_reservation(copy, today)
        self._commit()
        return ReturnResult(loan=loan, fine_cents=fine, copy_status=copy.status,
                            held_for_member_id=held_for)

    # ------------------------------------------------------------------ renewal

    def renew(self, *, loan_id: int, actor: Actor) -> Loan:
        """FR-13 with BR-05."""
        loan = self.session.get(Loan, loan_id)
        if loan is None:
            raise NotFoundError("NF-LOAN", f"Loan {loan_id} not found.")
        actor.ensure_self_or_librarian(loan.member_id)
        has_reservation = self.session.scalar(
            select(func.count(Reservation.id)).where(
                Reservation.title_id == loan.copy.title_id,
                Reservation.status.in_(ACTIVE_RESERVATION_STATUSES),
            )
        ) > 0
        loan.renew(today=self.clock.today(), title_has_active_reservation=has_reservation,
                   loan_period_days=loan.member.category.loan_period_days)
        self._commit()
        return loan

    # ------------------------------------------------------------------ reservations

    def reserve(self, *, member_id: int, title_id: int, actor: Actor) -> ReservationView:
        """FR-14 with BR-06."""
        actor.ensure_self_or_librarian(member_id)
        self._member(member_id)
        if self.session.get(Title, title_id) is None:
            raise NotFoundError("NF-TITLE", f"Title {title_id} not found.")

        any_available = self.session.scalar(select(func.count(Copy.id)).where(
            Copy.title_id == title_id, Copy.status == CopyStatus.AVAILABLE)) > 0
        borrows = self.session.scalar(select(func.count(Loan.id)).join(Loan.copy).where(
            Loan.member_id == member_id, Loan.returned_on.is_(None), Copy.title_id == title_id)) > 0
        member_active = self.session.scalars(select(Reservation).where(
            Reservation.member_id == member_id,
            Reservation.status.in_(ACTIVE_RESERVATION_STATUSES))).all()

        rules.ensure_can_reserve(
            any_copy_available=any_available,
            member_borrows_title=borrows,
            member_already_reserved=any(r.title_id == title_id for r in member_active),
            member_active_reservations=len(member_active),
        )
        reservation = Reservation(title_id=title_id, member_id=member_id,
                                  created_at=self.clock.utcnow(), status=ReservationStatus.WAITING)
        self.session.add(reservation)
        self._commit()
        return ReservationView(reservation, self.queue_position(reservation))

    def queue_position(self, reservation: Reservation) -> int | None:
        if reservation.status != ReservationStatus.WAITING:
            return None
        return self.session.scalar(select(func.count(Reservation.id)).where(
            Reservation.title_id == reservation.title_id,
            Reservation.status == ReservationStatus.WAITING,
            Reservation.id <= reservation.id,
        ))

    def cancel_reservation(self, *, reservation_id: int, actor: Actor) -> Reservation:
        """FR-17: a held copy is passed to the next member in the queue."""
        reservation = self.session.get(Reservation, reservation_id)
        if reservation is None:
            raise NotFoundError("NF-RESERVATION", f"Reservation {reservation_id} not found.")
        actor.ensure_self_or_librarian(reservation.member_id)
        is_ready = reservation.status == ReservationStatus.READY_FOR_PICKUP
        held_copy = reservation.held_copy if is_ready else None
        reservation.cancel()
        if held_copy is not None:
            self._pass_copy_to_next_reservation(held_copy, self.clock.today())
        self._commit()
        return reservation

    def expire_holds(self, *, actor: Actor) -> int:
        """FR-16: expire holds older than HOLD_DAYS. Returns the number of expired holds."""
        actor.ensure_librarian()
        today = self.clock.today()
        ready = self.session.scalars(select(Reservation).where(
            Reservation.status == ReservationStatus.READY_FOR_PICKUP,
            Reservation.hold_expires_on < today,
        ).order_by(Reservation.id)).all()
        for reservation in ready:
            copy = reservation.held_copy
            reservation.expire()
            self.session.flush()  # the next query must not see this reservation as waiting
            self._pass_copy_to_next_reservation(copy, today)
        self._commit()
        return len(ready)

    # ------------------------------------------------------------------ views

    def member_loans(self, *, member_id: int, actor: Actor, active_only: bool = True) -> list[Loan]:
        """FR-19."""
        actor.ensure_self_or_librarian(member_id)
        self._member(member_id)
        stmt = select(Loan).where(Loan.member_id == member_id).order_by(Loan.due_date)
        if active_only:
            stmt = stmt.where(Loan.returned_on.is_(None))
        return list(self.session.scalars(stmt).all())

    def member_reservations(self, *, member_id: int, actor: Actor) -> list[ReservationView]:
        """FR-19: active reservations with their queue position."""
        actor.ensure_self_or_librarian(member_id)
        self._member(member_id)
        reservations = self.session.scalars(select(Reservation).where(
            Reservation.member_id == member_id,
            Reservation.status.in_(ACTIVE_RESERVATION_STATUSES),
        ).order_by(Reservation.id)).all()
        return [ReservationView(r, self.queue_position(r)) for r in reservations]

    def overdue_loans(self, *, actor: Actor) -> list[Loan]:
        """FR-20."""
        actor.ensure_librarian()
        return list(self.session.scalars(select(Loan).where(
            Loan.returned_on.is_(None), Loan.due_date < self.clock.today(),
        ).order_by(Loan.due_date)).all())
