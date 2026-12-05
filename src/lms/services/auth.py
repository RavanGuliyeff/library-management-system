"""FR-01: login."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from lms.config import Settings
from lms.errors import AuthenticationError
from lms.models import UserAccount
from lms.security import create_access_token, verify_password


def login(session: Session, settings: Settings, email: str, password: str) -> str:
    account = session.scalar(
        select(UserAccount).where(UserAccount.email == UserAccount.normalize_email(email))
    )
    # Same message for unknown e-mail and wrong password (AC-01.2).
    if account is None or not verify_password(password, account.password_hash):
        raise AuthenticationError("AUTH-LOGIN", "Invalid e-mail or password.")
    member_id = account.member.id if account.member else None
    return create_access_token(user_id=account.id, role=account.role.value, member_id=member_id,
                               secret=settings.jwt_secret, minutes=settings.token_minutes)
