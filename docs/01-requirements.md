# Requirements Specification — Library Management System

**Author:** Ravan Guliyev · **Group:** M636i · **Version:** 1.1 (after CR-01) · **Course:** Software Engineering

---

## 1. Introduction

### 1.1 Purpose
This document specifies the requirements of a Library Management System (LMS) for a small community
library. It is the reference for the analysis and design models, the implementation, the test cases and the
traceability matrix. Every requirement has a unique identifier that is used in all other project documents.

### 1.2 Problem statement
The library tracks books, members, loans and reservations on paper and in a spreadsheet. Staff cannot see
quickly whether a copy is available, overdue fines are calculated by hand, and reservation queues are kept
on paper, so members are sometimes skipped. The goal is a system that enforces the lending rules
consistently and gives staff and members an accurate, current view of the collection.

### 1.3 Definitions
| Term | Meaning |
| --- | --- |
| Title | A bibliographic work identified by ISBN (e.g. one novel). |
| Copy | One physical item of a title, identified by a unique barcode. A title can have many copies. |
| Loan | The lending of one copy to one member, from check-out until return. |
| Reservation | A member's request for a title when no copy is available. Reservations form a FIFO queue per title. |
| Hold | A returned copy kept aside for the first member in the reservation queue for a limited time. |
| Fine | Money a member owes for returning a copy after its due date. |
| AZN | Azerbaijani manat, the currency used for fines. |

## 2. Scope

**In scope (core, implemented):** catalogue of titles and copies; member registration and status;
check-out, return and renewal of copies with the lending rules; overdue fine calculation and payment
recording; reservation queue with holds; authentication and role-based authorization; a REST API with
OpenAPI documentation.

**Specified but not implemented (extensions):** e-mail notifications, reports, member self-registration.

**Out of scope:** online payment, barcode/RFID hardware, multiple branches, inter-library loans, a graphical
user interface (the API is used through Swagger UI or any HTTP client).

## 3. Stakeholders

| Stakeholder | Role in the system | Main interest |
| --- | --- | --- |
| Librarian | Primary user (role `Librarian`) | Fast and correct check-out/return, no manual fine calculation, clear overview of overdue loans |
| Library member | User (role `Member`) | See own loans, due dates, fines; renew loans; reserve unavailable titles fairly |
| Library manager | Sets lending policy (not a system user in v1) | Policies applied consistently; loan limits per member category |
| Visitor | Anonymous user | Search the catalogue and see availability |
| IT administrator | Installs and runs the system | Simple deployment (Docker), data security, backups |

## 4. Business rules

The functional requirements refer to these rules. Keeping them separate makes them testable and lets a
policy change touch one place.

| ID | Rule |
| --- | --- |
| BR-01 | The maximum number of active loans depends on the member category: **Student 3, Staff 6** *(changed by CR-01; originally 5 for every member)*. |
| BR-02 | The loan period depends on the member category: **Student 14 days, Staff 28 days** *(changed by CR-01; originally 14 days)*. The due date is check-out date + loan period. |
| BR-03 | A member may not borrow if: the account is suspended, the membership has expired, unpaid fines are **≥ 5.00 AZN**, or the member has at least one overdue loan. |
| BR-04 | A copy can be checked out only if its status is `Available`, or `OnHold` for the same member. |
| BR-05 | A loan can be renewed at most **2 times**. It cannot be renewed if it is overdue or if the title has at least one active reservation. A renewal extends the due date by one loan period, counted from the current due date. |
| BR-06 | A member may reserve a title only if no copy of it is `Available`, the member does not currently borrow that title, does not already have an active reservation for it, and has fewer than **3** active reservations. |
| BR-07 | The fine for a late return is **0.20 AZN per overdue day** (calendar days between due date and return date), with a maximum of **10.00 AZN per loan**. A copy returned on the due date has no fine. |
| BR-08 | A hold lasts **3 days**. If the member does not collect the copy in time, the reservation expires and the copy goes to the next member in the queue, or becomes `Available` if the queue is empty. |

## 5. Functional requirements

Priority uses MoSCoW: **M**ust, **S**hould, **C**ould, **W**on't (this release).

### 5.1 Authentication and access
| ID | Requirement | Priority |
| --- | --- | --- |
| FR-01 | The system shall let a registered user log in with e-mail and password and receive an access token that identifies the user and the role (`Librarian` or `Member`). | M |
| FR-02 | The system shall restrict every operation to the roles allowed for it (Section 5.6); a member shall only access their own loans, reservations and fines. | M |

