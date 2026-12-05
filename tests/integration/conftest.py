"""Integration fixtures: a fresh SQLite file per test, a controllable clock and an HTTP client."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from lms.config import Settings
from lms.main import create_app
from tests.helpers import FixedClock

LIBRARIAN = ("librarian@library.local", "Librarian123!")


class Api:
    """Small wrapper that keeps test code close to the use-case steps."""

    def __init__(self, client: TestClient, clock: FixedClock) -> None:
        self.client = client
        self.clock = clock
        self.lib = self.login(*LIBRARIAN)
        self._seq = 0

    @staticmethod
    def auth(token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    def login(self, email: str, password: str) -> str:
        r = self.client.post("/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        return r.json()["access_token"]

    def _next(self) -> int:
        self._seq += 1
        return self._seq

    def member(self, category: str = "Student", expires: str = "2027-12-31") -> tuple[int, str]:
        n = self._next()
        email = f"member{n}@test.az"
        r = self.client.post("/members", headers=self.auth(self.lib), json={
            "full_name": f"Member {n}", "email": email, "password": "Password1!",
            "category": category, "membership_expires_on": expires})
        assert r.status_code == 201, r.text
        return r.json()["id"], self.login(email, "Password1!")

    def title(self, copies: int = 1, name: str | None = None) -> tuple[int, list[str]]:
        n = self._next()
        isbn = f"978{n:010d}"
        r = self.client.post("/titles", headers=self.auth(self.lib), json={
            "isbn": isbn, "name": name or f"Book {n}", "publication_year": 2020,
            "authors": [f"Author {n}"]})
        assert r.status_code == 201, r.text
        title_id = r.json()["id"]
        barcodes = []
        for c in range(copies):
            barcode = f"BC-{n}-{c}"
            rc = self.client.post(f"/titles/{title_id}/copies", headers=self.auth(self.lib),
                                  json={"barcode": barcode})
            assert rc.status_code == 201, rc.text
            barcodes.append(barcode)
        return title_id, barcodes

    def checkout(self, member_id: int, barcode: str):
        return self.client.post("/loans", headers=self.auth(self.lib),
                                json={"member_id": member_id, "barcode": barcode})

    def give_back(self, barcode: str):
        return self.client.post("/returns", headers=self.auth(self.lib), json={"barcode": barcode})

    def reserve(self, token: str, title_id: int):
        return self.client.post("/reservations", headers=self.auth(token), json={"title_id": title_id})


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(date(2026, 12, 1))


@pytest.fixture
def app(tmp_path, clock):
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'test.db'}")
    application = create_app(settings, clock)
    yield application
    application.state.engine.dispose()


@pytest.fixture
def api(app, clock) -> Api:
    with TestClient(app) as client:
        yield Api(client, clock)
