# Traceability Matrix — Library Management System

**Author:** Ravan Guliyev · **Group:** M636i · **Version:** 1.1

Each requirement is linked to its use case, design elements, code and tests. Diagram abbreviations:
UCD = use case diagram, SM = copy state machine, ERD = logical ERD, DCD = design class diagram,
SD-n = sequence diagram n (see `02-analysis-and-design.md`). Code paths are relative to `src/lms/`.

## 1. Functional requirements

| Req. | Priority | Use case | Design (diagram → class) | Code module | Test cases | Traced? |
| --- | --- | --- | --- | --- | --- | --- |
| FR-01 | M | UC-01 | SD-1 → `UserAccount`, `security` | `services/auth.py`, `security.py`, `api/routes.py:login` | TC-I01, TC-I02, TC-U75 | ✔ |
| FR-02 | M | all | SD-4, SD-7 → `Actor` | `services/actor.py`, `api/deps.py` | TC-N02, TC-I03, TC-I04, TC-N03, TC-I33, TC-I37 | ✔ |
| FR-03 | M | UC-03 | SD-6, ERD → `Title`, `Author`, `rules.validate_isbn` | `services/catalog.py:add_title`, `rules.py` | TC-U10–U20, TC-I08, TC-I06 | ✔ |
| FR-04 | M | UC-03 | SD-6, SM → `Copy` | `services/catalog.py:add_copy` | TC-I09, TC-I34, TC-U36 | ✔ |
| FR-05 | M | UC-02 | SD-1 → `catalog.search_titles` | `services/catalog.py:search_titles` | TC-I10, TC-I11, TC-N01 | ✔ |
| FR-06 | S | UC-03 | SM → `Copy.transition_to` | `services/catalog.py:mark_copy` | TC-I12, TC-U37, U38, U41 | ✔ |
| FR-07 | C | — | — | not implemented | **— (no test)** | ✘ Could |
| FR-08 | M | UC-04 | SD-6, ERD → `Member`, `MemberCategory` | `services/members.py:register_member` | TC-I13, TC-I14 | ✔ |
| FR-09 | S | UC-04 | SD-6 → `Member.suspend/reactivate` | `services/members.py:set_suspended` | TC-I15, TC-U21 | ✔ |
| FR-10 | W | — | — | not implemented | **— (no test)** | ✘ Won't |
| FR-11 | M | UC-05 | SD-2, SM, DCD → `CirculationService.check_out`, `Member.ensure_can_borrow`, `Copy.ensure_can_be_lent_to`, `Loan.open` | `services/circulation.py`, `models.py` | TC-U21–U34, TC-U46–U53, TC-I16–I22, TC-I25 | ✔ |
| FR-12 | M | UC-06 | SD-3, SM → `CirculationService.return_copy`, `Loan.close` | `services/circulation.py`, `models.py`, `rules.py` | TC-U01–U09, TC-U61, TC-I23, TC-I24 | ✔ |
| FR-13 | M | UC-07 | SD-4 → `CirculationService.renew`, `Loan.renew` | `services/circulation.py`, `models.py` | TC-U54–U60, TC-I35–I37 | ✔ |
| FR-14 | M | UC-08 | SD-5 → `CirculationService.reserve`, `rules.ensure_can_reserve` | `services/circulation.py`, `rules.py` | TC-U67–U71, TC-I25–I29 | ✔ |
| FR-15 | M | UC-06 | SD-3, SM → `_pass_copy_to_next_reservation`, `Reservation.mark_ready` | `services/circulation.py`, `models.py` | TC-U40, TC-U62, TC-I25, TC-I34 | ✔ |
| FR-16 | S | UC-10 | SD-5, SM → `CirculationService.expire_holds` | `services/circulation.py` | TC-U63, U64, TC-I30, TC-I31 | ✔ |
| FR-17 | S | UC-09 | SD-5, SM → `cancel_reservation` | `services/circulation.py` | TC-U65, U66, TC-I32, TC-I33 | ✔ |
| FR-18 | S | UC-11 | SD-7 → `record_payment`, `FinePayment.validate_amount` | `services/circulation.py`, `models.py` | TC-U76–U79, TC-I18, TC-I38 | ✔ |
| FR-19 | S | UC-12 | SD-7 → `member_loans`, `member_reservations`, `fine_balance_cents` | `services/circulation.py` | TC-I25, TC-I39, TC-I23 | ✔ |
| FR-20 | S | UC-13 | SD-7 → `overdue_loans` | `services/circulation.py` | TC-I39 | ✔ |
| FR-21 | C | — | — | not implemented | **— (no test)** | ✘ Could |
| FR-22 | C | — | — | not implemented | **— (no test)** | ✘ Could |
| FR-23 | W | — | — | not implemented | **— (no test)** | ✘ Won't |

