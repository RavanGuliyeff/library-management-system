"""Catalogue use cases: FR-03 to FR-06."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from lms import rules
from lms.errors import BusinessRuleError, ConflictError, InvalidInputError, NotFoundError
from lms.models import Author, Copy, CopyStatus, Reservation, ReservationStatus, Title


@dataclass(frozen=True)
class TitleSearchResult:
    title: Title
    available_copies: int
    total_copies: int


def add_title(session: Session, *, isbn: str, name: str, publication_year: int,
              authors: list[str]) -> Title:
    normalized = rules.validate_isbn(isbn)
    clean_authors = [a.strip() for a in authors if a and a.strip()]
    if not name or not name.strip():
        raise InvalidInputError("VAL-TITLE", "Title name is required.")
    if not clean_authors:
        raise InvalidInputError("VAL-AUTHOR", "At least one author is required.")
    if session.scalar(select(Title.id).where(Title.isbn == normalized)) is not None:
        raise ConflictError("DUP-ISBN", f"A title with ISBN {normalized} already exists.")

    title = Title(isbn=normalized, name=name.strip(), publication_year=publication_year)
    for author_name in dict.fromkeys(clean_authors):  # keeps order, removes duplicates
        author = session.scalar(select(Author).where(Author.name == author_name))
        title.authors.append(author or Author(name=author_name))
    session.add(title)
    session.commit()
    return title


def add_copy(session: Session, *, title_id: int, barcode: str, today: date) -> Copy:
    """FR-04. If members are waiting for the title, the new copy is held for the first (FR-15)."""
    title = session.get(Title, title_id)
    if title is None:
        raise NotFoundError("NF-TITLE", f"Title {title_id} not found.")
    barcode = (barcode or "").strip()
    if not barcode:
        raise InvalidInputError("VAL-BARCODE", "Barcode is required.")
    if session.scalar(select(Copy.id).where(Copy.barcode == barcode)) is not None:
        raise ConflictError("DUP-BARCODE", f"A copy with barcode {barcode} already exists.")
    copy = Copy(title=title, barcode=barcode, status=CopyStatus.AVAILABLE)
    session.add(copy)
    waiting = session.scalar(
        select(Reservation)
        .where(Reservation.title_id == title_id, Reservation.status == ReservationStatus.WAITING)
        .order_by(Reservation.id).limit(1)
    )
    if waiting is not None:
        copy.transition_to(CopyStatus.ON_HOLD)
        waiting.mark_ready(copy, today)
    session.commit()
    return copy


def search_titles(session: Session, query: str, limit: int = 50) -> list[TitleSearchResult]:
    """FR-05: case-insensitive match on title or author, or exact ISBN."""
    query = (query or "").strip()
    if not query:
        raise InvalidInputError("VAL-QUERY", "Search text is required.")
    pattern = f"%{query.lower()}%"
    isbn = rules.normalize_isbn(query)

    available = (select(func.count(Copy.id))
                 .where(Copy.title_id == Title.id, Copy.status == CopyStatus.AVAILABLE)
                 .correlate(Title).scalar_subquery())
    total = (select(func.count(Copy.id)).where(Copy.title_id == Title.id)
             .correlate(Title).scalar_subquery())
    stmt = (
        select(Title, available, total)
        .where(or_(
            func.lower(Title.name).like(pattern),
            Title.authors.any(func.lower(Author.name).like(pattern)),
            Title.isbn == isbn,
        ))
        .order_by(Title.name)
        .limit(limit)
    )
    return [TitleSearchResult(t, a, n) for t, a, n in session.execute(stmt).all()]


def get_title(session: Session, title_id: int) -> Title:
    title = session.get(Title, title_id)
    if title is None:
        raise NotFoundError("NF-TITLE", f"Title {title_id} not found.")
    return title


def mark_copy(session: Session, *, copy_id: int, status: CopyStatus) -> Copy:
    """FR-06: a librarian marks a copy Lost or Withdrawn."""
    if status not in (CopyStatus.LOST, CopyStatus.WITHDRAWN):
        raise InvalidInputError("VAL-STATUS", "Only Lost or Withdrawn can be set manually.")
    copy = session.get(Copy, copy_id)
    if copy is None:
        raise NotFoundError("NF-COPY", f"Copy {copy_id} not found.")
    if copy.status == CopyStatus.ON_HOLD:
        raise BusinessRuleError("COPY-STATE", "Cancel the hold before marking this copy.")
    copy.transition_to(status)
    session.commit()
    return copy
