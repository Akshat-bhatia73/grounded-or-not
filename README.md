# Grounded or not

A small checker for AI support answers. Give it a policy document and an answer. It tells you, sentence by sentence, whether the policy supports what the answer says.

Python 3.10+, standard library only. No API keys.

## Run it

```sh
python3 -m grounded cases/policy.txt cases/partial.txt
python3 -m unittest -v
```

Example output:

```
[SUPPORTED] Standard shipping takes 5 business days.
    every key word is in the policy line
    policy line: Standard shipping takes 5 business days.
[UNSUPPORTED] Our office is open on weekends.
    policy says nothing about this

overall: partial
```

The CLI exits with code 1 if any sentence is unsupported, so it can gate a pipeline.

## Use it from code

```python
from grounded.checker import check

report = check(policy_text, answer_text)
report.verdict              # "supported" | "partial" | "unsupported"
for claim in report.claims:
    claim.text, claim.verdict, claim.evidence, claim.missing, claim.reason
```

`check` is pure. It doesn't print or read files, and the same input always gives the same output. The CLI and the tests both go through it.

## How it decides

Each sentence of the answer is one claim. Its key words are what remains after lowercasing, dropping filler words and trimming word endings.

1. Find the policy sentence that shares the most key words with the claim.
2. If fewer than two key words are shared, the claim is **unsupported** because the policy says nothing about it.
3. If the claim has a number the policy line doesn't have, it is **unsupported**.
4. If only one side contains "not", "no", "never", "cannot" or "n't", it is **unsupported**.
5. If every key word is in the policy line, it is **supported**.
6. If at least half the key words are there, it is **partial**, and the missing words are listed. Below half, it is **unsupported**.

The whole answer is supported if every claim is supported, unsupported if none is, and partial otherwise.

Numbers and negation are checked before word overlap. "Refund within 60 days" and "Sale items can be returned" share nearly every word with the policy and are still wrong.

## Example cases

All three answers are checked against `cases/policy.txt`.

| File | What it shows | Overall |
|---|---|---|
| `cases/supported.txt` | Two sentences, both stated in the policy | supported |
| `cases/unsupported.txt` | A changed number (60 instead of 30) and a flipped rule (sale items *can* be returned) | unsupported |
| `cases/partial.txt` | One true sentence and one invented one | partial |

The tests also cover all seven rows of the target table in [PLAN.md](PLAN.md).

## Where it gets things wrong

Each example below was run against `cases/policy.txt`.

- **It misses paraphrase.** "Your money goes back to the card you paid with" is true, but it shares no key words with "Refunds are sent to the original payment method". Result: unsupported.
- **It flags harmless negation.** In "Don't worry, you can request a full refund within 30 days of purchase", the "don't" is read as contradicting the policy. Result: unsupported.
- **It passes answers that drop a qualifier.** "Standard shipping takes 5 days" leaves out "business". Only the answer's words are checked, so a looser claim still passes. Result: supported.
- **It gives the wrong reason when facts come from two lines.** "Refunds are sent within 5 business days" takes its number from the shipping line. The verdict is right (unsupported), but the reason given is "policy line says 30", which misses that the answer stitched two lines together.
- **It doesn't read spelled-out numbers.** "Thirty days" is not compared with "30". The sentence lands in partial, with "thirty" listed as missing.
- **It gives one verdict per sentence.** A sentence with a true half and an invented half gets partial, with the invented words listed. It is not split into two claims.
- **The word trimming is crude.** "shipping" and "ship" don't match, and the filler-word list is hand-written.

Fixing paraphrase would take a meaning-aware matcher, such as embeddings or an NLI model. That costs determinism and adds dependencies, which this brief said weren't needed.

## Not built (optional stretches)

- A separate `contradicted` verdict for rules 3 and 4, to tell "the policy says otherwise" apart from "the policy doesn't say".
- Flagging required facts the answer leaves out.
