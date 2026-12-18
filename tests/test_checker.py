import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from checker import (  # noqa: E402
    CONTRADICTED,
    NOT_SUPPORTED,
    PARTIALLY_SUPPORTED,
    SUPPORTED,
    check_answer,
    split_claims,
)


def test_direct_match_is_supported_with_evidence():
    result = check_answer("Employees may claim up to $50 per day for meals.", "Employees may claim up to $50 per day for meals.")[0]
    assert result["verdict"] == SUPPORTED
    assert result["evidence"] == ["Employees may claim up to $50 per day for meals."]
    assert {"claim", "verdict", "explanation", "evidence"} <= result.keys()


def test_numerical_mismatch_is_contradicted():
    result = check_answer("Employees may claim up to $50 per day for meals.", "Employees may claim up to $100 per day for meals.")[0]
    assert result["verdict"] == CONTRADICTED
    assert result["evidence"]


def test_unrelated_topic_number_is_not_a_contradiction():
    result = check_answer(
        "Employees may claim up to $50 per day for meals.",
        "Employees can claim $200 per day for entertainment.",
    )[0]
    assert result["verdict"] == NOT_SUPPORTED
    assert result["evidence"] == []


def test_matching_topic_and_amount_is_supported():
    result = check_answer(
        "Employees may claim up to $50 per day for meals.",
        "Employees can claim $50 per day for meals.",
    )[0]
    assert result["verdict"] == SUPPORTED


def test_negation_is_contradicted():
    result = check_answer("Employees may claim meals.", "Employees may not claim meals.")[0]
    assert result["verdict"] == CONTRADICTED


def test_no_relevant_evidence_is_not_supported():
    result = check_answer("Receipts must be submitted within 30 days.", "Employees receive free hotel stays.")[0]
    assert result["verdict"] == NOT_SUPPORTED
    assert result["evidence"] == []


def test_multi_part_answer_gets_partial_summary_and_preserves_wording():
    answer = "Employees may claim up to $50 per day for meals and will be reimbursed within 10 days."
    claims = split_claims(answer)
    assert claims == ["Employees may claim up to $50 per day for meals", "will be reimbursed within 10 days."]
    results = check_answer(
        "Employees may claim up to $50 per day for meals. Receipts must be submitted within 30 days.", answer
    )
    assert results[0]["verdict"] == PARTIALLY_SUPPORTED
    assert results[0]["claim"] == answer
    assert results[1]["verdict"] == SUPPORTED
    assert results[2]["verdict"] == NOT_SUPPORTED


def test_receipt_deadline_does_not_contradict_reimbursement_time():
    result = check_answer(
        "Receipts must be submitted within 30 days.",
        "Employees will be reimbursed within 10 days.",
    )[0]
    assert result["verdict"] == NOT_SUPPORTED
    assert result["evidence"] == []


def test_conflicting_deadlines_for_same_action_are_contradicted():
    result = check_answer(
        "Receipts must be submitted within 30 days.",
        "Receipts must be submitted within 10 days.",
    )[0]
    assert result["verdict"] == CONTRADICTED
    assert result["evidence"] == ["Receipts must be submitted within 30 days."]


def test_and_inside_noun_phrase_does_not_split_claim():
    assert split_claims("The policy covers tea and coffee.") == ["The policy covers tea and coffee."]
