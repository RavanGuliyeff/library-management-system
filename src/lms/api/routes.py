"""REST endpoints. Each endpoint names the requirement it implements."""

from fastapi import APIRouter, Query, status

from lms.api.deps import ActorDep, CirculationDep, ClockDep, LibrarianDep, SessionDep, SettingsDep
from lms.api.schemas import (
    CheckOutRequest,
    CopyCreate,
    CopyOut,
    CopyStatusUpdate,
    ExpireHoldsOut,
    FineBalanceOut,
    LoanOut,
    LoginRequest,
    MemberCreate,
    MemberOut,
    PaymentCreate,
    ReservationCreate,
    ReservationOut,
    ReturnOut,
    ReturnRequest,
    TitleCreate,
    TitleOut,
    TokenResponse,
    money,
)
from lms.errors import InvalidInputError
from lms.models import Loan, Member, Title
from lms.services import auth, catalog, members
from lms.services.circulation import ReservationView

# ------------------------------------------------------------------ mappers


def _title_out(title: Title, available: int | None = None, total: int | None = None) -> TitleOut:
    return TitleOut(id=title.id, isbn=title.isbn, name=title.name,
                    publication_year=title.publication_year,
                    authors=[a.name for a in title.authors],
                    available_copies=available, total_copies=total)


def _member_out(member: Member) -> MemberOut:
    return MemberOut(id=member.id, full_name=member.full_name, email=member.account.email,
                     category=member.category.code,
                     membership_expires_on=member.membership_expires_on,
                     is_suspended=member.is_suspended)


def _loan_out(loan: Loan) -> LoanOut:
    return LoanOut(id=loan.id, member_id=loan.member_id, copy_id=loan.copy_id,
                   barcode=loan.copy.barcode, title=loan.copy.title.name,
                   checked_out_on=loan.checked_out_on, due_date=loan.due_date,
                   returned_on=loan.returned_on, renewal_count=loan.renewal_count,
                   fine=money(loan.fine_cents))


def _reservation_out(view: ReservationView) -> ReservationOut:
    r = view.reservation
    return ReservationOut(id=r.id, title_id=r.title_id, member_id=r.member_id, status=r.status,
                          queue_position=view.queue_position, hold_expires_on=r.hold_expires_on)


# ------------------------------------------------------------------ auth

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])


@auth_router.post("/login", response_model=TokenResponse, summary="FR-01 Log in")
def login(body: LoginRequest, session: SessionDep, settings: SettingsDep) -> TokenResponse:
    return TokenResponse(access_token=auth.login(session, settings, body.email, body.password))


# ------------------------------------------------------------------ catalogue

catalog_router = APIRouter(tags=["Catalogue"])


@catalog_router.get("/titles", response_model=list[TitleOut], summary="FR-05 Search titles (public)")
def search_titles(session: SessionDep, q: str = Query(min_length=1, max_length=100)) -> list[TitleOut]:
    return [_title_out(r.title, r.available_copies, r.total_copies)
            for r in catalog.search_titles(session, q)]


@catalog_router.post("/titles", response_model=TitleOut, status_code=status.HTTP_201_CREATED,
                     summary="FR-03 Add a title")
def add_title(body: TitleCreate, session: SessionDep, _: LibrarianDep) -> TitleOut:
    title = catalog.add_title(session, isbn=body.isbn, name=body.name,
                              publication_year=body.publication_year, authors=body.authors)
    return _title_out(title, 0, 0)


@catalog_router.post("/titles/{title_id}/copies", response_model=CopyOut,
                     status_code=status.HTTP_201_CREATED, summary="FR-04 Add a copy")
def add_copy(title_id: int, body: CopyCreate, session: SessionDep, clock: ClockDep,
             _: LibrarianDep) -> CopyOut:
    return CopyOut.model_validate(
        catalog.add_copy(session, title_id=title_id, barcode=body.barcode, today=clock.today()))


@catalog_router.patch("/copies/{copy_id}/status", response_model=CopyOut,
                      summary="FR-06 Mark a copy Lost or Withdrawn")
def mark_copy(copy_id: int, body: CopyStatusUpdate, session: SessionDep, _: LibrarianDep) -> CopyOut:
    return CopyOut.model_validate(catalog.mark_copy(session, copy_id=copy_id, status=body.status))


# ------------------------------------------------------------------ members

members_router = APIRouter(prefix="/members", tags=["Members"])


@members_router.post("", response_model=MemberOut, status_code=status.HTTP_201_CREATED,
                     summary="FR-08 Register a member")
def register_member(body: MemberCreate, session: SessionDep, _: LibrarianDep) -> MemberOut:
    member = members.register_member(session, full_name=body.full_name, email=body.email,
                                     password=body.password, category_code=body.category,
                                     membership_expires_on=body.membership_expires_on)
    return _member_out(member)


@members_router.get("/{member_id}", response_model=MemberOut, summary="Member profile")
def get_member(member_id: int, session: SessionDep, actor: ActorDep) -> MemberOut:
    actor.ensure_self_or_librarian(member_id)
    return _member_out(members.get_member(session, member_id))


