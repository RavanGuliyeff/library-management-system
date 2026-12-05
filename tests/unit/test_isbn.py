"""FR-03 / AC-03.3 ISBN format — equivalence partitioning (EP) plus length boundaries."""

import pytest

from lms.errors import InvalidInputError
from lms.rules import validate_isbn


@pytest.mark.parametrize(
    ("tc", "raw", "expected"),
    [
        ("TC-U10", "9780134685991", "9780134685991"),      # EP valid: ISBN-13 digits
        ("TC-U11", "978-0-13-468599-1", "9780134685991"),  # EP valid: hyphenated, normalized
        ("TC-U12", "0306406152", "0306406152"),            # EP valid: ISBN-10 digits
        ("TC-U13", "080442957x", "080442957X"),            # EP valid: ISBN-10 ending with x/X
    ],
)
def test_valid_isbn(tc, raw, expected):
    assert validate_isbn(raw) == expected


@pytest.mark.parametrize(
    ("tc", "raw"),
    [
        ("TC-U14", "030640615"),       # length 9 (boundary below 10)
        ("TC-U15", "03064061521"),     # length 11 (between)
        ("TC-U16", "978013468599"),    # length 12 (boundary below 13)
        ("TC-U17", "97801346859912"),  # length 14 (boundary above 13)
        ("TC-U18", "97801346A5991"),   # EP invalid: letter inside ISBN-13
        ("TC-U19", "X306406152"),      # EP invalid: X not in last position
        ("TC-U20", ""),                # EP invalid: empty
    ],
)
def test_invalid_isbn(tc, raw):
    with pytest.raises(InvalidInputError) as err:
        validate_isbn(raw)
    assert err.value.rule_code == "VAL-ISBN"
