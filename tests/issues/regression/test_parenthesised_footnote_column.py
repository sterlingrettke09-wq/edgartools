"""A footnote reference "(6)" in a cell of its own was read as the amount -6.

Origin: found by checking the facts of Pfizer's earnings 8-K 0000078003-25-000017 (fourth quarter
of 2024) against the release. EX-99 is committed verbatim under tests/fixtures/html_gz/pfe.

The "Non-GAAP Adjusted" rows of Pfizer's four reconciliations print "$ 234" and then "(6)" in the
next cell, both under "Other (income)/deductions". Two figures under one header made
_align_by_position give up, so the row was read left to right: -6 became a value, adjusted net
income of 3,592 landed in the EPS column's place, and every column took the header to its left.
"""
import gzip
from pathlib import Path
from types import SimpleNamespace

import pytest

from edgar.earnings import EarningsRelease

pytestmark = pytest.mark.fast

PFIZER = Path(__file__).parents[2] / "fixtures" / "html_gz" / "pfe" / "8k_2025" / "pfe-12312024xex99.htm.gz"

HEADERS = ["Cost of sales", "Selling, informational and administrative expenses",
           "Other (income)/deductions", "Net income/(loss) attributable", "Earnings/(loss) per common share"]


@pytest.fixture(scope="module")
def reconciliations():
    html = gzip.decompress(PFIZER.read_bytes()).decode("utf-8")
    release = EarningsRelease(SimpleNamespace(content=html, document="release.htm"), "1231")
    return [t.dataframe for t in release.tables if "Non-GAAP Adjusted" in t.dataframe.index]


# In the order of HEADERS, as printed in the release (millions, EPS in dollars)
@pytest.mark.parametrize("position, reported, adjusted", [
    (0, [5_909, 4_274, 2_358, 410, 0.07], [5_742, 4_275, 234, 3_592, 0.63]),              # Q4 2024
    (1, [17_851, 14_730, 4_388, 8_031, 1.41], [16_420, 14_617, 1_031, 17_716, 3.11]),     # FY 2024
    (2, [7_562, 4_575, -159, -3_369, -0.60], [7_265, 4_471, -494, 593, 0.10]),            # Q4 2023
    (3, [24_954, 14_771, 222, 2_119, 0.37], [23_988, 14_446, -1_224, 10_501, 1.84]),      # FY 2023
])
def test_pfizer_reconciliation_values_sit_under_their_headers(reconciliations, position, reported, adjusted):
    assert len(reconciliations) == 4
    table = reconciliations[position]
    assert len(table.columns) == len(HEADERS)
    for column, header in zip(table.columns, HEADERS, strict=True):
        assert header in " ".join(str(column).split())
    assert table.loc["GAAP Reported"].tolist() == reported
    assert table.loc["Non-GAAP Adjusted"].tolist() == adjusted


LEAVES = [(0, 1, 3, "Other"), (0, 3, 5, "Net")]


@pytest.mark.parametrize("rows, notes", [
    # After a figure under the same header, "(6)" is a note
    ([[(1, 2, "234"), (2, 3, "(6)"), (3, 4, "3,592")]], {2}),
    # Under a header of its own it is a negative amount
    ([[(1, 2, "234"), (3, 4, "(6)")]], set()),
    # A column that also holds an amount is not a column of notes
    ([[(1, 2, "234"), (2, 3, "(6)")], [(1, 2, "5"), (2, 3, "(120)")]], set()),
])
def test_only_a_column_of_notes_is_skipped(rows, notes):
    from edgar.earnings import _parenthesised_note_columns

    assert _parenthesised_note_columns(rows, LEAVES) == notes
