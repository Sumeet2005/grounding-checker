# Grounded or Not — AI Answer Grounding Checker

A small, deterministic Python tool that checks factual claims in an AI answer against a plain-text reference. It uses text rules only: there is no model, paid API, API key, database, or web service.

## Requirements

- Python 3.10 or newer
- pytest (only needed to run the tests)

Install the test dependency with `python -m pip install -r requirements.txt`.

## Run the checker

Save the policy in a UTF-8 text file, then run this one command from the project folder:

```powershell
python src/checker.py policy.txt 'Employees may claim up to $50 per day for meals.'
```

The output is JSON. Each result contains `claim`, `verdict`, `explanation`, and `evidence`. A multi-part answer with a mixture of supported and unsupported or contradicted claims includes a leading overall `PARTIALLY_SUPPORTED` summary, followed by the individual claim results.

Verdicts:

- `SUPPORTED`: matching reference text directly supports the claim.
- `CONTRADICTED`: matching reference text explicitly conflicts with a recognized number or negation.
- `NOT_SUPPORTED`: there is not enough matching evidence in the reference.
- `PARTIALLY_SUPPORTED`: used for the overall summary of a multi-part answer when some parts are supported and others are not.

You can also use the function from Python:

```python
from src.checker import check_answer

results = check_answer(
    "Employees may claim up to $50 per day for meals.",
    "Employees may claim up to $50 per day for meals.",
)
```

## Examples and tests

Three sample cases are in `examples/test_cases.json`. Run the automated tests from the project folder with:

```powershell
python -m pytest
```

## How it works

The checker splits text at sentence boundaries. It only splits a sentence around “and” or “but” when a recognizable new predicate follows, such as “and must submit.” For each claim, it selects likely evidence sentences by comparing meaningful words, then separately checks for matching numbers and basic negation. It returns the chosen evidence and a short reason. Word overlap helps find evidence; it is not used by itself to declare a claim supported.

## What I Would Improve Next

I would improve deterministic claim splitting to handle more complex compound sentences, especially when several factual statements share the same subject but do not repeat the verb. This would help the checker evaluate each fact separately instead of treating the combined sentence as one claim.

## Limitations

This is a small rule-based checker, not a general language-understanding system. It handles common sentence shapes, simple numbers, and common negation words. It may miss paraphrases, unusual number wording, complex grammar, implicit contradictions, and negation scope. A claim with some relevant shared words but incomplete evidence may be classified differently from a person’s judgment. `NOT_SUPPORTED` means the provided text did not establish the claim; it does not prove the claim is false.