### 5.2 Catalogue
| ID | Requirement | Priority |
| --- | --- | --- |
| FR-03 | A librarian shall add a title with ISBN, title, author(s) and publication year; the ISBN shall be unique. | M |
| FR-04 | A librarian shall add copies of a title, each with a unique barcode; a new copy is `Available`. | M |
| FR-05 | Any user, including anonymous visitors, shall search titles by part of the title, author or ISBN and see the number of available copies of each result. | M |
| FR-06 | A librarian shall mark a copy as `Lost` or `Withdrawn`; such copies cannot be lent. | S |
| FR-07 | A librarian shall edit the data of a title. | C |

### 5.3 Members
| ID | Requirement | Priority |
| --- | --- | --- |
| FR-08 | A librarian shall register a member with name, unique e-mail, category (`Student` or `Staff`) and membership expiry date. *(category added by CR-01)* | M |
| FR-09 | A librarian shall suspend and reactivate a member. | S |
| FR-10 | Members shall register themselves online. | W |

### 5.4 Circulation
| ID | Requirement | Priority |
| --- | --- | --- |
| FR-11 | A librarian shall check out a copy to a member, applying BR-01 to BR-04; the system records the check-out date and the due date (BR-02). | M |
| FR-12 | A librarian shall return a copy; the system closes the loan, calculates the fine (BR-07) and sets the copy status (`Available`, or `OnHold` if the title has a reservation queue, FR-15). | M |
| FR-13 | A member or librarian shall renew a loan, applying BR-05. | M |
| FR-14 | A member shall reserve a title, applying BR-06; the reservation is added to the end of the title's queue. | M |
| FR-15 | When a copy of a reserved title is returned, the system shall place it on hold for the first member in the queue for the hold period (BR-08). | M |
| FR-16 | The system shall expire holds that are older than the hold period and pass the copy to the next reservation (BR-08). | S |
| FR-17 | A member shall cancel their own active reservation; a held copy is then passed on as in FR-16. | S |
| FR-18 | A librarian shall record a payment against a member's unpaid fines. | S |
| FR-19 | A member shall view their active loans with due dates, their reservations with queue position, and their unpaid fines. | S |
| FR-20 | A librarian shall list all overdue loans with member and number of overdue days. | S |
| FR-21 | The system shall send an e-mail when a held copy is ready for collection and one day before a due date. | C |
| FR-22 | The system shall report the most borrowed titles per month. | C |
| FR-23 | The system shall accept online payment of fines. | W |

### 5.5 Acceptance criteria (all Must requirements)

| Requirement | Acceptance criteria (Given / When / Then) |
| --- | --- |
| FR-01 | **AC-01.1** Given a registered user, when they log in with the correct password, then a token containing their id and role is returned. **AC-01.2** Given a wrong password or unknown e-mail, when they log in, then the response is 401 and does not reveal which part was wrong. |
| FR-02 | **AC-02.1** Given no token, when a protected operation is called, then the response is 401. **AC-02.2** Given a `Member` token, when a librarian-only operation is called, then the response is 403. **AC-02.3** Given member A's token, when A requests member B's loans, then the response is 403. |
| FR-03 | **AC-03.1** Given valid data, when a librarian adds a title, then it is stored and returned with an id. **AC-03.2** Given an ISBN that already exists, when a title is added, then the response is 409 and nothing is stored. **AC-03.3** Given an invalid ISBN (not 10 or 13 digits), then the response is 400. |
| FR-04 | **AC-04.1** Given an existing title, when a librarian adds a copy with a new barcode, then the copy is stored with status `Available`. **AC-04.2** Given a barcode that already exists, then the response is 409. |
| FR-05 | **AC-05.1** Given titles in the catalogue, when anyone searches "harry", then all titles whose title or author contains "harry" (case-insensitive) are returned with their count of `Available` copies. **AC-05.2** Given a search by full ISBN, then exactly that title is returned. |
| FR-08 | **AC-08.1** Given valid data, when a librarian registers a member, then the member is stored as active with the given category. **AC-08.2** Given an e-mail that already exists, then the response is 409. |
| FR-11 | **AC-11.1** Given an active Student member with 2 loans and an `Available` copy, when the librarian checks out the copy, then a loan is created with due date = today + 14 days and the copy becomes `OnLoan`. **AC-11.2** Given a Student with 3 active loans, then check-out is rejected with rule code BR-01. **AC-11.3** Given a member with unpaid fines of 5.00 AZN, then check-out is rejected (BR-03); with 4.99 AZN it is allowed. **AC-11.4** Given a suspended, expired or overdue member, then check-out is rejected (BR-03). **AC-11.5** Given a copy that is `OnLoan`, `Lost` or `Withdrawn`, or `OnHold` for another member, then check-out is rejected (BR-04). **AC-11.6** Given a copy `OnHold` for this member, then check-out succeeds and the reservation becomes `Fulfilled`. |
| FR-12 | **AC-12.1** Given a loan returned on or before its due date, then the loan is closed with fine 0.00 and the copy becomes `Available`. **AC-12.2** Given a loan returned 3 days late, then the fine is 0.60 AZN. **AC-12.3** Given a loan returned 60 days late, then the fine is 10.00 AZN (cap). **AC-12.4** Given a title with a waiting reservation, then the returned copy becomes `OnHold` for the first member in the queue (FR-15). |
| FR-13 | **AC-13.1** Given a loan renewed 0 or 1 times, not overdue and without reservations on the title, when renewed, then the due date moves by one loan period and the renewal count increases. **AC-13.2** Given a loan already renewed 2 times, then renewal is rejected (BR-05). **AC-13.3** Given an overdue loan or a title with an active reservation, then renewal is rejected (BR-05). |
| FR-14 | **AC-14.1** Given a title with no `Available` copy, when a member reserves it, then a reservation is created with queue position = number of waiting reservations + 1. **AC-14.2** Given a title with an `Available` copy, then the reservation is rejected (BR-06). **AC-14.3** Given a member with 3 active reservations, or who already reserved or borrows the title, then the reservation is rejected (BR-06). |
| FR-15 | **AC-15.1** Given reservations R1 (older) and R2 for a title, when a copy is returned, then the copy is `OnHold` for R1's member, R1 becomes `ReadyForPickup` with an expiry 3 days later, and R2 keeps waiting. |

