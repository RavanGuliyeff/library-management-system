# Change Request CR-01 — Member categories with different lending rules

**Author:** Ravan Guliyev · **Group:** M636i · **Status:** Implemented in v1.1 (branch `feature/cr-01-member-categories`)

## 1. Request

| Field | Value |
| --- | --- |
| ID | CR-01 |
| Requested by | Library manager (stakeholder role; the request was formulated by the author as the project's change scenario) |
| Date | after release v1.0 |
| Description | "University staff borrow books for teaching and research and need more books for longer. Students should keep the current rules but with a lower limit." |
| Proposed rule | **Student:** max 3 active loans, 14-day loan period. **Staff:** max 6 active loans, 28-day loan period. |
| Reason | Fairness and the real usage pattern; the same idea exists in Koha (rules per patron category, Appendix A of the requirements). |
| Priority | Must (policy decision of the library) |

## 2. Impact analysis

### 2.1 Affected requirements

| Item | Before (v1.0) | After (v1.1) |
| --- | --- | --- |
| BR-01 | Max 5 active loans for every member | Limit depends on category: Student 3, Staff 6 |
| BR-02 | Loan period 14 days for every member | Period depends on category: Student 14, Staff 28 |
| BR-05 | Renewal extends by 14 days | Renewal extends by the member's loan period (follows BR-02) |
| FR-08 | Register member with name, e-mail, expiry | + category (`Student` or `Staff`) — mandatory |
| AC-11.1, AC-11.2 | 5-loan limit, +14 days | Category-specific limits and due dates |
| Stakeholders | — | Library manager now sets policy (Section 3 of the requirements) |

Not affected: catalogue (FR-03–FR-07), fines (BR-07), reservations (BR-06, BR-08), authentication.

### 2.2 Affected design artefacts

| Artefact | Change |
| --- | --- |
| Domain model | New concept `MemberCategory`; association Member → MemberCategory |
| Conceptual ERD | New entity `MEMBER_CATEGORY` |
| Logical ERD | New table `member_categories (id, code, loan_limit, loan_period_days)`; `members.category_id` FK |
| Design class diagram | `MemberCategory` class; `Member.ensure_can_borrow` uses `category.loan_limit`; `Loan.open` uses `category.loan_period_days` |
| Sequence diagram SD-2 | Due date = today + `category.loan_period_days` |
| State machine | No change |
| Use cases | No new use case; UC-04 (register) gets the category field |

### 2.3 Affected code

| File | Change |
| --- | --- |
| `models.py` | New `MemberCategory` entity; `Member.category`; constants `MAX_ACTIVE_LOANS` and `LOAN_PERIOD_DAYS` removed |
| `db.py` | Seed data for the two categories |
| `services/members.py` | `register_member` takes and validates `category_code` |
| `services/circulation.py` | `renew` passes the member's loan period |
| `api/schemas.py`, `api/routes.py` | `category` in `MemberCreate` and `MemberOut` |

### 2.4 Affected tests

| Test | Change |
| --- | --- |
| TC-U25, TC-U29–U32 | Loan limit boundaries per category (were: 4/5 loans) |
| TC-U52, TC-U53 | Due date per category (were: one test for 14 days) |
| TC-I13, TC-I14 | Register with category; unknown category |
| TC-I16, TC-I17 | Check-out due dates and limits for both categories |
| Test helpers | `make_member()` takes a category |

### 2.5 Risk, effort and data migration

| Aspect | Assessment |
| --- | --- |
| Effort | Estimated as small: one new table, two services, API fields, about 10 tests and the documents. |
| Risk | Medium: the loan limit and period are used in check-out and renewal, the most important use cases. Mitigated by BVA tests for both categories before merging. |
| Existing data | Existing members have no category. Decision: all existing members become `Student` (the stricter rule) — the manager can upgrade staff manually. Because the schema is created with `create_all` (no migration tool), the development database is recreated; in production an Alembic migration would add the column with default `Student`. |
| Backward compatibility | API clients must now send `category` when registering a member (breaking change for `POST /members`); version raised to 1.1.0. |

## 3. Decision

Approved. Implemented as **data, not code**: limits are stored in `member_categories`, so a future policy
change ("Staff limit 8") is a data update without a release.

## 4. Implementation record

| Step | Evidence |
| --- | --- |
| Branch | `feature/cr-01-member-categories` created from `main` at tag `v1.0` |
| Commits | impact analysis → requirements update → model, seed, services and API → tests → diagrams and documents |
| Review | Self review with `06-code-review-checklist.md` before merging |
| Merge | Merged into `main` with a merge commit; tagged `v1.1` |
| Updated documents | `01-requirements.md` (BR-01, BR-02, FR-08, change history), `02-analysis-and-design.md` and diagrams 02, 04, 05, 06, 09, this document, traceability matrix, test report |
