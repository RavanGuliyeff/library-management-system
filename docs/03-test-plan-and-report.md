# Test Plan and Test Report — Library Management System

**Author:** Ravan Guliyev · **Group:** M636i · **Version:** 1.1 · **Test run:** 163 automated tests, 163 passed

---

## Part A — Test plan

### A.1 Strategy and levels

| Level | What is tested | Tool | Location |
| --- | --- | --- | --- |
| Unit | Pure rules and entity behaviour: fines, ISBN, eligibility, renewal, state machines, hashing, payment amounts | pytest | `tests/unit` (97 tests) |
| Integration / system | Complete use cases through the HTTP API with a real SQLite database: authentication, authorization, catalogue, circulation, reservations, fines, Problem Details format, performance and concurrency | pytest + FastAPI `TestClient` + temporary SQLite file | `tests/integration` (66 tests) |
| Static checks | Style, unused imports, common bugs | ruff | CI |
| Manual exploratory | API through Swagger UI (`/docs`) after start-up | browser | README walkthrough |

Time is controlled with a **`FixedClock`** (dependency injection of `Clock`), so due dates, fines and hold
expiry are tested on exact dates instead of waiting real days. Each integration test gets a new empty
database, so tests are independent and can run in any order.

### A.2 Test design techniques

Test cases are derived from the requirements, not chosen ad hoc. Five techniques are used; the first
three are the main ones.

| Technique | Applied to | Test cases |
| --- | --- | --- |
| **Boundary value analysis (BVA)** | Fine days (0/1, 49/50/51), fine threshold (4.99/5.00), loan limit (limit−1/limit for both categories), membership expiry (today/yesterday), renewal count (1/2), overdue (due date/+1), hold expiry (day 3/day 4), reservation limit (2/3), payment amount (0/1/balance/balance+1), ISBN length (9/10/11/12/13/14) | TC-U01–U09, U14–U17, U27–U34, U54–U58, U63–U64, U70–U71, U76–U79, I18, I23, I30 |
| **Equivalence partitioning (EP)** | ISBN formats (valid ISBN-13, hyphenated, ISBN-10, ISBN-10 with X / letters, misplaced X, empty) | TC-U10–U20 |
| **Decision tables** | BR-03/BR-01 eligibility (6 rules), BR-06 reservation (5 rules) | TC-U21–U26, U67–U71 |
| **State transition testing** | Copy state machine: all 10 valid transitions and all 15 invalid pairs (full 5×5 matrix); reservation life cycle | TC-U35–U45, U62–U66 |
| **Use-case based testing** | Main and alternative flows of UC-01 to UC-13 | TC-I01–I39 |

### A.3 Entry and exit criteria

| | Criteria |
| --- | --- |
| **Entry** | Requirement has an ID and acceptance criteria; code compiles/imports; `ruff check` passes; test database can be created. |
| **Exit** | 100% of Must requirements have at least one passing test (traceability matrix); all tests pass in CI; line coverage of `src/lms` ≥ 80% (NFR-06); no open defect of severity Critical or Major. |

### A.4 Environment

Python 3.12/3.13, FastAPI, SQLAlchemy 2, SQLite; GitHub Actions (`ubuntu-latest`, Python 3.12 and 3.13).
One command runs everything: `python -m pytest --cov` (or `scripts/run_tests.sh` / `scripts/run_tests.ps1`).

---

## Part B — Test cases

Columns: requirement verified, input, expected result, actual result, status. All actual results are from
the CI run of the final version (163 passed). Parameterized tests are listed as one row with their
values.

### B.1 Unit tests