### 5.6 Role permissions
| Operation | Visitor | Member | Librarian |
| --- | --- | --- | --- |
| Search catalogue (FR-05) | ✓ | ✓ | ✓ |
| Manage titles, copies, members (FR-03, 04, 06, 08, 09) | | | ✓ |
| Check out, return (FR-11, 12) | | | ✓ |
| Renew (FR-13) | | own loans | ✓ |
| Reserve, cancel reservation (FR-14, 17) | | own | ✓ |
| View loans, reservations, fines (FR-19) | | own | all |
| Record fine payment, list overdue loans (FR-18, 20) | | | ✓ |

## 6. Non-functional requirements

| ID | Category | Requirement (measurable) | Verification | Priority |
| --- | --- | --- | --- | --- |
| NFR-01 | Performance | A catalogue search over **10,000 titles** returns in **≤ 300 ms** on the reference machine (4-core laptop, SQLite). | Integration test TC-N01 seeds 10,000 titles and measures the request. | M |
| NFR-02 | Security | Passwords are stored only as salted hashes (PBKDF2-HMAC-SHA256, ≥ 100,000 iterations, 16-byte random salt); **100%** of protected endpoints return 401 without a valid token. | Unit test on the stored hash; test TC-N02 calls every protected endpoint without a token. | M |
| NFR-03 | Privacy | A member can read **only** their own personal data, loans and fines; no API response contains a password hash. | Integration tests AC-02.3, TC-N03. | M |
| NFR-04 | Data integrity | When two check-outs of the same copy overlap (both read the copy as `Available`), **exactly one** succeeds and the other gets 409. | Integration test TC-N04 (two concurrent sessions). | M |
| NFR-05 | Usability | Every rule violation returns HTTP 4xx with a Problem Details body (RFC 9457) containing the rule code (e.g. `BR-01`) and a human-readable message; all endpoints are documented in OpenAPI/Swagger. | Tests check the body of every rejected-rule case. | S |
| NFR-06 | Maintainability | Line coverage of the domain and service code is **≥ 80%**. | Coverage report (pytest-cov) in CI. | S |
| NFR-07 | Portability | After installing the dependencies, the system starts with **one command** (`python -m lms`), creates its database automatically and is ready in **≤ 10 seconds**. | Manual check, documented in the README. | S |
| NFR-08 | Auditability | Check-out, return, renewal and payment record the date/time and the acting user. | Unit/integration tests on stored fields. | C |

## 7. Assumptions

