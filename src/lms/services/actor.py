"""The authenticated user performing an operation, and ownership checks (FR-02)."""

from dataclasses import dataclass

from lms.errors import PermissionDeniedError
from lms.models import UserRole


@dataclass(frozen=True)
class Actor:
    user_id: int
    role: UserRole
    member_id: int | None = None

    @property
    def is_librarian(self) -> bool:
        return self.role == UserRole.LIBRARIAN

    def ensure_librarian(self) -> None:
        if not self.is_librarian:
            raise PermissionDeniedError("AUTH-ROLE", "Only librarians can perform this operation.")

    def ensure_self_or_librarian(self, member_id: int) -> None:
        """A member may only act on their own data; librarians may act on anyone's (NFR-03)."""
        if not self.is_librarian and self.member_id != member_id:
            raise PermissionDeniedError("AUTH-OWNER", "Members can only access their own data.")