| ID | Requirement | Input | Expected | Actual | Status |
| --- | --- | --- | --- | --- | --- |
| TC-U01–U03 | BR-07 | returned 5 days early / 1 day early / on due date | fine 0.00 | 0.00 | Pass |
| TC-U04 | BR-07 | 1 day late | 0.20 | 0.20 | Pass |
| TC-U05 | BR-07, AC-12.2 | 3 days late | 0.60 | 0.60 | Pass |
| TC-U06–U08 | BR-07 | 49 / 50 / 51 days late | 9.80 / 10.00 / 10.00 | as expected | Pass |
| TC-U09 | BR-07, AC-12.3 | 60 days late | 10.00 (cap) | 10.00 | Pass |
| TC-U10–U13 | FR-03 | `9780134685991`, `978-0-13-468599-1`, `0306406152`, `080442957x` | accepted, normalized | as expected | Pass |
| TC-U14–U20 | AC-03.3 | lengths 9, 11, 12, 14; letter inside; X first; empty | `VAL-ISBN` error | as expected | Pass |
| TC-U21–U24 | BR-03 | decision-table rules R1–R4 (suspended / expired / overdue / fines 9.00) | BR-03 | BR-03 | Pass |
| TC-U25 | BR-01 | Student, 3 active loans, nothing else wrong | BR-01 | BR-01 | Pass |
| TC-U26 | BR-01, BR-03 | all conditions false | allowed | allowed | Pass |
| TC-U27–U28 | BR-03, AC-11.3 | fines 4.99 / 5.00 | allowed / BR-03 | as expected | Pass |
| TC-U29–U32 | BR-01 (CR-01) | Student 2/3 loans, Staff 5/6 loans | allowed / BR-01 | as expected | Pass |
| TC-U33–U34 | BR-03 | membership expires today / yesterday | allowed / BR-03 | as expected | Pass |
| TC-U35 | design | transition table in code vs. state diagram | identical sets | identical | Pass |
| TC-U36–U44 | FR-04/06/11/12/15/16/17 | each valid copy transition | status changes | as expected | Pass |
| TC-U45 (×15) | state machine | each invalid (source, target) pair | `COPY-STATE`, status unchanged | as expected | Pass |
| TC-U46–U51 | BR-04 | Available; OnHold for same / other member; OnLoan; Lost; Withdrawn | allowed, allowed, BR-04 ×4 | as expected | Pass |
| TC-U52–U53 | BR-02 (CR-01) | Student / Staff check-out on 2026-12-01 | due 14 / 28 days later | as expected | Pass |
| TC-U54–U56 | BR-05 | renewal count 0 / 1 / 2 | renewed / renewed / BR-05 | as expected | Pass |
| TC-U57–U58 | BR-05 | renew on due date / 1 day after | allowed / BR-05 | as expected | Pass |
| TC-U59 | BR-05 | title has active reservation | BR-05 | BR-05 | Pass |
| TC-U60 | FR-12, FR-13 | renew or close an already returned loan | error | error | Pass |
| TC-U61 | BR-07, NFR-08 | close 3 days late by user 5 | fine 0.60, return date and user recorded | as expected | Pass |
| TC-U62 | BR-08 | mark reservation ready on 2026-12-01 | ReadyForPickup, expires 2026-12-04 | as expected | Pass |
| TC-U63–U64 | BR-08 | check on day 3 / day 4 | not expired / expired | as expected | Pass |
| TC-U65–U66 | FR-14–17 | invalid and valid reservation transitions | errors / new status | as expected | Pass |
| TC-U67–U71 | BR-06 | decision table (copy available, borrows, already reserved, 3 / 2 active) | BR-06 ×4, allowed | as expected | Pass |
| TC-U72–U74 | NFR-02 | hash `Secret123!`; hash twice; verify right/wrong/corrupt | PBKDF2 ≥ 100,000 iterations, different salts, correct verification | as expected | Pass |
| TC-U75 | FR-01 | token round trip, wrong secret, expired token | claims kept; errors raised | as expected | Pass |
| TC-U76–U79 | FR-18 | payment 0 / 1 / 500 / 501 qəpik, balance 500 | invalid / ok / ok / FINE-01 | as expected | Pass |

### B.2 Integration and system tests (through the API)

