# Plan: Grounded or not

A small checker. You give it a policy document and an AI answer. It tells you, sentence by sentence, which parts of the answer the policy backs up and which parts the AI made up.

- Language: Python 3, standard library only (no installs, no API keys)
- Tests: `unittest` (also runs under `pytest`)
- Time box: about 60 minutes for the core

---

## Part 1: Understand it from the ground up

### Step 1. Do it by hand first

Here is one line from a refund policy:

> Customers can request a full refund within 30 days of purchase.

Here are three things an AI assistant might say:

| AI says | Your gut says |
|---|---|
| "You can get a full refund within 30 days of purchase." | Fine. The policy says that. |
| "You can get a full refund within 60 days." | Wrong. The policy says 30. |
| "You can get a full refund within 30 days, and we pay return shipping." | Half right. The 30 days is real. The shipping part is made up. |

You just did the whole job in your head. Slow down and look at what you actually did:

1. **You cut the answer into separate statements.** One sentence, one statement. Each gets its own verdict.
2. **You found the policy line it's talking about.** Out of the whole policy, you went to the refund line, not the shipping line.
3. **You checked the words.** Are the answer's important words ("full", "refund", "30", "days", "purchase") in that policy line?
4. **You checked the numbers extra carefully.** "60" vs "30" is a tiny word difference but a big lie. Numbers have to match exactly.
5. **You gave a label.** Supported, partly supported, or not supported.

That's the whole program. Five steps. Everything below just writes these five steps down as code.

### Step 2. Turn each step into a tiny function

| What you did | Tiny function | What it does |
|---|---|---|
| Cut into statements | `split_claims(text)` | Splits text into sentences |
| Get the important words | `key_words(sentence)` | Lowercases, drops filler words ("the", "can", "you"), trims endings ("refunds" becomes "refund") |
| Find the policy line | `best_match(claim, policy_sentences)` | Picks the policy sentence that shares the most important words with the claim |
| Check the numbers | `numbers(sentence)` | Pulls out "30", "60", "5%" so they can be compared exactly |
| Give a label | `judge(claim, best_line)` | Applies the rules below and returns a verdict plus the reason |

The labelling rules, in order:

1. If the claim has a number that the matched policy line doesn't have, the verdict is **unsupported**. The reason says "answer says 60, policy says 30".
2. Count what share of the claim's important words appear in the matched policy line.
3. At 80% or more, the verdict is **supported**.
4. Between 40% and 80%, the verdict is **partial**. That's the "in between" case. The reason lists the words the policy never mentions (for example "return, shipping, pay").
5. Below 40%, the verdict is **unsupported**.

The 40% and 80% cut-offs are starting guesses. The three example cases will tell us whether they need moving.

### Step 3. Put one front door on all of it

Nobody using the checker should have to know about those five little functions. They should only see this:

```python
report = check(reference, answer)
```

and get back:

```python
report.verdict          # "supported" | "partial" | "unsupported"  (for the whole answer)
report.claims           # one entry per sentence of the answer
report.claims[0].text      # "You can get a full refund within 60 days."
report.claims[0].verdict   # "unsupported"
report.claims[0].evidence  # "Customers can request a full refund within 30 days of purchase."
report.claims[0].reason    # "answer says 60, policy says 30"
```

The whole answer gets one overall verdict. It's **supported** if every claim is supported, **unsupported** if none are, and **partial** for any mix.

It's one call that takes two strings and returns a plain result. It doesn't print anything, read any files, or keep anything between calls.

### Step 4. Now the design words make sense

You've already built the thing in your head. These words just name what you built.

- **Module.** Anything with a front door and stuff behind it. `check` and everything behind it is one module. So is `key_words` on its own. The word works at any size.
- **Interface.** Everything you need to know to use the front door. That's more than the function signature. Here it is "pass two strings, get a report back, it never prints or reads files, the same input always gives the same output, and verdicts are one of three words." If a caller has to know it, it's part of the interface.
- **Implementation.** Everything behind the door: the five tiny functions and the rules.
- **Depth.** How much the module does for you compared with how much you have to learn to use it. You learn one call and get sentence splitting, matching, number checking and labelling. That's a **deep** module. A shallow one would make you call all five steps yourself, in the right order. Then the "door" is as complicated as the stuff behind it, and it isn't really helping you.
- **Leverage.** What the caller gets from depth. The CLI, the tests and any future web page each write one line, `check(ref, ans)`, and get all of it.
- **Locality.** What the person fixing it gets from depth. Say we decide "thirty" should count as "30". That fix goes in one place, `numbers()`, and every caller gets it for free. Nobody else's code changes.
- **Seam.** A place where you can swap out behaviour without editing the code around it. The front door of `check` is our one real seam. Tests and the CLI both plug in there.
- **Adapter.** Something that plugs into a seam. Our CLI is an adapter: it reads two files, calls `check`, and prints the report. It's a thin wrapper and that's fine. All the brains are behind the door.

