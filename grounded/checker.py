"""Check which sentences of an answer a reference document supports.

The only public entry point is `check(reference, answer)`. Everything else in
this file is a helper and may change.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

SUPPORTED = "supported"
PARTIAL = "partial"
UNSUPPORTED = "unsupported"

# Words that carry no fact on their own. Prepositions such as "within",
# "after" and "before" are deliberately NOT here: they change meaning.
FILLER = {
    "a", "an", "the", "and", "or", "but", "so", "if", "then", "also",
    "i", "me", "my", "you", "your", "we", "our", "us", "they", "them", "their",
    "it", "its", "this", "that", "these", "those", "there", "here",
    "is", "are", "was", "were", "be", "been", "being", "am",
    "can", "could", "will", "would", "shall", "should", "may", "might", "must",
    "do", "does", "did", "have", "has", "had", "get", "gets", "got",
    "of", "to", "in", "on", "at", "for", "by", "with", "from", "as", "into",
    "just", "any", "all", "some", "yes", "please",
}

NEGATIONS = {"not", "no", "never", "cannot", "none", "nor"}

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_TOKEN = re.compile(r"\d+(?:\.\d+)?%?|[a-z]+(?:'[a-z]+)?")
_NUMBER = re.compile(r"\d+(?:\.\d+)?%?")


@dataclass(frozen=True)
class Claim:
    text: str
    verdict: str
    evidence: str | None
    missing: list[str] = field(default_factory=list)
    reason: str = ""


@dataclass(frozen=True)
class Report:
    verdict: str
    claims: list[Claim]


def check(reference: str, answer: str) -> Report:
    """Judge every sentence of `answer` against `reference`.

    Pure: no printing, no file access, no state. Same input, same output.
    """
    policy_lines = split_claims(reference)
    claims = [judge(text, best_match(text, policy_lines)) for text in split_claims(answer)]
    return Report(verdict=overall(claims), claims=claims)


# --- helpers -----------------------------------------------------------------

def split_claims(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_END.split(text.strip()) if s.strip()]


def _tokens(sentence: str) -> list[str]:
    return _TOKEN.findall(sentence.lower().replace("’", "'"))


def _stem(word: str) -> str:
    if _NUMBER.fullmatch(word):
        return word
    for suffix, keep in (("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3 and not word.endswith("ss"):
            return word[: -len(suffix)] + keep
    return word


def key_words(sentence: str) -> dict[str, str]:
    """Map trimmed form -> original word, for words that carry a fact."""
    keys: dict[str, str] = {}
    for tok in _tokens(sentence):
        if tok in FILLER or _is_negation(tok):
            continue
        keys.setdefault(_stem(tok), tok)
    return keys


def numbers(sentence: str) -> set[str]:
    return set(_NUMBER.findall(sentence))


def _is_negation(token: str) -> bool:
    return token in NEGATIONS or token.endswith("n't")


def is_negated(sentence: str) -> bool:
    return any(_is_negation(t) for t in _tokens(sentence))


def best_match(claim: str, policy_lines: list[str]) -> str | None:
    """The policy line sharing the most key words with the claim (first wins ties)."""
    claim_keys = key_words(claim).keys()
    best, best_shared = None, 0
    for line in policy_lines:
        shared = len(claim_keys & key_words(line).keys())
        if shared > best_shared:
            best, best_shared = line, shared
    return best


def judge(claim: str, line: str | None) -> Claim:
    claim_keys = key_words(claim)
    line_keys = key_words(line).keys() if line else set()
    missing = [orig for stem, orig in claim_keys.items() if stem not in line_keys]
    present = len(claim_keys) - len(missing)

    def result(verdict: str, reason: str) -> Claim:
        return Claim(claim, verdict, line, missing, reason)

    # Rule 2: nothing to compare with.
    if line is None or present < 2:
        return result(UNSUPPORTED, "policy says nothing about this")

    # Rule 3: numbers must match.
    extra = sorted(numbers(claim) - numbers(line))
    if extra:
        theirs = ", ".join(sorted(numbers(line))) or "no number"
        return result(UNSUPPORTED, f"answer says {', '.join(extra)}, policy line says {theirs}")

    # Rule 4: negation must match.
    if is_negated(claim) != is_negated(line):
        return result(UNSUPPORTED, "policy line says the opposite")

    # Rules 5 and 6: key word coverage.
    if not missing:
        return result(SUPPORTED, "every key word is in the policy line")
    if present * 2 >= len(claim_keys):
        return result(PARTIAL, "policy never mentions: " + ", ".join(missing))
    return result(UNSUPPORTED, "policy never mentions: " + ", ".join(missing))


def overall(claims: list[Claim]) -> str:
    verdicts = {c.verdict for c in claims}
    if verdicts == {SUPPORTED}:
        return SUPPORTED
    if not verdicts or verdicts == {UNSUPPORTED}:
        return UNSUPPORTED
    return PARTIAL