@members_router.post("/{member_id}/suspend", response_model=MemberOut, summary="FR-09 Suspend")
def suspend(member_id: int, session: SessionDep, _: LibrarianDep) -> MemberOut:
    return _member_out(members.set_suspended(session, member_id, True))


@members_router.post("/{member_id}/reactivate", response_model=MemberOut, summary="FR-09 Reactivate")
def reactivate(member_id: int, session: SessionDep, _: LibrarianDep) -> MemberOut:
    return _member_out(members.set_suspended(session, member_id, False))


@members_router.get("/{member_id}/loans", response_model=list[LoanOut], summary="FR-19 Member's loans")
def member_loans(member_id: int, service: CirculationDep, actor: ActorDep,
                 include_returned: bool = False) -> list[LoanOut]:
    return [_loan_out(loan) for loan in
            service.member_loans(member_id=member_id, actor=actor, active_only=not include_returned)]


@members_router.get("/{member_id}/reservations", response_model=list[ReservationOut],
                    summary="FR-19 Member's active reservations")
def member_reservations(member_id: int, service: CirculationDep, actor: ActorDep) -> list[ReservationOut]:
    return [_reservation_out(v) for v in service.member_reservations(member_id=member_id, actor=actor)]


@members_router.get("/{member_id}/fines", response_model=FineBalanceOut, summary="FR-19 Unpaid fines")
def member_fines(member_id: int, service: CirculationDep, actor: ActorDep,
                 session: SessionDep) -> FineBalanceOut:
    actor.ensure_self_or_librarian(member_id)
    members.get_member(session, member_id)
    return FineBalanceOut(member_id=member_id, unpaid=money(service.fine_balance_cents(member_id)))


@members_router.post("/{member_id}/payments", response_model=FineBalanceOut,
                     summary="FR-18 Record a fine payment")
def record_payment(member_id: int, body: PaymentCreate, service: CirculationDep,
                   actor: LibrarianDep) -> FineBalanceOut:
    balance = service.record_payment(member_id=member_id, amount_cents=body.to_cents(), actor=actor)
    return FineBalanceOut(member_id=member_id, unpaid=money(balance))


# ------------------------------------------------------------------ circulation

circulation_router = APIRouter(tags=["Circulation"])


@circulation_router.post("/loans", response_model=LoanOut, status_code=status.HTTP_201_CREATED,
                         summary="FR-11 Check out a copy")
def check_out(body: CheckOutRequest, service: CirculationDep, actor: LibrarianDep) -> LoanOut:
    return _loan_out(service.check_out(member_id=body.member_id, barcode=body.barcode, actor=actor))


@circulation_router.post("/returns", response_model=ReturnOut, summary="FR-12 Return a copy")
def return_copy(body: ReturnRequest, service: CirculationDep, actor: LibrarianDep) -> ReturnOut:
    result = service.return_copy(barcode=body.barcode, actor=actor)
    return ReturnOut(loan=_loan_out(result.loan), fine=money(result.fine_cents),
                     copy_status=result.copy_status, held_for_member_id=result.held_for_member_id)


@circulation_router.post("/loans/{loan_id}/renew", response_model=LoanOut, summary="FR-13 Renew a loan")
def renew(loan_id: int, service: CirculationDep, actor: ActorDep) -> LoanOut:
    return _loan_out(service.renew(loan_id=loan_id, actor=actor))


@circulation_router.get("/loans/overdue", response_model=list[LoanOut], summary="FR-20 Overdue loans")
def overdue(service: CirculationDep, actor: LibrarianDep) -> list[LoanOut]:
    return [_loan_out(loan) for loan in service.overdue_loans(actor=actor)]


@circulation_router.post("/reservations", response_model=ReservationOut,
                         status_code=status.HTTP_201_CREATED, summary="FR-14 Reserve a title")
def reserve(body: ReservationCreate, service: CirculationDep, actor: ActorDep) -> ReservationOut:
    member_id = body.member_id if actor.is_librarian else actor.member_id
    if member_id is None:
        raise InvalidInputError("VAL-MEMBER", "member_id is required when a librarian reserves.")
    return _reservation_out(service.reserve(member_id=member_id, title_id=body.title_id, actor=actor))


@circulation_router.delete("/reservations/{reservation_id}", response_model=ReservationOut,
                           summary="FR-17 Cancel a reservation")
def cancel_reservation(reservation_id: int, service: CirculationDep, actor: ActorDep) -> ReservationOut:
    reservation = service.cancel_reservation(reservation_id=reservation_id, actor=actor)
    return _reservation_out(ReservationView(reservation, None))


@circulation_router.post("/holds/expire", response_model=ExpireHoldsOut,
                         summary="FR-16 Expire old holds (run daily)")
def expire_holds(service: CirculationDep, actor: LibrarianDep) -> ExpireHoldsOut:
    return ExpireHoldsOut(expired=service.expire_holds(actor=actor))
