# Analysis and Design Models — Library Management System

**Author:** Ravan Guliyev · **Group:** M636i · **Version:** 1.1 (after CR-01)

All diagrams are written as text in [Mermaid](https://mermaid.js.org) (sources: `docs/diagrams/*.mmd`)
and exported to PNG in the same folder. Identifiers (UC-, FR-, BR-) refer to `01-requirements.md`.

---

## 1. Use case diagram

![Use case diagram](diagrams/01-use-cases.png)

The diagram shows the system boundary, the four actors and the 13 use cases; a Member is a Visitor
with an account and therefore inherits UC-02. It supports the decision to give **Members** self-service
(renew, reserve, view account) while all desk operations stay with the **Librarian**, and to
model hold expiry as a separate, scheduled use case (UC-10). *(Mermaid has no native use-case
notation; use cases are drawn as rounded nodes, «include» as dashed arrows.)*

| Use case | Actors | Requirements |
| --- | --- | --- |
| UC-01 Log in | Member, Librarian | FR-01, FR-02 |
| UC-02 Search catalogue | Visitor (and everybody) | FR-05 |
| UC-03 Manage catalogue | Librarian | FR-03, FR-04, FR-06 |
| UC-04 Manage members | Librarian | FR-08, FR-09 |
| UC-05 Check out copy | Librarian | FR-11 (BR-01 to BR-04) |
| UC-06 Return copy | Librarian | FR-12, FR-15 (BR-07) |
| UC-07 Renew loan | Member, Librarian | FR-13 (BR-05) |
| UC-08 Reserve title | Member, Librarian | FR-14 (BR-06) |
| UC-09 Cancel reservation | Member, Librarian | FR-17 |
| UC-10 Expire holds | Scheduler | FR-16 (BR-08) |
| UC-11 Record fine payment | Librarian | FR-18 |
| UC-12 View my account | Member, Librarian | FR-19 |
| UC-13 View overdue loans | Librarian | FR-20 |

### 1.1 Use case descriptions

**UC-05 Check out copy**

| Field | Description |
| --- | --- |
| Primary actor | Librarian |
| Preconditions | The librarian is logged in. The member and the copy exist in the system. |
| Main flow | 1. The member hands the book and gives their member number. 2. The librarian enters the member id and the copy barcode. 3. The system checks that the member may borrow: not suspended, membership valid, no overdue loan, unpaid fines below 5.00 AZN (BR-03), fewer active loans than the category limit (BR-01). 4. The system checks that the copy is `Available` (BR-04). 5. The system creates a loan with due date = today + loan period of the member's category (BR-02) and sets the copy to `OnLoan`. 6. The system shows the loan with its due date. |
| Alternative flows | **3a.** A BR-03 or BR-01 condition fails: the system rejects the check-out and shows the rule and the reason; no data changes. **4a.** The copy is `OnHold` for this member: the system accepts it and marks the reservation `Fulfilled` (continue at 5). **4b.** The copy is `OnLoan`, `Lost`, `Withdrawn` or on hold for someone else: rejected with BR-04. **5a.** Another librarian lent the same copy a moment earlier: the save fails, the system answers "copy changed, try again" (NFR-04). **2a.** Unknown member or barcode: "not found". |
| Postconditions | Success: one new active loan, the copy is `OnLoan`, check-out time and librarian are recorded (NFR-08). Failure: nothing changed. |

**UC-06 Return copy**

| Field | Description |
| --- | --- |
| Primary actor | Librarian |
| Preconditions | The librarian is logged in. The copy exists. |
| Main flow | 1. The librarian scans the barcode of the returned copy. 2. The system finds the open loan of the copy. 3. The system closes the loan with today's date and calculates the fine: 0.20 AZN per day after the due date, at most 10.00 AZN (BR-07). 4. No member is waiting for the title: the copy becomes `Available`. 5. The system shows the fine and the new copy status. |
| Alternative flows | **2a.** The copy has no open loan: rejected (`LOAN-NONE`), nothing changes. **4a.** Members are waiting for the title: the copy becomes `OnHold`, the oldest waiting reservation becomes `ReadyForPickup` with an expiry of today + 3 days (FR-15, BR-08); the system shows for whom the copy is held. |
| Postconditions | The loan is closed with its fine; the copy is `Available` or `OnHold`; the member's unpaid balance includes the new fine. |

**UC-07 Renew loan**

| Field | Description |
| --- | --- |
| Primary actor | Member (or Librarian on the member's behalf) |
| Preconditions | The actor is logged in; the loan exists and is active. |
| Main flow | 1. The member selects one of their active loans and asks to renew it. 2. The system checks the loan belongs to the member. 3. The system checks BR-05: fewer than 2 renewals, not overdue, nobody has reserved the title. 4. The due date moves by one loan period from the current due date; the renewal count increases. 5. The system shows the new due date. |
| Alternative flows | **2a.** The loan belongs to another member: rejected (403). **3a.** Any BR-05 condition fails: rejected with the reason; the due date is unchanged. |
| Postconditions | Success: new due date and renewal count saved. Failure: nothing changed. |

**UC-08 Reserve title**

| Field | Description |
| --- | --- |
| Primary actor | Member (or Librarian on the member's behalf) |
| Preconditions | The actor is logged in; the title exists. |
| Main flow | 1. The member searches the catalogue (UC-02) and sees no available copy. 2. The member reserves the title. 3. The system checks BR-06: no copy is `Available`, the member does not borrow the title, has no active reservation for it and has fewer than 3 active reservations. 4. The system adds a `Waiting` reservation at the end of the title's queue. 5. The system shows the position in the queue. |
| Alternative flows | **3a.** A copy is available: rejected — the member should borrow it. **3b.** Another BR-06 condition fails: rejected with the reason. **2a.** A librarian reserves for a member: the librarian must give the member id. |
| Postconditions | A new `Waiting` reservation exists; when a copy is returned or added, it is held for the first member in the queue (UC-06, UC-03). |

## 2. Domain model

![Domain model](diagrams/02-domain-model.png)

The conceptual class diagram shows the business concepts and their multiplicities without
implementation details. The key decision it documents is the split between **Title** (the work, which
is searched and reserved) and **Copy** (the physical item, which is lent): reservations point to a title,
loans to a copy, so a member gets *any* copy of the book they want (assumption A-04).

## 3. State machine — Copy

![Copy state machine](diagrams/03-copy-state-machine.png)

`Copy` is the most important entity: its status decides whether lending, holding and reserving are
possible. Every transition corresponds to a requirement, and the same transition table is in the code
(`ALLOWED_COPY_TRANSITIONS` in `src/lms/models.py`), so the tests can check the model and the code
against each other (TC-U35 to TC-U45).

| Transition | Trigger | Requirement |
| --- | --- | --- |
| Available → OnLoan | check out | FR-11 |
| Available → OnHold | new copy while members wait | FR-04, FR-15 |
| Available → Lost / Withdrawn | librarian marks it | FR-06 |
| OnLoan → Available | return, queue empty | FR-12 |
| OnLoan → OnHold | return, queue not empty | FR-15 |
| OnLoan → Lost | librarian marks it | FR-06 |
| OnHold → OnLoan | holder collects | FR-11, BR-04 |
| OnHold → OnHold | hold expired or cancelled, next member waiting | FR-16, FR-17 |
| OnHold → Available | hold expired or cancelled, queue empty | FR-16, FR-17 |

`Lost` and `Withdrawn` are final states (assumption A-07). The transition *Available → OnHold* was
missing in the first version of the model; it was found during review and is logged as **DEF-01** in the
test report.

## 4. Entity-relationship diagrams

### 4.1 Conceptual ERD

![Conceptual ERD](diagrams/04-erd-conceptual.png)

The conceptual ERD shows entities and relationships only. Every entity corresponds to a concept of the
domain model; `TITLE_AUTHOR` exists only to resolve the many-to-many relation between titles and authors.

### 4.2 Logical ERD (3NF)

![Logical ERD](diagrams/05-erd-logical.png)

The logical ERD shows tables, keys and attributes as implemented (SQLAlchemy creates exactly these
tables). It supports two integrity decisions: a **partial unique index** on `loans(copy_id) WHERE
returned_on IS NULL` (at most one open loan per copy) and a `version` column on `copies` for
optimistic locking (NFR-04).

**Normalization.**

- **1NF:** all attributes are atomic. Authors are not stored as a comma-separated list in `titles`;
  they are in `authors` with the junction table `title_authors`.
- **2NF:** every table has a single-column surrogate key, except `title_authors`, whose only attributes
  are its two key columns, so no partial dependency is possible.
- **3NF:** no non-key attribute depends on another non-key attribute. The loan limit and loan period
  depend on the category, not on the member, so they are in `member_categories` (introduced by CR-01).
  The unpaid fine balance is **not stored**: it is derived as `SUM(loans.fine_cents) −
  SUM(fine_payments.amount_cents)`, so it can never disagree with the underlying records.

**Justified denormalization / redundancy.**

| Column | Why it is kept |
| --- | --- |
| `loans.fine_cents` | Strictly derivable from `due_date` and `returned_on`, but stored because the fine rule (BR-07) may change; a closed loan must keep the fine valid on the day of return. |
| `copies.status` | Partly derivable from open loans and reservations, but stored because it is read in every check-out and search, and because `Lost`/`Withdrawn` cannot be derived. The state machine keeps it consistent. |
| `reservations.hold_expires_on` | Derivable from the hold date + 3 days, stored so the daily expiry query is a simple indexed comparison and survives a change of BR-08. |
| `loans.checked_out_on` and `checked_out_at` | The date is the business date for due dates; the timestamp is the audit trail (NFR-08). |

## 5. Design class diagram

![Design class diagram](diagrams/06-design-classes.png)

The diagram shows the implementation classes of the circulation part with attributes, key methods,
visibility (`+` public, `-` private, underlined = static) and associations. Design patterns are marked
as stereotypes:

| Pattern | Where | Why |
| --- | --- | --- |
| **Domain Model** (rich entities) | `Member`, `Copy`, `Loan`, `Reservation` | Rules that need only one object's data live in that object and are unit-tested without a database. |
| **Service Layer / Facade** | `CirculationService` | One entry point per use case; it loads data, calls entity methods and owns the transaction. |
| **State** (as a transition table) | `Copy.transition_to` | All allowed status changes are in one table that matches the state machine diagram. |
| **Strategy as data** | `MemberCategory` | Lending policy per category is a row, not an `if` in the code (CR-01). |
| **Dependency Injection** | `deps.py` (`Depends`) | Routers receive session, clock and current user; tests replace the clock. |
| **Optimistic Locking** | `Copy.version` | Concurrent check-outs of one copy: exactly one wins (NFR-04). |

## 6. Sequence diagrams

Every use case appears in at least one sequence diagram:

| Diagram | Use cases | Error / alternative paths shown |
| --- | --- | --- |
| SD-1 Log in and search | UC-01, UC-02 | wrong password |
| SD-2 Check out | UC-05 | BR-03/BR-01, BR-04, concurrent change (409) |
| SD-3 Return | UC-06 | no open loan; queue empty vs not empty |
| SD-4 Renew | UC-07 | not found, other member's loan, BR-05 |
| SD-5 Reservations and holds | UC-08, UC-09, UC-10 | BR-06; held copy passed on |
| SD-6 Catalogue and members | UC-03, UC-04 | invalid ISBN, duplicates |
| SD-7 Account, fines, overdue | UC-11, UC-12, UC-13 | other member's data, overpayment |

**SD-1** — FR-01 gives the same answer for an unknown e-mail and a wrong password, so attackers cannot
find out which e-mails exist.

![SD-1](diagrams/08-seq-login-search.png)

**SD-2** — the check-out is the key scenario. Member rules are checked before copy rules, and the
database rejects a concurrent second check-out (alternative path with 409).

![SD-2](diagrams/09-seq-checkout.png)

**SD-3** — returning a copy always includes the fine calculation and passing the copy to the
reservation queue (the two «include» use cases).

![SD-3](diagrams/10-seq-return.png)

**SD-4** — authorization (own loan) is checked before the business rule BR-05.

![SD-4](diagrams/11-seq-renew.png)

**SD-5** — the three reservation use cases share `_pass_copy_to_next_reservation`, so there is only one
place that decides what happens to a freed copy.

![SD-5](diagrams/12-seq-reservations.png)

**SD-6** — input format errors (400) and duplicates (409) are separated from business-rule errors (422).

![SD-6](diagrams/13-seq-catalogue-members.png)

**SD-7** — the fine balance is computed from loans and payments at request time (no stored balance).

![SD-7](diagrams/14-seq-fines-views.png)

## 7. Architecture overview

![Architecture](diagrams/07-architecture.png)

The system is a **layered** REST API. Dependencies point downwards only: API → services → domain;
infrastructure (database session, password hashing, tokens, clock) is used by the upper layers and
created in one place (`main.create_app`, the composition root).

### 7.1 Design decisions and alternatives

| Decision | Alternatives considered | Why this choice |
| --- | --- | --- |
| **Layered monolith, 3 layers in one package** | (a) Clean Architecture with separate projects/packages and repository interfaces; (b) a single "fat" API module | (a) adds interfaces and mapping code that a 10-table system does not need; (b) mixes HTTP and rules and makes unit tests hard. Three layers keep rules testable with little code. |
| **ORM entities carry behaviour** | Separate pure domain classes + persistence models | Avoids mapping between two parallel class sets; the trade-off is that entities depend on SQLAlchemy, accepted for this size. |
| **REST API without UI** | Server-rendered web UI | The project brief does not require a UI; Swagger UI gives a usable interface for free. |
| **SQLite** | SQL Server / PostgreSQL | No server to install (NFR-07); all access is through SQLAlchemy, so the database can be replaced. Limitation: one writer at a time — acceptable for one library desk. |
| **Optimistic locking + partial unique index** | Pessimistic `SELECT ... FOR UPDATE` | SQLite has no row locks; conflicts are rare, so failing fast with 409 is simpler. The unique index is a second safety net in the database itself. |
| **Money as integer qəpik (cents)** | Float or Decimal columns | Floats round (0.1 + 0.2 ≠ 0.3); SQLite has no exact decimal type. Integers are exact. |
| **Hold expiry as an explicit operation (UC-10)** | Background thread inside the API | Keeps the API stateless and testable; in production it is called once a day by a scheduler (cron). |
| **Schema created with `create_all`** | Migration tool (Alembic) | Faster for the first release; documented as a limitation in the reflection, since CR-01 showed that schema changes then require recreating the database. |

## 8. Consistency checks

| Rule from the assignment | How it is satisfied |
| --- | --- |
| Every use case appears in a sequence diagram | Table in Section 6 (UC-01 to UC-13 all covered). |
| Every ERD entity corresponds to a domain concept | USER_ACCOUNT, MEMBER, MEMBER_CATEGORY, TITLE, AUTHOR, COPY, LOAN, RESERVATION, FINE_PAYMENT = the 9 domain classes; TITLE_AUTHOR is the junction of Title–Author. |
| Every state transition corresponds to a requirement | Table in Section 3. |
| Code matches the design | Class and method names in the design class diagram are the names in `src/lms`; the transition table is tested against the diagram (TC-U35). Deviations are listed in the reflection. |