Three rules from the skill, applied here:

1. **The deletion test.** Imagine deleting `check`. The CLI and every test would have to redo splitting, matching and number checking themselves. The complexity would come back in several places, so `check` is pulling its weight. Now imagine deleting a pointless `ClaimSplitterFactory` class. Nothing comes back, so it was never needed. Don't build it.
2. **Tests go through the front door.** The tests call `check(policy, answer)` and look at verdicts. They don't poke at `key_words`. Then we can rewrite the insides freely, and as long as the verdicts stay right, the tests stay green.
3. **One adapter is a guess, two is a real seam.** It's tempting to make the matcher pluggable ("one day we might use embeddings!"). We only have one matcher, so we don't add a plug for it. If an embeddings matcher ever shows up for real, that's when we add the seam.

### Step 5. The picture

```
   policy.txt   answer.txt
        \          /
         \        /
     ┌──────────────────┐
     │  check(ref, ans) │   ← the front door (interface): two strings in, report out
     ├──────────────────┤
     │ split_claims     │
     │ key_words        │   ← the insides (implementation): free to change
     │ numbers          │
     │ best_match       │
     │ judge            │
     └──────────────────┘
        /          \
   cli.py          tests/
  (adapter:        (go through the
   files in,        same front door)
   text out)
```

---

## Part 2: The build plan

### Files

```
grounded/
  checker.py      # check() and the five tiny helpers. All the logic lives here.
  __main__.py     # CLI: python -m grounded policy.txt answer.txt
cases/
  policy.txt      # a short made-up refund/shipping policy
  supported.txt   # answer the policy fully backs up
  unsupported.txt # answer that changes a number / invents a rule
  partial.txt     # answer that's half real, half invented
tests/
  test_cases.py   # runs the three cases through check() and asserts verdicts
README.md         # what it is, how to run it, how it works in 5 lines
NOTES.md          # where the checker gets it wrong (stretch)
```

### Core (about 45 minutes)

1. **Write the cases first (10 min).** Write `policy.txt` and the three answers by hand, in your own words. The brief says "cases you wrote yourself", so this part is yours. Codex can build the checker.
2. **Write the tests (5 min).** One test per case, each asserting the overall verdict and one specific claim's verdict. They will fail at this point.
3. **Write `checker.py` (20 min).** The five helpers plus `check()`. Plain dataclasses for the report.
4. **Write the CLI (5 min).** Read two files, call `check`, print one line per claim (`[PARTIAL] claim text, missing: shipping`), and exit with code 1 if anything is unsupported.
5. **Write the README (5 min).** Include the run commands `python -m grounded cases/policy.txt cases/partial.txt` and `python -m unittest`.

### Stretches (only if there's time)

- **Contradicts.** Add a fourth verdict, `contradicted`, for when a number differs or the negation flips ("can" vs "cannot") against the matched line. Right now those just count as `unsupported`.
- **Off topic.** If no policy line shares more than one important word, give the reason "off topic".
- **Missing required facts.** Add `check(reference, answer, required=["30 days"])` to flag required facts the answer never mentions. It's an optional keyword, so the simple call stays the same.
- **NOTES.md.** Write down honest failure modes: synonyms ("money back" vs "refund"), paraphrase, spelled-out numbers ("thirty"), a claim that is true but spread across two policy sentences, and word overlap with the meaning flipped ("refunds are not available after 30 days").

### Repo hygiene

- Public repo: `Akshat-bhatia73/grounded-or-not`
- All `gh` and `git` actions go through the `Akshat-bhatia73` account, with commits under its noreply email
- No secrets and no employer code

### Two things to decide

- The brief says **"Use Codex to build it."** This plan is the "ask it to propose a plan, then push back" step. Hand Codex Part 2 and argue with it.
- The brief says **"three example cases you wrote yourself."** Write `cases/` by hand, even if Codex writes the code.
