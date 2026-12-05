# Code Review Checklist — applied to v1.1

**Reviewer:** Ravan Guliyev (self review) · **Scope:** `src/lms`, `tests` at tag `v1.1`

Legend: ✔ passes · ⚠ passes with a note · ✘ problem found (and how it was handled)

## 1. Correctness and requirements

| # | Check | Result | Notes / evidence |
| --- | --- | --- | --- |
| 1 | Every Must requirement is implemented and traced to code | ✔ | Traceability matrix, Section 1 |
| 2 | Business rules are in one place, not duplicated in several layers | ✔ | Rules in `models.py` / `rules.py`; services only gather data |
| 3 | Rule violations return the rule code from the requirements | ✔ | `BusinessRuleError("BR-0x", ...)`; checked by tests |
| 4 | Date arithmetic uses the injected clock, never `date.today()` directly | ✔ | Only `SystemClock` calls `date.today()` |
| 5 | Edge cases at rule boundaries are handled (≥ vs >) | ✔ | BR-03 uses `>=` 5.00, BR-08 uses `today > expires`; BVA tests |
| 6 | State changes of a copy go only through `transition_to` | ✔ | Searched for `.status =`: no assignment outside the entities; services only set the initial status when creating a copy |
| 7 | New data paths respect the reservation queue | ✘→✔ | DEF-01: `add_copy` ignored waiting members; fixed before v1.0 |

## 2. Data and transactions

| # | Check | Result | Notes / evidence |
| --- | --- | --- | --- |
| 8 | One use case = one transaction; no partial writes on error | ✔ | Each service method commits once at the end; errors happen before the commit |
| 9 | Concurrent updates cannot create two open loans for one copy | ✔ | `version` column + partial unique index; TC-N04 |
| 10 | Money is not stored as float | ✔ | Integer qəpik (`fine_cents`, `amount_cents`) |
| 11 | Foreign keys are enforced | ✔ | `PRAGMA foreign_keys=ON` for SQLite (`db.py`) |
| 12 | Derived values are not stored without a reason | ⚠ | Fine balance derived; `fine_cents`, `status`, `hold_expires_on` stored on purpose (design doc 4.2) |

## 3. Security

| # | Check | Result | Notes / evidence |
| --- | --- | --- | --- |
| 13 | Passwords hashed with salt and slow KDF | ✔ | PBKDF2-SHA256, 200,000 iterations, 16-byte salt |
| 14 | Constant-time comparison for secrets | ✔ | `hmac.compare_digest` |
| 15 | Every non-public endpoint requires a token; role and ownership checked | ✔ | `ActorDep`, `LibrarianDep`, `ensure_self_or_librarian`; TC-N02, TC-N03 |
| 16 | Login does not reveal whether an e-mail exists | ✔ | Same message, AC-01.2 |
| 17 | Secrets are not hard-coded for production | ⚠ | Development defaults in `config.py`; README tells to set `LMS_JWT_SECRET` and `LMS_ADMIN_PASSWORD` |
| 18 | Input validated at the boundary | ✘→✔ | DEF-02: validation too strict on login (blocked staff); fixed. Unknown member category returns 400 (TC-I14) |

## 4. Readability and maintainability

| # | Check | Result | Notes / evidence |
| --- | --- | --- | --- |
| 19 | Names match the design class diagram | ✔ | Same class and method names |
| 20 | Functions are short and do one thing | ⚠ | `check_out` is the longest (≈ 30 lines) but reads as the use-case steps |
| 21 | No unused code or imports; lint clean | ✔ | `ruff check` in CI |
| 22 | Comments explain *why*, not *what* | ✔ | e.g. weak identity map, `.local` e-mail, FIFO by id |
| 23 | Configuration via environment variables | ✔ | `config.Settings` |

## 5. Tests

| # | Check | Result | Notes / evidence |
| --- | --- | --- | --- |
| 24 | Tests are derived from requirements with named techniques | ✔ | Test plan A.2; IDs in test names/comments |
| 25 | Every test asserts something meaningful | ✘→✔ | DEF-04: always-true assertion in TC-U72; rewritten |
| 26 | Tests are independent (no shared state, any order) | ✔ | New SQLite file per integration test |
| 27 | Tests that should fail can fail | ✔ | DEF-03: concurrency test fixed so the race really happens |
| 28 | Coverage ≥ 80% | ✔ | 96% |

## 6. Outcome

Three problems were found by this review or by the tests it asked for (items 7, 18, 25) and fixed; the
three ⚠ items are accepted and documented. The code was approved for release v1.1.
