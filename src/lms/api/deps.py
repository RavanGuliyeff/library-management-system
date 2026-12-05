"""Dependencies injected into the routers (similar to constructor injection in ASP.NET Core)."""

from collections.abc import Iterator
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from lms.clock import Clock
from lms.config import Settings
from lms.errors import AuthenticationError
from lms.models import UserRole
from lms.security import decode_access_token
from lms.services.actor import Actor
from lms.services.circulation import CirculationService

_bearer = HTTPBearer(auto_error=False)


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        yield session


def get_clock(request: Request) -> Clock:
    return request.app.state.clock


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


SessionDep = Annotated[Session, Depends(get_session)]
ClockDep = Annotated[Clock, Depends(get_clock)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_actor(
    settings: SettingsDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Actor:
    """FR-02 / NFR-02: every protected endpoint requires a valid bearer token."""
    if credentials is None:
        raise AuthenticationError("AUTH-TOKEN", "A bearer token is required.")
    try:
        claims = decode_access_token(credentials.credentials, settings.jwt_secret)
        return Actor(user_id=int(claims["sub"]), role=UserRole(claims["role"]),
                     member_id=claims.get("member_id"))
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise AuthenticationError("AUTH-TOKEN", "The token is invalid or expired.") from exc


ActorDep = Annotated[Actor, Depends(get_actor)]


def librarian(actor: ActorDep) -> Actor:
    actor.ensure_librarian()
    return actor


LibrarianDep = Annotated[Actor, Depends(librarian)]


def get_circulation(session: SessionDep, clock: ClockDep) -> CirculationService:
    return CirculationService(session, clock)


CirculationDep = Annotated[CirculationService, Depends(get_circulation)]
