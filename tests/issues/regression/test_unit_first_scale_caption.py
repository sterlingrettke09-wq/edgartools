"""A scale caption that starts with the unit, "(millions, except per share data)", was not read.

Origin: found by checking the facts of Pfizer's earnings 8-K 0000078003-25-000017 (fourth quarter
of 2024) against the release. EX-99 is committed verbatim under tests/fixtures/html_gz/pfe.

Pfizer prints "(millions, except per share data)" above its statement of operations and its GAAP
to non-GAAP reconciliations. Only "in millions" and "(millions)" were accepted, so five tables came
out in single dollars: total revenues of 17,763 USD for the fourth quarter of 2024.
"""
import gzip
from pathlib import Path
from types import SimpleNamespace

import pytest

from edgar.earnings import EarningsRelease, Scale

pytestmark = pytest.mark.fast

PFIZER = Path(__file__).parents[2] / "fixtures" / "html_gz" / "pfe" / "8k_2025" / "pfe-12312024xex99.htm.gz"


def _release(html):
    return EarningsRelease(SimpleNamespace(content=html, document="release.htm"), "1231")


@pytest.fixture(scope="module")
def pfizer():
    return _release(gzip.decompress(PFIZER.read_bytes()).decode("utf-8"))


def test_pfizer_total_revenues_are_in_millions(pfizer):
    facts = pfizer.to_facts_dataframe()
    # Fourth quarter 2024 and 2023, full year 2024 and 2023
    assert facts[facts.label == "Total revenues"].numeric_value.tolist() == [
        17_763_000_000, 14_570_000_000, 63_627_000_000, 59_553_000_000]


def test_pfizer_reconciliation_amounts_are_in_millions(pfizer):
    facts = pfizer.to_facts_dataframe()
    # Fourth quarter 2024: cost of sales, SI&A, other deductions, net income
    assert facts[facts.label == "GAAP Reported"].numeric_value.tolist()[:4] == [
        5_909_000_000, 4_274_000_000, 2_358_000_000, 410_000_000]


def test_pfizer_diluted_eps_in_the_income_statement_is_not_scaled(pfizer):
    facts = pfizer.to_facts_dataframe()
    eps = facts[(facts.unit == "USD/shares") & (facts.source_statement == "income_statement")]
    assert 0.07 in set(eps.numeric_value)
    assert eps.numeric_value.abs().max() < 100


def _facts(caption):
    return _release(
        f"<html><body><p>{caption}</p><table>"
        "<tr><td></td><td>Three Months Ended December 31, 2024</td>"
        "<td>Three Months Ended December 31, 2023</td></tr>"
        "<tr><td>Total revenues</td><td>100</td><td>90</td></tr>"
        "<tr><td>Operating expenses</td><td>60</td><td>50</td></tr>"
        "<tr><td>Net income</td><td>40</td><td>40</td></tr></table></body></html>").to_facts_dataframe()


@pytest.mark.parametrize("caption, scale", [
    ("(millions, except per share data)", Scale.MILLIONS),
    ("(Thousands, except per share data)", Scale.THOUSANDS),
    ("(billions, except per share data)", Scale.BILLIONS),
    ("(MILLIONS)", Scale.MILLIONS),
    # A bracket that only begins with the word is not a scale
    ("(millions of patients were treated)", Scale.UNITS),
])
def test_a_caption_that_starts_with_the_unit_is_a_scale(caption, scale):
    facts = _facts(caption)
    assert facts[facts.label == "Total revenues"].numeric_value.tolist()[0] == 100 * scale.value
