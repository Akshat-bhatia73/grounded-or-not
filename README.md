# Grounded or not

A small checker for AI support answers. Give it a policy document and an answer. It tells you, sentence by sentence, whether the policy supports what the answer says.

Python 3.10+, standard library only. No API keys.

## Run it

```sh
python3 -m grounded cases/policy.txt cases/partial.txt   # check one answer
python3 -m unittest -v                                   # run the tests
python3 -m labelled.score                                # score it against labelled sentences
```

Example output:

```
[SUPPORTED] You can get a full refund within 30 days of purchase.
    every key word is in the policy line
    policy line: Customers can request a full refund within 30 days of purchase.
[UNSUPPORTED] We also pay for return shipping.
    policy says nothing about this

overall: partial
```

Exit codes: 0 if the whole answer is supported, 1 if it is not, 2 if a file can't be read.

## Use it from code

```python
from grounded import check

report = check(policy_text, answer_text)
report.verdict              # "supported" | "partial" | "unsupported" | "no claim"
for claim in report.claims:
    claim.text, claim.verdict, claim.evidence, claim.missing, claim.reason
```

`check` is pure. It doesn't print or read files, and the same input always gives the same output. The CLI, the tests and the scoring script all go through it.

## How it decides

Each sentence of the answer is one claim. Each sentence or line of the policy is one policy line. A sentence's key words are what remains after lowercasing, dropping filler words and trimming word endings.

1. If the claim is only a greeting or sign-off ("Thanks for reaching out!"), it is **no claim** and is left out of the overall verdict.
2. Find the policy line that shares the most key words with the claim.
3. If they share too little, the claim is **unsupported** because the policy says nothing about it. Too little means no shared key word, or one shared key word when the claim has more.
4. If the claim has a number the policy line doesn't have, it is **unsupported**.
5. If only one side contains a negation ("not", "no", "never", "cannot", "without", "non-", "n't"), it is **unsupported**.
6. If every key word is in the policy line, it is **supported**.
7. If at least half the key words are there, it is **partial**, and the missing words are listed. Below half, it is **unsupported**.

The whole answer is supported if every claim is supported, unsupported if none is, and partial otherwise. An answer with nothing but greetings is "no claim".

Numbers and negation are checked before word overlap. "Refund within 60 days" and "Sale items can be returned" share nearly every word with the policy and are still wrong.

## Example cases

All three answers are checked against `cases/policy.txt`.

| File | What it shows | Overall |
|---|---|---|
| `cases/supported.txt` | Two sentences, both stated in the policy | supported |
| `cases/unsupported.txt` | A changed number (60 instead of 30) and a flipped rule (sale items *can* be returned) | unsupported |
| `cases/partial.txt` | One true sentence, then an invented promise about return shipping | partial |

## How well it does

`labelled/` holds a second, bulleted policy and 31 sentences. Each sentence has the verdict a person would give and the verdict the checker gives. `python3 -m labelled.score` prints every row.

| | Sentences |
|---|---|
| Checker matches the person | 21 of 31 |
| Wrong answers passed as supported | 2 |
| True answers marked partial or unsupported | 5 |
| Wrong answers marked partial where unsupported was right | 3 |

I wrote these sentences to find the checker's weak spots, so 21 of 31 is not an accuracy figure for real answers. The set is there to show which kinds of sentence go wrong. A test pins the checker's verdict on every row, so a change that moves any of them has to be made on purpose.

## Where it gets things wrong

The first two are the serious ones: a wrong answer passes.

- **It ignores word order.** Against "The customer pays the return shipping cost", the answer "We pay the return shipping cost" has every key word and is supported. So is "Express shipping costs $2 and takes 15 business days" against "costs $15 and takes 2 business days". Nothing in this method can catch these.
- **It passes answers that drop a qualifier.** "Standard shipping takes 5 days" leaves out "business". Only the answer's words are checked, so a looser claim still passes.
- **It misses paraphrase.** "Your money goes back to the card you paid with" is true, but it shares no key words with "Refunds are sent to the original payment method". Result: unsupported.
- **It reads any negation as applying to the whole sentence.** "Don't worry, you can request a full refund within 30 days of purchase" is unsupported because of the "don't". The same happens on the policy side: against "Refunds are processed within 5 business days and do not include shipping costs", the true claim "Refunds are processed within 5 business days" is unsupported.
- **It doesn't read spelled-out numbers.** "Thirty days" is not compared with "30". The sentence lands in partial, with "thirty" listed as missing.
- **It gives one verdict per sentence.** A sentence with a true half and an invented half gets partial, with the invented words listed. It is not split into two claims.
- **Every line break ends a policy sentence.** That makes bulleted policies work, but a policy with sentences wrapped across lines is read as fragments, and true claims come out partial or unsupported.
- **Greetings are spotted from a fixed word list.** A sign-off using other words ("Cheers, speak later") is judged as a claim and comes out unsupported. A claim made only of words on the list ("Questions are welcome") is skipped.
- **The word trimming is crude.** "sent" and "send" don't match, and the filler-word list is hand-written.

Fixing word order and paraphrase would take a meaning-aware matcher, such as embeddings or an NLI model. That costs determinism and adds dependencies, which this brief said weren't needed.

## Not built (optional stretches)

- A separate `contradicted` verdict for rules 4 and 5, to tell "the policy says otherwise" apart from "the policy doesn't say".
- Flagging required facts the answer leaves out.