| ID | Assumption | Justification |
| --- | --- | --- |
| A-01 | One library branch only. | The topic describes a single community library; multi-branch rules would multiply complexity. |
| A-02 | Fines are counted in **calendar days**, including weekends and holidays. | The library has no opening-hours calendar in scope; Koha offers both options, calendar days are the simpler default. |
| A-03 | Fines are recorded when a copy is returned; an unreturned overdue loan has no fine yet, but it blocks borrowing (BR-03). | Avoids a nightly job; blocking on overdue loans protects the library meanwhile. |
| A-04 | Reservations are made per **title**, not per copy. | Members want "any copy of this book"; this matches the systems analysed in Appendix A. |
| A-05 | Librarians are created by the IT administrator (seed data); there is no UI for staff accounts. | Few staff accounts; keeps the scope small. |
| A-06 | Members do not pay at the desk through the system; the librarian records cash payments (FR-18). | Online payment is out of scope (FR-23). |
| A-07 | Lost copies are handled manually by the librarian (FR-06); no replacement-cost charging. | Rare event; not mentioned as essential. |

## 8. Constraints

| ID | Constraint |
| --- | --- |
| C-01 | Implementation in Python 3.12+ with FastAPI (REST API) and SQLAlchemy 2 (ORM). |
| C-02 | Database: SQLite (single file, no server needed), accessed only through SQLAlchemy so that another database can replace it later. |
| C-03 | Source code in a public Git repository with CI (GitHub Actions). |
| C-04 | One developer, about two weeks of part-time work (course project). |

## 9. Open issues

| ID | Issue | Current decision |
| --- | --- | --- |
| OI-01 | Should a member with an unreturned overdue loan be able to renew *other* loans? | Yes: BR-05 only blocks renewal of the overdue loan itself. To confirm with the library manager. |
| OI-02 | Should fines be paid partially? | Yes, any amount up to the total owed (FR-18). |
| OI-03 | Should holidays stop fines? | Not in v1 (A-02). |

## 10. Change history

| Version | Change |
| --- | --- |
| 1.0 | Initial specification: one loan limit (5) and loan period (14 days) for all members. |
| 1.1 | **CR-01** applied: member categories Student/Staff with different limits and loan periods (BR-01, BR-02, FR-08). See `docs/07-change-request.md`. |

---

## Appendix A — Analysis of existing systems

### A.1 Koha (open-source integrated library system)
Koha is a widely used open-source library system. Its **circulation and fines rules** set the loan period,
maximum number of checkouts and fine rules for combinations of patron category, item type and branch
[1]. At check-out, staff get a warning and the check-out is blocked, for example when the patron owes too
much in fines [2]. Regular and automatic renewals are not allowed when there is a hold on the item [3].
Fines can be calculated when an item is returned or by a nightly job [4].

**What we learned:** (1) lending rules should depend on the member category, which became CR-01;
(2) blocking check-out when fines exceed a threshold is standard practice (BR-03); (3) renewals must be
blocked when other people are waiting (BR-05); (4) calculating fines on return is a valid simple option
(A-03). Koha's rule matrix is very powerful but hard to configure; we keep rules few and fixed.

### A.2 Libib (hosted cataloguing and lending service for small libraries)
Libib Pro offers check-out and check-in, due dates set as a number of days, holds, patron management and
lending history [5]. It can remind patrons of upcoming due dates and notify them when a held item is
available [6].

**What we learned:** (1) small libraries need a simple model: title, copy, patron, loan, hold; (2) a due date
defined as "check-out + N days" is easy to understand (BR-02); (3) notifying members when a hold is ready
is valuable but not essential for the first release (FR-21, Could).

### A.3 Summary
| Feature | Koha | Libib | This system |
| --- | --- | --- | --- |
| Rules per member category | Yes (matrix) | Limited | Yes, two categories (BR-01/02) |
| Fine blocks borrowing | Yes | Not documented | Yes (BR-03) |
| Holds queue | Yes | Yes | Yes, FIFO per title (BR-06/08) |
| Renewal blocked by holds | Yes | Not documented | Yes (BR-05) |
| Notifications | Yes | Yes | Could (FR-21) |

### References
1. Sirohi, S., Gupta, A. *Koha 3 Library Management System*, chapter 6 summary. Packt (via O'Reilly). https://www.oreilly.com/library/view/koha-3-library/9781849510820/ch06s07.html
2. Koha Community, *Koha Manual 22.05 — Circulation*. https://koha-community.org/manual/22.05/en/html/circulation.html
3. Koha Community, *Koha Manual 24.11 — Circulation (source)*. https://koha-community.org/manual/24.11/pt_BR/html/_sources/circulation.rst.txt
4. Koha Community, *Koha Manual 22.05 — Circulation preferences*. https://koha-community.org/manual/22.05/fr/html/circulationpreferences.html
5. Libib Help Center, *Lending*. https://support.libib.com/libib/website/lending.html
6. Libib Help Center, *Getting Libib Pro*. https://support.libib.com/?p=452
