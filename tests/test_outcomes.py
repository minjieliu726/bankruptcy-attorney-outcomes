import pytest

from bkoutcomes.outcomes import CODE_TO_OUTCOME, NOT_DECIDED_HERE, OUTCOMES, classify, is_dismissal


def test_every_post_2006_disposition_code_is_assigned_exactly_once():
    # codebook, DEBTOR1 FINAL DISPOSITION: codes used since 17 October 2006 (code 'O' printed as '0')
    codes = set("ABDEFGHIJKLMNOPRSTUXYZ")
    assert set(CODE_TO_OUTCOME) | set(NOT_DECIDED_HERE) == codes
    assert not set(CODE_TO_OUTCOME) & set(NOT_DECIDED_HERE)


@pytest.mark.parametrize("code, outcome", [
    ("A", "Discharged"), ("B", "Discharged"),
    ("H", "Dismissed: fee or documents"), ("I", "Dismissed: fee or documents"), ("U", "Dismissed: fee or documents"),
    ("T", "Dismissed: plan payments"), ("J", "Dismissed: other or abuse"), ("K", "Dismissed: other or abuse"),
    ("O", "Closed, discharge withheld"), ("S", "Closed, discharge withheld"),
    ("D", "Closed, no discharge (other)"), ("E", "Closed, no discharge (other)"),
])
def test_codes_map_to_their_group(code, outcome):
    assert classify(code) == outcome


@pytest.mark.parametrize("code", sorted(NOT_DECIDED_HERE))
def test_transfers_and_error_closings_are_not_outcomes(code):
    with pytest.raises(KeyError):
        classify(code)


def test_outcome_labels():
    assert set(CODE_TO_OUTCOME.values()) == set(OUTCOMES)
    assert [o for o in OUTCOMES if is_dismissal(o)] == OUTCOMES[1:4]
