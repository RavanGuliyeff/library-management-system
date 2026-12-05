# Reflection — Library Management System

**Author:** Ravan Guliyev · **Group:** M636i

## 1. Requirement problems discovered late, and what they cost

**One lending rule for everybody (CR-01).** Version 1.0 used one loan limit (5) and one loan period
(14 days) for every member. Real libraries set rules per patron category (Koha, Appendix A), so I used
this as the project's change request: the library manager asks for different rules for students and
staff. Because the limit and
period were constants in the code, the change touched the model, the database schema, two services, the
API, ten tests and five diagrams. The lesson: a value that a *manager* decides is configuration, not a
constant. After CR-01 the policy is stored as data, so the next change costs almost nothing.

**New copies and the reservation queue (DEF-01).** The requirements said what happens when a copy is
*returned* while members wait, but not when a *new* copy is added. I only noticed the gap when I drew the
state machine and asked "how can a copy enter `OnHold`?". The cost was small because it was found before
the release, but it showed me that a requirement written per use case can miss events that come from
another use case. A state machine is a good tool to find such gaps, because every state must have a way in
and a way out.

**Input validation that was too strict (DEF-02).** I treated "the e-mail must be valid" as obviously
correct and applied it to login too. The seeded staff account used the reserved `.local` domain, so
nobody could log in as librarian. The requirement should have said *where* validation applies: at
registration, not at login. It cost a failed test run and the time to find the cause in the validation library.

**Concurrency was not in the first draft.** The first draft of the NFRs did not say what happens when two
librarians lend the same copy at the same moment. Adding NFR-04 later forced me to add a version column
and a unique index and to write a test that really creates the race (DEF-03 was a test that passed for the
wrong reason).

## 2. Where the implementation deviated from the design, and why

| Planned | Implemented | Reason |
| --- | --- | --- |
| C# / ASP.NET Core with SQL Server (my usual stack) | Python / FastAPI with SQLite | The development environment I used could not download .NET packages, so I could not build or test the C# version. Python packages were available, and testing (25% of the grade) needed running tests. The layered design did not change; only the technology did. All access goes through an ORM, so moving to SQL Server later is a configuration change. |
| Separate projects per layer (Clean Architecture) | One package with three layers | For ten tables the extra interfaces and mappings would cost more than they give (design doc 7.1). |
| Database migrations | `create_all` at start-up | Faster for v1.0; CR-01 showed the cost (the development database had to be recreated). This is now backlog item ISS-24. |
| Hold expiry runs automatically | An endpoint (`POST /holds/expire`) that a scheduler calls daily | Keeps the API stateless and testable with a fixed clock. |
| State pattern with one class per state | One transition table on `Copy` | Five states with no state-specific behaviour; a table is shorter and is tested directly against the diagram. |

## 3. What I would do differently

1. **Model the states before writing use-case details.** The state machine found a requirement gap
   (DEF-01) faster than reading the use cases did.
2. **Ask "who decides this number?" for every constant.** Values owned by a stakeholder belong in data
   from the start (lesson of CR-01).
3. **Use migrations from the first commit**, even in a small project.
4. **Write the concurrency and security NFRs together with the functional requirements**, not after them.
5. **Write the test first for every business rule.** Where I did this (fines, eligibility), the boundaries
   were right the first time; where tests came later, defects appeared.

## 4. Use of AI tools

I used **Claude (Anthropic)** as an assistant during this project:

- to discuss and draft the structure of the requirements, the use-case descriptions and the design
  decisions, and to suggest test design (boundary values, decision tables);
- to generate first versions of code, tests, Mermaid diagrams and documents, which I then reviewed,
  ran, corrected and adapted;
- to explain library behaviour of FastAPI and SQLAlchemy that I knew from ASP.NET Core / EF Core
  (for example, dependency injection with `Depends` and optimistic locking with a version column).

What I did myself: choosing the topic and scope, deciding the business rules and priorities, reviewing
every file against the requirements, running the tests and investigating the failures, and deciding how to
fix the defects. All AI-generated content was checked by running the tests (163 automated tests) and by
the code review checklist. I can explain every part of the code and the documents.
*(Please adapt this section to the AI-use rules of the course.)*
