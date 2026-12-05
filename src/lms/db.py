"""Database engine, session factory and initial data."""

from collections.abc import Iterator

from sqlalchemy import Engine, create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker

from lms.config import Settings
from lms.models import Base, MemberCategory, UserAccount, UserRole
from lms.security import hash_password

# CR-01: lending policy per category (BR-01 loan limit, BR-02 loan period).
DEFAULT_CATEGORIES = [
    {"id": 1, "code": "Student", "loan_limit": 3, "loan_period_days": 14},
    {"id": 2, "code": "Staff", "loan_limit": 6, "loan_period_days": 28},
]


def create_db_engine(database_url: str) -> Engine:
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    engine = create_engine(database_url, connect_args=connect_args)
    if database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(dbapi_connection, _record):  # noqa: ANN001
            # SQLite ignores foreign keys unless this is switched on per connection.
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return engine


def init_db(engine: Engine, settings: Settings) -> None:
    """Creates the schema and the seed data (categories, first librarian) if missing."""
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        for data in DEFAULT_CATEGORIES:
            if session.get(MemberCategory, data["id"]) is None:
                session.add(MemberCategory(**data))
        email = UserAccount.normalize_email(settings.admin_email)
        if session.scalar(select(UserAccount).where(UserAccount.email == email)) is None:
            session.add(UserAccount(email=email, role=UserRole.LIBRARIAN,
                                    password_hash=hash_password(settings.admin_password)))
        session.commit()


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    with factory() as session:
        yield session
