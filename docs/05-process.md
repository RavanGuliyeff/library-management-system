# Process Evidence — Library Management System

**Author:** Ravan Guliyev · **Group:** M636i

## 1. Version control workflow

| Practice | How it is applied |
| --- | --- |
| Branching | `main` is always releasable (all tests green). Every piece of work is done on a short-lived branch: `docs/...` for documents, `feature/...` for code, `fix/...` for defects, `ci/...` for tooling. Branches are merged with `--no-ff` so the history shows which commits belonged together. |
| Commits | Small and focused, one logical change each. Message format: `<type>(<scope>): <summary>` with types `feat`, `fix`, `test`, `docs`, `ci`, `refactor`, `chore`. A defect fix names its defect ID (e.g. `fix(api): ... (DEF-02)`). |
| Tags | `v1.0` = first release (single lending rule); `v1.1` = after change request CR-01. |
| CI | GitHub Actions (`.github/workflows/ci.yml`) runs lint + all tests + coverage (fails below 80%) on Python 3.12 and 3.13 for every push and pull request. |
| One command | `scripts/run_tests.sh` (Linux/macOS) or `scripts/run_tests.ps1` (Windows) runs lint, all tests and the coverage report. |

Useful commands to inspect the history:

```bash
git log --oneline --graph --all     # branches and merges
git log --oneline v1.0..v1.1        # everything done for CR-01
git show v1.0:docs/01-requirements.md | grep BR-01   # rule before the change
```

## 2. Task board

The plan and progress are tracked as issues (also created on GitHub Issues, see
`scripts/create_issues.sh`). Final state of the board:

| ID | Task | Type | Branch | Status |
| --- | --- | --- | --- | --- |
| ISS-01 | Choose topic, analyse two existing systems (Koha, Libib) | docs | `docs/requirements` | Done |
| ISS-02 | Requirements specification v1.0 (FR, NFR, BR, MoSCoW, acceptance criteria) | docs | `docs/requirements` | Done |
| ISS-03 | Domain rules: fines, ISBN, eligibility, renewal, reservation | feature | `feature/domain-model` | Done |
| ISS-04 | Copy state machine in code + state transition tests | feature/test | `feature/domain-model` | Done |
| ISS-05 | Unit tests with BVA, EP and decision tables | test | `feature/domain-model` | Done |
| ISS-06 | Services: catalogue, members, circulation | feature | `feature/services-api` | Done |
| ISS-07 | REST API, JWT authentication, Problem Details | feature | `feature/services-api` | Done |
| ISS-08 | Integration tests for all use cases | test | `feature/services-api` | Done |
| ISS-09 | Fix DEF-02 (librarian cannot log in) | fix | `feature/services-api` | Done |
| ISS-10 | Fix DEF-03 (concurrency test did not create a race) | fix | `feature/services-api` | Done |
| ISS-11 | Analysis and design models (7 diagram types) | docs | `docs/design-models` | Done |
| ISS-12 | Fix DEF-01 (new copy skips the reservation queue) | fix | `fix/def-01-new-copy-hold` | Done |
| ISS-13 | CI pipeline and one-command test scripts | ci | `ci/github-actions` | Done |
| ISS-14 | Release v1.0 | chore | `main` | Done |
| ISS-15 | CR-01 impact analysis | docs | `feature/cr-01-member-categories` | Done |
| ISS-16 | CR-01 implementation + tests + updated models | feature | `feature/cr-01-member-categories` | Done |
| ISS-17 | Update models and diagrams for CR-01 | docs | `feature/cr-01-member-categories` | Done |
| ISS-18 | Test plan and report, coverage, defect log | docs | `docs/test-report` | Done |
| ISS-19 | Traceability matrix | docs | `docs/test-report` | Done |
| ISS-20 | Self code review with checklist; fix DEF-04 | review | `docs/test-report` | Done |
| ISS-21 | Reflection, README, PDF export of documents | docs | `docs/final` | Done |
| ISS-22 | E-mail notifications (FR-21) | feature | — | Backlog (Could) |
| ISS-23 | Monthly report of most borrowed titles (FR-22) | feature | — | Backlog (Could) |
| ISS-24 | Database migrations with Alembic | chore | — | Backlog (from reflection) |

## 3. Code review

Every merge into `main` was preceded by a self review with the checklist in
`06-code-review-checklist.md`. The completed checklist for the final version is in that document.
