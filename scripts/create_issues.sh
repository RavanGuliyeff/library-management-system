#!/usr/bin/env sh
# Creates the task board of docs/05-process.md as GitHub issues (requires the GitHub CLI: gh auth login).
# Done tasks are created and closed, backlog tasks stay open.
set -e
done_issue() { url=$(gh issue create --title "$1" --body "Branch: $2 — see docs/05-process.md" --label "$3"); gh issue close "$url" >/dev/null; echo "closed $url"; }
open_issue() { gh issue create --title "$1" --body "Backlog item — see docs/05-process.md" --label "$2"; }

for label in docs feature test fix ci chore review; do gh label create "$label" --force >/dev/null; done

done_issue "ISS-01 Choose topic, analyse Koha and Libib" "docs/requirements" docs
done_issue "ISS-02 Requirements specification v1.0" "docs/requirements" docs
done_issue "ISS-03 Domain rules: fines, ISBN, eligibility, renewal, reservation" "feature/domain-model" feature
done_issue "ISS-04 Copy state machine in code + state transition tests" "feature/domain-model" feature
done_issue "ISS-05 Unit tests with BVA, EP and decision tables" "feature/domain-model" test
done_issue "ISS-06 Services: catalogue, members, circulation" "feature/services-api" feature
done_issue "ISS-07 REST API, JWT authentication, Problem Details" "feature/services-api" feature
done_issue "ISS-08 Integration tests for all use cases" "feature/services-api" test
done_issue "ISS-09 Fix DEF-02 (librarian cannot log in)" "feature/services-api" fix
done_issue "ISS-10 Fix DEF-03 (concurrency test did not create a race)" "feature/services-api" fix
done_issue "ISS-11 Analysis and design models" "docs/design-models" docs
done_issue "ISS-12 Fix DEF-01 (new copy skips the reservation queue)" "fix/def-01-new-copy-hold" fix
done_issue "ISS-13 CI pipeline and one-command test scripts" "ci/github-actions" ci
done_issue "ISS-14 Release v1.0" "main" chore
done_issue "ISS-15 CR-01 impact analysis" "feature/cr-01-member-categories" docs
done_issue "ISS-16 CR-01 implementation + tests" "feature/cr-01-member-categories" feature
done_issue "ISS-17 Update models and diagrams for CR-01" "feature/cr-01-member-categories" docs
done_issue "ISS-18 Test plan and report, coverage, defect log" "docs/test-report" docs
done_issue "ISS-19 Traceability matrix" "docs/test-report" docs
done_issue "ISS-20 Self code review with checklist; fix DEF-04" "docs/test-report" review
done_issue "ISS-21 Reflection, README, PDF export" "docs/final" docs
open_issue "ISS-22 E-mail notifications (FR-21)" feature
open_issue "ISS-23 Monthly report of most borrowed titles (FR-22)" feature
open_issue "ISS-24 Database migrations with Alembic" chore