| ID | Requirement | Input | Expected | Actual | Status |
| --- | --- | --- | --- | --- | --- |
| TC-I01 | FR-01, AC-01.1 | log in as new member, read own profile | 200 with token | 200 | Pass |
| TC-I02 | AC-01.2 | wrong password; unknown e-mail | 401, same message | as expected | Pass |
| TC-N02 (×18) | AC-02.1, NFR-02 | every protected endpoint without token | 401, Problem Details | 18/18 | Pass |
| TC-I03 | FR-02 | malformed token | 401 `AUTH-TOKEN` | as expected | Pass |
| TC-I04 | AC-02.2 | member token on `POST /titles` | 403 `AUTH-ROLE` | 403 | Pass |
| TC-N03 | AC-02.3, NFR-03 | member A reads B's profile, loans, fines, reservations | 403 ×4; own data 200 | as expected | Pass |
| TC-I05 | NFR-03 | read member profile | no password/hash in body | none | Pass |
| TC-I06 | NFR-05 | invalid ISBN | 400, `application/problem+json`, fields type/title/status/detail/rule | as expected | Pass |
| TC-I07 | NFR-05 | wrong JSON types | 400 `VAL-REQUEST` | as expected | Pass |
| TC-I08 | AC-03.1, AC-03.2 | add title; add same ISBN again | 201 normalized ISBN; 409 `DUP-ISBN` | as expected | Pass |
| TC-I09 | AC-04.1, AC-04.2 | duplicate barcode; unknown title | 409; 404 | as expected | Pass |
| TC-I10 | AC-05.1 | search "HARRY" without token, 1 of 2 copies lent | 1 hit, available 1, total 2 | as expected | Pass |
| TC-I11 | AC-05.2 | search by author "byron" and ISBN with hyphens | found | found | Pass |
| TC-I12 | FR-06 | mark copy Lost, then check out; set status OnLoan manually | 200; 422 BR-04; 400 | as expected | Pass |
| TC-I13 | AC-08.1, AC-08.2 | register Staff member; same e-mail upper-case | 201; 409 `DUP-EMAIL` | as expected | Pass |
| TC-I14 | FR-08 | unknown category "Gold" | 400 `VAL-CATEGORY` | 400 | Pass |
| TC-I15 | FR-09, AC-11.4 | suspend → check out → reactivate → check out | 422 BR-03, then 201 | as expected | Pass |
| TC-N01 | NFR-01 | search among 10,000 titles | ≤ 300 ms | ≈ 10–35 ms | Pass |
| TC-I16 | AC-11.1, BR-02, CR-01 | Student and Staff check out on 2026-12-01 | due 2026-12-15 / 2026-12-29; available 0 | as expected | Pass |
| TC-I17 | AC-11.2, BR-01 | Student 4th loan; Staff 7th loan | 422 BR-01 | as expected | Pass |
| TC-I18 | AC-11.3 | fines exactly 5.00, then pay 0.01 | 422 BR-03; balance 4.99; 201 | as expected | Pass |
| TC-I19–I20 | AC-11.4 | expired membership; member with overdue loan | 422 with reason | as expected | Pass |
| TC-I21 | AC-11.5 | copy already on loan | 422 BR-04 | as expected | Pass |
| TC-I22 | UC-05 alt. 2a | unknown barcode; unknown member | 404 | 404 | Pass |
| TC-I23 | AC-12.1–12.3 | return 0 / 3 / 60 days after due date | fine 0.00 / 0.60 / 10.00, copy Available, balance updated | as expected | Pass |
| TC-I24 | UC-06 alt. 2a | return a copy that is not lent | 422 `LOAN-NONE` | as expected | Pass |
| TC-I25 | AC-14.1, AC-15.1, AC-11.5/11.6 | two reservations; return; other member tries; holder borrows | positions 1, 2; OnHold for first; BR-04 for second; 201 for holder | as expected | Pass |
| TC-I26 | AC-14.2 | reserve while copy available | 422 BR-06 | as expected | Pass |
| TC-I27 | AC-14.3 | reserve own borrowed title; reserve twice | 422 BR-06 | as expected | Pass |
| TC-I28 | AC-14.3 | fourth active reservation | 422 BR-06 | as expected | Pass |
| TC-I29 | FR-14 | librarian reserves without / with member id | 400; 201 | as expected | Pass |
| TC-I30 | FR-16, BR-08 | expire holds on day 3 / day 4 | 0 / 1 expired; next member can borrow | as expected | Pass |
| TC-I31 | FR-16 | hold expires with empty queue | copy Available again | as expected | Pass |
| TC-I32 | FR-17 | holder cancels | copy passed to next member | as expected | Pass |
| TC-I33 | FR-02 | member cancels another's reservation | 403 | 403 | Pass |
| TC-I34 | FR-04, FR-15 (DEF-01) | add a copy while a member waits | copy OnHold for that member | as expected | Pass |
| TC-I35 | AC-13.1, AC-13.2 | renew 3 times | due 12-29, 01-12, then 422 BR-05 | as expected | Pass |
| TC-I36 | AC-13.3 | renew with reservation; renew overdue | 422 BR-05 ×2 | as expected | Pass |
| TC-I37 | FR-02 | renew another member's loan; unknown loan | 403; 404 | as expected | Pass |
| TC-I38 | FR-18 | pay more than owed; exact; member tries to pay | 422 FINE-01; balance 0.00; 403 | as expected | Pass |
| TC-I39 | FR-19, FR-20 | 2 loans, one overdue; history after return | overdue list = 1; history 2 | as expected | Pass |
| TC-N04 | NFR-04 | two sessions read the same Available copy, both check out | first 201, second 409 Conflict; 1 loan in DB | as expected | Pass |

