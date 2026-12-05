"""Member use cases: FR-08, FR-09."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from lms.errors import ConflictError, InvalidInputError, NotFoundError
from lms.models import Member, MemberCategory, UserAccount, UserRole
from lms.security import hash_password

MIN_PASSWORD_LENGTH = 8


def register_member(session: Session, *, full_name: str, email: str, password: str,
                    category_code: str, membership_expires_on: date) -> Member:
    if not full_name or not full_name.strip():
        raise InvalidInputError("VAL-NAME", "Full name is required.")
    if len(password or "") < MIN_PASSWORD_LENGTH:
        raise InvalidInputError("VAL-PASSWORD",
                                f"Password must have at least {MIN_PASSWORD_LENGTH} characters.")
    category = session.scalar(select(MemberCategory).where(MemberCategory.code == category_code))
    if category is None:
        raise InvalidInputError("VAL-CATEGORY", f"Unknown member category '{category_code}'.")
    email = UserAccount.normalize_email(email)
    if session.scalar(select(UserAccount.id).where(UserAccount.email == email)) is not None:
        raise ConflictError("DUP-EMAIL", f"The e-mail {email} is already registered.")

    account = UserAccount(email=email, role=UserRole.MEMBER, password_hash=hash_password(password))
    member = Member(full_name=full_name.strip(), account=account, category=category,
                    membership_expires_on=membership_expires_on, is_suspended=False)
    session.add(member)
    session.commit()
    return member


def get_member(session: Session, member_id: int) -> Member:
    member = session.get(Member, member_id)
    if member is None:
        raise NotFoundError("NF-MEMBER", f"Member {member_id} not found.")
    return member


def set_suspended(session: Session, member_id: int, suspended: bool) -> Member:
    member = get_member(session, member_id)
    if suspended:
        member.suspend()
    else:
        member.reactivate()
    session.commit()
    return member
