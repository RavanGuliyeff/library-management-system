"""Request and response models (DTOs). Money is returned as a string with two decimals."""

from datetime import date

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from lms.models import CopyStatus, ReservationStatus
from lms.rules import format_azn


class LoginRequest(BaseModel):
    # Plain str on purpose (DEF-02): login must not re-validate the format of a stored e-mail,
    # e.g. the seeded staff account on the reserved ".local" domain.
    email: str = Field(min_length=3, max_length=254)
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TitleCreate(BaseModel):
    isbn: str = Field(examples=["978-0-13-468599-1"])
    name: str
    publication_year: int
    authors: list[str] = Field(min_length=1)


class TitleOut(BaseModel):
    id: int
    isbn: str
    name: str
    publication_year: int
    authors: list[str]
    available_copies: int | None = None
    total_copies: int | None = None


class CopyCreate(BaseModel):
    barcode: str


class CopyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title_id: int
    barcode: str
    status: CopyStatus


class CopyStatusUpdate(BaseModel):
    status: CopyStatus


class MemberCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str = Field(min_length=8)
    category: str = Field(examples=["Student", "Staff"])
    membership_expires_on: date


class MemberOut(BaseModel):
    id: int
    full_name: str
    email: str
    category: str
    membership_expires_on: date
    is_suspended: bool


class CheckOutRequest(BaseModel):
    member_id: int
    barcode: str


class ReturnRequest(BaseModel):
    barcode: str


class LoanOut(BaseModel):
    id: int
    member_id: int
    copy_id: int
    barcode: str
    title: str
    checked_out_on: date
    due_date: date
    returned_on: date | None
    renewal_count: int
    fine: str


class ReturnOut(BaseModel):
    loan: LoanOut
    fine: str
    copy_status: CopyStatus
    held_for_member_id: int | None


class ReservationCreate(BaseModel):
    title_id: int
    member_id: int | None = Field(default=None,
                                  description="Required when a librarian reserves for a member.")


class ReservationOut(BaseModel):
    id: int
    title_id: int
    member_id: int
    status: ReservationStatus
    queue_position: int | None
    hold_expires_on: date | None


class FineBalanceOut(BaseModel):
    member_id: int
    unpaid: str


class PaymentCreate(BaseModel):
    amount: str = Field(pattern=r"^\d+(\.\d{1,2})?$", examples=["2.40"])

    def to_cents(self) -> int:
        whole, _, frac = self.amount.partition(".")
        return int(whole) * 100 + int((frac + "00")[:2])


class ExpireHoldsOut(BaseModel):
    expired: int


def money(cents: int) -> str:
    return format_azn(cents)
