"""Copy state machine — state transition testing.

All 25 (source, target) pairs are tested: the 10 valid transitions must succeed (0-switch coverage of
every transition) and the 15 invalid ones must be rejected with COPY-STATE.
"""

import itertools

import pytest

from lms.errors import BusinessRuleError
from lms.models import ALLOWED_COPY_TRANSITIONS, Copy, CopyStatus

VALID = [
    # (tc, source, target, requirement)
    ("TC-U35", CopyStatus.AVAILABLE, CopyStatus.ON_LOAN, "FR-11 check-out"),
    ("TC-U36", CopyStatus.AVAILABLE, CopyStatus.ON_HOLD, "FR-04/FR-15 new copy for waiting queue"),
    ("TC-U37", CopyStatus.AVAILABLE, CopyStatus.LOST, "FR-06"),
    ("TC-U38", CopyStatus.AVAILABLE, CopyStatus.WITHDRAWN, "FR-06"),
    ("TC-U39", CopyStatus.ON_LOAN, CopyStatus.AVAILABLE, "FR-12 return, no queue"),
    ("TC-U40", CopyStatus.ON_LOAN, CopyStatus.ON_HOLD, "FR-15 return with queue"),
    ("TC-U41", CopyStatus.ON_LOAN, CopyStatus.LOST, "FR-06"),
    ("TC-U42", CopyStatus.ON_HOLD, CopyStatus.ON_LOAN, "FR-11 holder collects"),
    ("TC-U43", CopyStatus.ON_HOLD, CopyStatus.ON_HOLD, "FR-16/17 hold passed to next"),
    ("TC-U44", CopyStatus.ON_HOLD, CopyStatus.AVAILABLE, "FR-16/17 queue empty"),
]


def make_copy(status: CopyStatus) -> Copy:
    return Copy(barcode="B-1", status=status)


def test_transition_table_matches_design():
    """The code's table and the documented valid transitions are the same set."""
    in_code = {(s, t) for s, targets in ALLOWED_COPY_TRANSITIONS.items() for t in targets}
    assert in_code == {(s, t) for _, s, t, _ in VALID}


@pytest.mark.parametrize(("tc", "source", "target", "req"), VALID)
def test_valid_transition(tc, source, target, req):
    copy = make_copy(source)
    copy.transition_to(target)
    assert copy.status == target


INVALID = [(s, t) for s, t in itertools.product(CopyStatus, CopyStatus)
           if t not in ALLOWED_COPY_TRANSITIONS[s]]


@pytest.mark.parametrize(("source", "target"), INVALID, ids=[f"TC-U45-{s}-{t}" for s, t in INVALID])
def test_invalid_transition_rejected(source, target):
    copy = make_copy(source)
    with pytest.raises(BusinessRuleError) as err:
        copy.transition_to(target)
    assert err.value.rule_code == "COPY-STATE"
    assert copy.status == source


def test_invalid_count():
    assert len(INVALID) == 15


@pytest.mark.parametrize(
    ("tc", "status", "hold_member", "allowed"),
    [
        ("TC-U46", CopyStatus.AVAILABLE, None, True),
        ("TC-U47", CopyStatus.ON_HOLD, 7, True),     # held for the same member (AC-11.6)
        ("TC-U48", CopyStatus.ON_HOLD, 8, False),    # held for another member (AC-11.5)
        ("TC-U49", CopyStatus.ON_LOAN, None, False),
        ("TC-U50", CopyStatus.LOST, None, False),
        ("TC-U51", CopyStatus.WITHDRAWN, None, False),
    ],
)
def test_br04_can_be_lent(tc, status, hold_member, allowed):
    copy = make_copy(status)
    if allowed:
        copy.ensure_can_be_lent_to(7, hold_member)
    else:
        with pytest.raises(BusinessRuleError) as err:
            copy.ensure_can_be_lent_to(7, hold_member)
        assert err.value.rule_code == "BR-04"
