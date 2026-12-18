"""A small deterministic checker for grounding claims in reference text."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


SUPPORTED = "SUPPORTED"
PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
CONTRADICTED = "CONTRADICTED"
NOT_SUPPORTED = "NOT_SUPPORTED"

_NEGATION = {"no", "not", "never", "without", "cannot", "can't", "doesn't", "isn't", "aren't", "won't"}
_WORD_RE = re.compile(r"[a-z]+(?:'[a-z]+)?|\d+(?:\.\d+)?%?")
_NUMBER_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "ten": "10", "thirty": "30", "fifty": "50", "hundred": "100",
}
_GENERIC_WORDS = {
    "a", "an", "the", "is", "are", "be", "to", "of", "for", "and", "or", "on", "in", "it",
    "within", "may", "must", "will", "can", "cannot", "can't", "does", "doesn't", "isn't",
    "employees", "employee", "claim", "claims", "claimed", "per", "day", "up", "at", "by",
    "from", "with", "this", "that", "these", "those", "their", "they", "he", "she", "we",
    "you", "i", "not", "no", "never", "without", "true", "false",
}
_ATTRIBUTE_WORDS = {
    "allow", "approve", "claim", "cover", "cost", "due", "expire", "offer", "pay",
    "process", "provide", "receive", "reimburse", "require", "submit", "take",
}


def _canonical_token(word: str) -> str:
    """Normalize common verb forms so the same action matches across sentences."""
    word = _NUMBER_WORDS.get(word, word)
    if word in {"submitted", "submitting", "submits"}:
        return "submit"
    if word in {"reimbursed", "reimbursing", "reimburses", "reimbursement", "reimbursements"}:
        return "reimburse"
    if word in {"claimed", "claiming", "claims"}:
        return "claim"
    if word in {"received", "receiving", "receives"}:
        return "receive"
    if word in {"paid", "paying", "pays"}:
        return "pay"
    if word in {"required", "requiring", "requires"}:
        return "require"
    if word in {"covered", "covering", "covers"}:
        return "cover"
    if word in {"provided", "providing", "provides"}:
        return "provide"
    if word in {"allowed", "allowing", "allows"}:
        return "allow"
    if word in {"approved", "approving", "approves"}:
        return "approve"
    if word in {"processed", "processing", "processes"}:
        return "process"
    if word in {"offered", "offering", "offers"}:
        return "offer"
    return word


def _sentences(text: str) -> list[str]:
    """Split at sentence punctuation/newlines, preserving each piece verbatim."""
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if part.strip()]


def _tokens(text: str) -> list[str]:
    words = _WORD_RE.findall(text.lower().replace(",", ""))
    normalized = [_canonical_token(word) for word in words]
    # A light plural normalization lets "meal" and "meals" match without
    # pretending to perform full semantic or grammatical analysis.
    return [word[:-1] if len(word) > 4 and word.endswith("s") and not word.endswith("ss") else word for word in normalized]


def _topic_tokens(text: str) -> set[str]:
    return {token for token in _tokens(text) if token not in _GENERIC_WORDS and not re.fullmatch(r"\d+(?:\.\d+)?%?", token)}


def _attribute_tokens(text: str) -> set[str]:
    """Return recognized actions or attributes that numbers/conditions belong to."""
    return set(_tokens(text)) & _ATTRIBUTE_WORDS


def _overlap(claim: str, sentence: str) -> float:
    left, right = _topic_tokens(claim), _topic_tokens(sentence)
    if not left:
        return 0.0
    return len(left & right) / len(left)


def _negated(text: str) -> bool:
    tokens = _tokens(text)
    return any(token in _NEGATION for token in tokens)


def _numbers(text: str) -> set[str]:
    return {token for token in _tokens(text) if re.fullmatch(r"\d+(?:\.\d+)?%?", token)}


def split_claims(answer: str) -> list[str]:
    """Split on sentence boundaries and clear clause joins, keeping source wording.

    Coordinated predicates with a shared subject ("may claim X and must submit Y")
    are split. Ordinary noun phrases such as "tea and coffee" remain together.
    """
    claims: list[str] = []
    for sentence in _sentences(answer):
        # A join is treated as a claim boundary only when a new finite/modal
        # predicate follows it. This intentionally favors keeping claims intact.
        pieces = re.split(r"\s+(?:and|but)\s+(?=(?:[A-Za-z][A-Za-z'-]*\s+)?(?:may|must|will|can|cannot|can't|does|doesn't|is|are|was|were|has|have|had|provides?|requires?|offers?|allows?|covers?|reimburses?|submit|receive|be)\b)", sentence, flags=re.IGNORECASE)
        claims.extend(piece.strip(" ,;") for piece in pieces if piece.strip(" ,;"))
    return claims


def _evaluate_single(claim: str, policy_sentences: list[str]) -> dict[str, Any]:
    # Evidence must match the subject/topic and, when recognized, the action or
    # attribute being asserted. This prevents a receipt deadline from being
    # used to contradict a reimbursement processing time.
    candidates: list[tuple[float, str]] = []
    claim_attributes = _attribute_tokens(claim)
    for evidence in policy_sentences:
        topic_score = _overlap(claim, evidence)
        evidence_attributes = _attribute_tokens(evidence)
        if topic_score >= 0.5 and (not claim_attributes or claim_attributes & evidence_attributes):
            candidates.append((topic_score, evidence))
    ranked = sorted(candidates, reverse=True)
    best_score, best = ranked[0] if ranked else (0.0, "")
    matched = [evidence for score, evidence in ranked if score >= 0.45 and score >= best_score - 0.15]
    claim_numbers = _numbers(claim)
    evidence_numbers = _numbers(best)
    claim_negated, evidence_negated = _negated(claim), _negated(best)

    # Establish topical relevance before considering polarity or numbers.
    # Generic words and numbers cannot make two different policy topics match.
    if best_score < 0.5:
        return {"claim": claim, "verdict": NOT_SUPPORTED, "explanation": "The reference does not provide enough matching information for this claim.", "evidence": []}

    # Strong lexical match plus opposite polarity is an explicit contradiction.
    if (claim_negated != evidence_negated):
        return {"claim": claim, "verdict": CONTRADICTED, "explanation": "The reference states the opposite about whether this is allowed or true.", "evidence": [best]}
    if claim_numbers and evidence_numbers and claim_numbers != evidence_numbers:
        return {"claim": claim, "verdict": CONTRADICTED, "explanation": "The claim gives a different number from the matching reference evidence.", "evidence": [best]}
    if best_score >= 0.65 and (not claim_numbers or claim_numbers == evidence_numbers):
        return {"claim": claim, "verdict": SUPPORTED, "explanation": "The reference directly supports this claim.", "evidence": matched or [best]}
    return {"claim": claim, "verdict": NOT_SUPPORTED, "explanation": "Some wording matches, but the reference does not establish the full claim.", "evidence": matched or [best]}


def check_answer(reference: str, answer: str) -> list[dict[str, Any]]:
    """Check an answer against a plain-text reference and return per-claim results."""
    policy_sentences = _sentences(reference)
    results = [_evaluate_single(claim, policy_sentences) for claim in split_claims(answer)]
    if len(results) > 1 and any(item["verdict"] == SUPPORTED for item in results) and any(
        item["verdict"] in {NOT_SUPPORTED, CONTRADICTED} for item in results
    ):
        # Each item retains its individual outcome; add a combined summary result
        # so the requested partial verdict is explicit for the multi-part answer.
        evidence = [line for item in results for line in item["evidence"]]
        return [{"claim": answer.strip(), "verdict": PARTIALLY_SUPPORTED,
                 "explanation": "Some factual parts are supported, while other parts are missing or contradicted.",
                 "evidence": list(dict.fromkeys(evidence))}, *results]
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Check answer claims against a reference text file.")
    parser.add_argument("reference", type=Path, help="Path to a plain-text reference document")
    parser.add_argument("answer", help="AI-generated answer to check")
    args = parser.parse_args()
    print(json.dumps(check_answer(args.reference.read_text(encoding="utf-8"), args.answer), indent=2))


if __name__ == "__main__":
    main()