## 2. Business rules

| Rule | Code | Tests |
| --- | --- | --- |
| BR-01 | `Member.ensure_can_borrow`, `MemberCategory.loan_limit` | TC-U25, U29–U32, TC-I17 |
| BR-02 | `Loan.open`, `MemberCategory.loan_period_days` | TC-U52, U53, TC-I16 |
| BR-03 | `Member.ensure_can_borrow` | TC-U21–U24, U27, U28, U33, U34, TC-I15, I18–I20 |
| BR-04 | `Copy.ensure_can_be_lent_to` | TC-U46–U51, TC-I12, I21, I25, I34 |
| BR-05 | `Loan.renew` | TC-U54–U60, TC-I35, I36 |
| BR-06 | `rules.ensure_can_reserve` | TC-U67–U71, TC-I26–I28 |
| BR-07 | `rules.calculate_fine_cents`, `Loan.close` | TC-U01–U09, U61, TC-I23 |
| BR-08 | `Reservation.mark_ready`, `is_hold_expired`, `expire_holds` | TC-U62–U64, TC-I30, I31 |

## 3. Non-functional requirements

| Req. | Design element | Code | Test / evidence | Traced? |
| --- | --- | --- | --- | --- |
| NFR-01 | Indexed `titles`, counts as sub-queries | `catalog.search_titles` | TC-N01 (10,000 titles, ≈ 10–35 ms) | ✔ |
| NFR-02 | PBKDF2 hashing, JWT | `security.py`, `api/deps.py` | TC-U72–U75, TC-N02 | ✔ |
| NFR-03 | `Actor.ensure_self_or_librarian`, DTOs without hash | `services/actor.py`, `api/schemas.py` | TC-N03, TC-I05 | ✔ |
| NFR-04 | Optimistic lock + partial unique index (ERD) | `models.Copy.version`, `ux_loans_open_copy`, `CirculationService._commit` | TC-N04 | ✔ |
| NFR-05 | Problem Details | `api/problems.py`, `errors.py` | TC-I06, TC-I07, TC-N02 | ✔ |
| NFR-06 | — | — | Coverage report: 96% (test report Part C) | ✔ |
| NFR-07 | Composition root, `create_all` | `__main__.py`, `main.py`, `db.init_db` | Manual check (README, reflection) | ✔ (manual) |
| NFR-08 | Audit columns (ERD) | `Loan.open/close`, `FinePayment` | TC-U61 | ✔ |

## 4. Gaps made visible

**Requirements without a test:** FR-07, FR-21, FR-22 (Could) and FR-10, FR-23 (Won't) — none of them is
implemented in this release, which is consistent with their priority. **Every Must requirement
(FR-01–05, FR-08, FR-11–15, NFR-01–04) is fully traced.** NFR-07 is verified manually, not automatically.

**Tests without a requirement:** `test_dates_are_consistent_with_clock` (checks the test clock itself —
test infrastructure) and `test_invalid_count` (checks that the state-machine test matrix has the
expected size). Both are kept on purpose and marked here so they are not mistaken for requirement tests.
