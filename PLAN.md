# Plan: Grounded or not

A small checker. It takes a policy document and an AI answer, and says for each sentence of the answer whether the policy supports it.

- Language: Python 3, standard library only (no installs, no API keys)
- Tests: `unittest` (also runs under `pytest`)
- Time box: about 60 minutes

## Target behaviour

Policy used in the examples:

> Customers can request a full refund within 30 days of purchase. Refunds are sent to the original payment method. Standard shipping takes 5 business days. Sale items cannot be returned.

| Answer sentence | Verdict | Reason shown |
|---|---|---|
| You can get a full refund within 30 days of purchase. | supported | every key word is in the policy line |
| You can get a full refund within 60 days. | unsupported | answer says 60, policy line says 30 |
| You cannot get a full refund within 30 days of purchase. | unsupported | policy line says the opposite |
| Sale items can be returned. | unsupported | policy line says the opposite |
| You can get a full cash refund within 30 days of purchase. | partial | policy never mentions: cash |
| You can get a full refund within 30 days, and we pay return shipping. | partial | policy never mentions: pay, return, shipping |
| Our office is open on weekends. | unsupported | policy says nothing about this |

The second, third and fourth rows are the ones that matter most. Each shares almost every word with the policy and is still wrong, so word overlap alone would pass them.

## Interface

```python
report = check(reference, answer)

report.verdict             # "supported" | "partial" | "unsupported", for the whole answer
report.claims              # one entry per sentence of the answer
report.claims[0].text      # the sentence
report.claims[0].verdict   # "supported" | "partial" | "unsupported"
report.claims[0].evidence  # the policy line it was compared with, or None
report.claims[0].missing   # key words the policy line doesn't have (always filled in)
report.claims[0].reason    # one plain sentence
```

`check` takes two strings and returns a report. It doesn't print, read files or keep state, and the same input always gives the same output. The CLI and the tests both call it and nothing else.

## Rules

A claim is one sentence of the answer. For each claim:

1. **Find the policy line.** Pick the policy sentence that shares the most key words and numbers with the claim. Key words are what is left after lowercasing, dropping filler words ("the", "you", "can") and trimming endings ("refunds" becomes "refund").
2. **Nothing to compare with.** If fewer than two key words are shared, the verdict is unsupported: the policy says nothing about this.
3. **Numbers must match.** If the claim has a number the policy line doesn't have, the verdict is unsupported.
4. **Negation must match.** If one side has "not", "no", "never", "cannot" or "n't" and the other doesn't, the verdict is unsupported.
5. **All key words present.** If every key word of the claim is in the policy line, the verdict is supported.
6. **Some key words missing.** If at least half are present, the verdict is partial and the missing words are listed. Otherwise it is unsupported.

The whole answer is supported if every claim is supported, unsupported if every claim is unsupported, and partial for anything else.

## Decisions

- **Supported means every key word, not most of them.** With five or six key words per sentence, an 80% bar lets one invented word through ("full cash refund"). The strict bar costs some correct paraphrases, which land in partial.
- **When unsure, flag.** A wrong "supported" sends a made-up policy to a customer. A wrong "partial" costs someone a second look. The rules lean toward the second mistake.
- **Numbers and negation are checked before words.** These are the cases where the wording is nearly identical and the meaning is different.
- **One cut-off, not two.** The only tuned number left is "at least half the key words" for partial. The in-between example case does not depend on it (see below).
- **No pluggable matcher.** There is one matching method, so there is no seam for swapping it. If a second one turns up, that is the time to add it.
- **Tests go through `check`.** They assert verdicts, not helper behaviour, so the helpers can be rewritten freely.

## Known failure modes

These go in the README, with one example each.

- **Synonyms and paraphrase.** "Your money goes back to the card you paid with" is true but shares no key words with "Refunds are sent to the original payment method", so it comes out unsupported.
- **Harmless negation.** "Don't worry, you can request a full refund within 30 days of purchase" is flagged as the opposite of the policy because of "don't".
- **Facts stitched from two lines.** "Refunds are sent within 5 business days" borrows the number from the shipping line. It comes out unsupported, but the reason points at the refund line's 30, not at the stitching.
- **Spelled-out numbers.** "Thirty days" is not compared with "30 days".
- **Numbers without units.** "5 days" matches "5 business days", and would also match "5 dollars".
- **One claim per sentence.** A sentence with a true half and an invented half gets one verdict (partial), with the invented words listed. It is not split in two.

## Files

```
grounded/
  checker.py      # check() and its helpers. All the logic lives here.
  __main__.py     # CLI: python -m grounded policy.txt answer.txt
cases/
  policy.txt      # a short made-up support policy
  supported.txt   # every sentence is backed by the policy
  unsupported.txt # a changed number and an invented rule
  partial.txt     # one sentence the policy backs, one it doesn't
tests/
  test_cases.py
README.md         # what it is, how to run it, where it gets things wrong
```

## Build order

1. **Cases (10 min).** Write `policy.txt` and the three answers by hand. The in-between case is two sentences, one supported and one invented, so its overall verdict is partial because of the mix and not because of a cut-off.
2. **Tests (5 min).** One test per case, asserting the overall verdict and each claim's verdict. Two one-line guards: a changed number is unsupported, and a flipped "can" / "cannot" is unsupported.
3. **Checker (25 min).** `checker.py` with plain dataclasses for the report. Missing words are reported as the original words, not the trimmed forms.
4. **CLI (5 min).** Read two files, call `check`, print one line per claim with its verdict and reason. Exit code 1 if any claim is unsupported.
5. **README (10 min).** Run commands, a five-line explanation of the rules, and the failure modes above.

## Stretches

In this order, if there is time:

1. **Contradicted.** A fourth verdict for rules 3 and 4, so "the policy says otherwise" is told apart from "the policy doesn't say".
2. **Off topic.** Its own reason for rule 2, plus a case for it.
3. **Required facts left out.** `check(reference, answer, required=["30 days"])` lists required facts the answer never mentions. It is an optional keyword, so the two-argument call is unchanged.

## How it gets built

The cases are written by hand. Codex builds the checker from this plan, and anything it changes or pushes back on is noted in the README.

## Changes after review

A review of the built checker led to these changes. The rules above are the original plan; the README has the current rules.

- **Greetings are not judged.** A fourth verdict, "no claim", covers sentences made only of greeting words. They are left out of the overall verdict.
- **More negations.** "without", "neither" and the "non-" prefix now count.
- **Word endings.** take/takes/taking and purchase/purchased now trim to the same form.
- **Line breaks.** Every line of the policy is its own policy line, so bulleted policies work.
- **Rule 2.** A claim with a single key word can be supported when the policy has that word.
- **Number formats.** "1,000" equals "1000" and "5 percent" equals "5%".
- **Exit code.** The CLI exits 0 only when the whole answer is supported.
- **Labelled set.** `labelled/` holds 31 hand-labelled sentences and a script that scores the checker against them.
