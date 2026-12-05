# Library Management System

Software Engineering individual project — a REST API for a small community library: catalogue,
members, loans with lending rules, overdue fines and a reservation queue with holds.

| | |
| --- | --- |
| **Student** | Ravan Guliyev |
| **Group** | M636i |
| **Topic** | Project idea #2 — Library Management System |
| **Stack** | Python 3.12+, FastAPI, SQLAlchemy 2, SQLite, pytest |
| **Version** | 1.1.0 (after change request CR-01) |

## Documents

| # | Document | PDF |
| --- | --- | --- |
| A | [Requirements specification](docs/01-requirements.md) | [PDF](docs/pdf/01-requirements.pdf) |
| B | [Analysis and design models](docs/02-analysis-and-design.md) (diagram sources in [`docs/diagrams`](docs/diagrams)) | [PDF](docs/pdf/02-analysis-and-design.pdf) |
| C | [Test plan and test report](docs/03-test-plan-and-report.md) (coverage HTML in `docs/coverage-html`) | [PDF](docs/pdf/03-test-plan-and-report.pdf) |
| D | [Traceability matrix](docs/04-traceability-matrix.md) | [PDF](docs/pdf/04-traceability-matrix.pdf) |
| F | [Process evidence (workflow, task board)](docs/05-process.md) and [code review checklist](docs/06-code-review-checklist.md) | [PDF](docs/pdf/05-process.pdf), [PDF](docs/pdf/06-code-review-checklist.pdf) |
| — | [Change request CR-01 with impact analysis](docs/07-change-request.md) | [PDF](docs/pdf/07-change-request.pdf) |
| G | [Reflection](docs/08-reflection.md) | [PDF](docs/pdf/08-reflection.pdf) |

## Repository structure

```
docs/            requirements, models, test plan/report, traceability, process, CR, reflection (+ PDFs)
docs/diagrams/   Mermaid sources (*.mmd) and exported images (*.png)
src/lms/         application code
  api/           HTTP layer: routes, schemas (DTOs), dependencies, error handling
  services/      use cases: catalog, members, circulation, auth
  models.py      domain entities with behaviour (Member, Copy, Loan, Reservation, ...)
  rules.py       pure business rules (fines, ISBN, reservation rule)
  db.py          engine, session, schema creation and seed data
tests/unit/          97 unit tests
tests/integration/   66 API/system tests
scripts/         one-command test runners
.github/workflows/ci.yml   continuous integration
```

## Install

Requires **Python 3.12 or newer**.

```bash
git clone https://github.com/RavanGuliyeff/library-management-system.git
cd library-management-system
python -m venv .venv
# Windows:  .venv\Scripts\activate        Linux/macOS:  source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Configure (optional)

All settings have development defaults and can be changed with environment variables:

| Variable | Default | Meaning |
| --- | --- | --- |
| `LMS_DATABASE_URL` | `sqlite:///./lms.db` | Database location |
| `LMS_JWT_SECRET` | development value | Secret for signing tokens — **change it outside development** |
| `LMS_TOKEN_MINUTES` | `60` | Token lifetime |
| `LMS_ADMIN_EMAIL` | `librarian@library.local` | First librarian account (created on start-up) |
| `LMS_ADMIN_PASSWORD` | `Librarian123!` | Its password — **change it outside development** |
| `LMS_HOST` / `LMS_PORT` | `127.0.0.1` / `8000` | Server address |

## Run

```bash
cd src
python -m lms
```

The database file and the seed data (member categories, first librarian) are created automatically.
Open **http://127.0.0.1:8000/docs** for the interactive Swagger UI.

### Try it in Swagger UI

1. `POST /auth/login` with `{"email": "librarian@library.local", "password": "Librarian123!"}` and copy
   the `access_token`.
2. Click **Authorize** and paste the token.
3. `POST /titles` → `{"isbn": "978-0-13-468599-1", "name": "Effective Java", "publication_year": 2018, "authors": ["Joshua Bloch"]}`
4. `POST /titles/1/copies` → `{"barcode": "EJ-001"}`
5. `POST /members` → `{"full_name": "Aysel Mammadova", "email": "aysel@example.com", "password": "Password1!", "category": "Student", "membership_expires_on": "2027-06-30"}`
6. `POST /loans` → `{"member_id": 1, "barcode": "EJ-001"}` (due date = today + 14 days)
7. `GET /titles?q=java` (works without a token) shows `available_copies: 0`.
8. `POST /returns` → `{"barcode": "EJ-001"}` shows the fine (0.00 if on time).

Business-rule violations return HTTP 422 with a Problem Details body, e.g.
`{"rule": "BR-01", "detail": "The member has 3 active loans; the limit for Student is 3."}`.

## Test

One command runs lint, all 163 tests and the coverage report (fails below 80%):

```bash
# Linux/macOS
sh scripts/run_tests.sh
# Windows PowerShell
./scripts/run_tests.ps1
# or directly
python -m pytest --cov
```

The HTML coverage report is written to `docs/coverage-html/index.html`. CI runs the same checks on every
push (`.github/workflows/ci.yml`).

## Lending rules (summary)

| Rule | Student | Staff |
| --- | --- | --- |
| Max active loans (BR-01) | 3 | 6 |
| Loan period (BR-02) | 14 days | 28 days |
| Renewals (BR-05) | max 2, not if overdue or reserved | same |
| Borrowing blocked (BR-03) | suspended, expired, overdue loan, or unpaid fines ≥ 5.00 AZN | same |
| Fine (BR-07) | 0.20 AZN per day late, max 10.00 AZN per loan | same |
| Hold for reservation (BR-08) | 3 days | same |