---

## Part C — Coverage report

Command: `python -m pytest --cov --cov-report=html` (HTML report in `docs/coverage-html/`).

| Module | Statements | Missed | Branch cover | Line % |
| --- | --- | --- | --- | --- |
| `lms/models.py` | 196 | 0 | 32/32 | 100% |
| `lms/rules.py` | 38 | 0 | 16/16 | 100% |
| `lms/services/circulation.py` | 157 | 2 | 23/26 | 97% |
| `lms/services/catalog.py` | 71 | 10 | 20/26 | 81% |
| `lms/services/members.py` | 35 | 3 | 9/12 | 87% |
| `lms/api/*` | 241 | 1 | 4/4 | 99% |
| other (`db`, `security`, `clock`, `config`, `main`) | 144 | 4 | — | 97% |
| **Total** | **882** | **20** | **119/134** | **96%** |

**What coverage tells us:** every line of the domain model and the rules, and almost every line of the
services, was executed by at least one test; NFR-06 (≥ 80%) is met. The uncovered lines are mostly
defensive input checks that the API's own validation already blocks (e.g. an empty title name in
`catalog.add_title`) and the real `SystemClock`, which tests replace on purpose.

**What coverage does not tell us:** a line that was *executed* is not necessarily *checked* — a test could
run code without asserting the result. Coverage also says nothing about missing code (a requirement that
was never implemented has no lines to miss), about wrong requirements, or about combinations of
conditions. For that we rely on the traceability matrix (every Must requirement → test) and on the
systematic techniques above (decision tables cover combinations, BVA covers edges). Example: DEF-01 was
not visible in coverage at all — the faulty `add_copy` was 100% covered; it was found by reviewing the
state machine against the scenarios.

---

## Part D — Defect log

| ID | Description | Severity | How it was found | Fix | Regression test |
| --- | --- | --- | --- | --- | --- |
| DEF-01 | A copy added (FR-04) while members were waiting for the title became `Available`. A walk-in member could take it and skip the queue, violating FIFO (FR-15). | Major | Design review: walking the scenario "new copy arrives" through the copy state machine — the state machine had no transition into `OnHold` from a new/available copy. | `add_copy` holds the new copy for the oldest waiting reservation; transition *Available → OnHold* added to the model and the code. | TC-I34, TC-U36 |
| DEF-02 | The seeded librarian account (`librarian@library.local`) could not log in: the login schema used `EmailStr`, which rejects the reserved domain `.local` with 400. All librarian functions were blocked. | Critical | First run of the integration tests (fixture login of TC-I01 failed). | Login accepts any non-empty string as e-mail (it only has to match a stored account); format validation stays on registration. | TC-I01 and all librarian integration tests |
| DEF-03 | Concurrency test TC-N04 did not create a race: the second session re-read the copy from the database, so the test saw a normal BR-04 rejection instead of a conflict. Test defect (the code was correct). | Minor | TC-N04 failed with `BusinessRuleError` instead of `ConflictError`. | Test keeps references to the loaded copies (SQLAlchemy's identity map is weak), so both sessions really hold the stale `Available` state; the second commit now fails on the version check. | TC-N04 |
| DEF-04 | Assertion in TC-U72 was written as a chained comparison that could never fail (`a >= b == b or ...`). Test defect. | Minor | Self code review with the checklist (item "every test asserts something meaningful"). | Rewritten as `int(iterations) == PBKDF2_ITERATIONS >= 100_000`. | TC-U72 |

Severity scale: **Critical** — core function unusable; **Major** — a requirement is violated in a
realistic case; **Minor** — cosmetic or test-only.
