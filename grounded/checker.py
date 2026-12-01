"""Check which sentences of an answer a reference document supports.

The public surface is `check(reference, answer)` and the `Report` / `Claim`
it returns. Everything prefixed with an underscore is a helper and may change.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

SUPPORTED = "supported"
PARTIAL = "partial"
UNSUPPORTED = "unsupported"
NO_CLAIM = "no claim"

# Words that carry no fact on their own. Prepositions such as "within",
# "after" and "before" are deliberately NOT here: they change meaning.
_FILLER = frozenset({
    "a", "an", "the", "and", "or", "but", "so", "if", "then", "also",
    "i", "me", "my", "you", "your", "we", "our", "us", "they", "them", "their",
    "it", "its", "this", "that", "these", "those", "there", "here",
    "is", "are", "was", "were", "be", "been", "being", "am",
    "can", "could", "will", "would", "shall", "should", "may", "might", "must",
    "do", "does", "did", "have", "has", "had", "get", "gets", "got",
    "of", "to", "in", "on", "at", "for", "by", "with", "from", "as", "into",
    "just", "any", "all", "some", "yes", "please",
})

_NEGATIONS = frozenset({"not", "no", "never", "cannot", "none", "nor", "neither", "without", "non"})

_SENTENCE_END = re.compile(r"(?<=[.!?])(?<!e\.g\.)(?<!i\.e\.)\s+")
_LIST_MARKER = re.compile(r"^\s*(?:[-*•]+|#+|\d+[.)])\s+")
_TOKEN = re.compile(r"\d+(?:\.\d+)?%?|[a-z]+(?:'[a-z]+)?")
_NUMBER = re.compile(r"\d+(?:\.\d+)?%?")
_THOUSANDS_COMMA = re.compile(r"(?<=\d),(?=\d{3}\b)")
_PERCENT_WORD = re.compile(r"(?<=\d)\s*percent\b")
_NON_PREFIX = re.compile(r"\bnon-?(?=[a-z]{4})")


@dataclass(frozen=True)
class Claim:
    text: str
    verdict: str
    evidence: str | None
    missing: tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class Report:
    verdict: str
    claims: tuple[Claim, ...]


def check(reference: str, answer: str) -> Report:
    """Judge every sentence of `answer` against `reference`.

    Pure: no printing, no file access, no state. Same input, same output.
    """
    lines = [_read(text) for text in _split_sentences(reference)]
    claims = tuple(_judge(claim, _best_match(claim, lines))
                   for claim in map(_read, _split_sentences(answer)))
    return Report(verdict=_overall(claims), claims=claims)


# --- reading a sentence ------------------------------------------------------

@dataclass(frozen=True)
class _Sentence:
    """A sentence with everything the rules need, worked out once."""
    text: str
    keys: dict[str, str]        # trimmed form -> word as written
    numbers: frozenset[str]
    negated: bool


def _split_sentences(text: str) -> list[str]:
    """Split on sentence ends and on line breaks; drop list markers.

    A line break always ends a sentence, so a bulleted policy with no full
    stops still becomes one line per rule.
    """
    sentences = []
    for line in text.splitlines():
        line = _LIST_MARKER.sub("", line).strip()
        sentences += [s.strip() for s in _SENTENCE_END.split(line) if _TOKEN.search(s.lower())]
    return sentences


def _normalise(sentence: str) -> str:
    text = sentence.lower().replace("’", "'")
    text = _THOUSANDS_COMMA.sub("", text)       # 1,000 -> 1000
    text = _PERCENT_WORD.sub("%", text)         # 5 percent -> 5%
    return _NON_PREFIX.sub("non ", text)        # non-refundable -> non refundable


def _is_negation(token: str) -> bool:
    return token in _NEGATIONS or token.endswith("n't")


def _stem(word: str) -> str:
    """Crude trimming so that take/takes/taking and ship/shipped/shipping agree."""
    if word[0].isdigit():
        return word
    if word.endswith("ies") and len(word) > 4:
        word = word[:-3] + "y"
    elif word.endswith(("sses", "ches", "shes", "xes", "zes")):
        word = word[:-2]
    elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        word = word[:-1]
    for suffix in ("ing", "ed"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)]
            break
    if len(word) > 3 and word.endswith("e"):
        word = word[:-1]
    if len(word) > 3 and word[-1] == word[-2] and word[-1] not in "aeiou":
        word = word[:-1]
    return word


def _read(text: str) -> _Sentence:
    tokens = _TOKEN.findall(_normalise(text))
    keys: dict[str, str] = {}
    for token in tokens:
        if token not in _FILLER and not _is_negation(token):
            keys.setdefault(_stem(token), token)
    return _Sentence(
        text=text,
        keys=keys,
        numbers=frozenset(t for t in tokens if t[0].isdigit()),
        negated=any(_is_negation(t) for t in tokens),
    )


# Greetings and sign-offs. A sentence built only from these words (and filler)
# makes no claim about the policy, so it is not judged.
_COURTESY = frozenset(_stem(w) for w in """
    thanks thank hello hi hey dear sorry apologies apologise apologize
    inconvenience hope help helpful know let need anything else question reach
    out contact welcome regards best kind great good nice day glad happy feel
    free ask further more assist assistance sure certainly absolutely course
    understand appreciate patience wish wonderful today touch again soon
""".split())


# --- judging -----------------------------------------------------------------

def _best_match(claim: _Sentence, lines: list[_Sentence]) -> _Sentence | None:
    """The policy line sharing the most key words with the claim (first wins ties)."""
    best, best_shared = None, 0
    for line in lines:
        shared = len(claim.keys.keys() & line.keys.keys())
        if shared > best_shared:
            best, best_shared = line, shared
    return best


def _judge(claim: _Sentence, line: _Sentence | None) -> Claim:
    if claim.keys.keys() <= _COURTESY:
        return Claim(claim.text, NO_CLAIM, None, (), "greeting or sign-off, nothing to check")

    line_keys = line.keys.keys() if line else set()
    missing = tuple(word for stem, word in claim.keys.items() if stem not in line_keys)
    present = len(claim.keys) - len(missing)

    def result(verdict: str, reason: str) -> Claim:
        return Claim(claim.text, verdict, line.text if line else None, missing, reason)

    # Rule 2: nothing to compare with. One shared word is only enough when it
    # is the claim's only key word ("No refunds.").
    if line is None or present == 0 or (present < 2 and missing):
        return Claim(claim.text, UNSUPPORTED, None, missing, "policy says nothing about this")

    # Rule 3: numbers must match.
    extra = sorted(claim.numbers - line.numbers)
    if extra:
        theirs = ", ".join(sorted(line.numbers)) or "no number"
        return result(UNSUPPORTED, f"answer says {', '.join(extra)}, policy line says {theirs}")

    # Rule 4: negation must match.
    if claim.negated != line.negated:
        return result(UNSUPPORTED, "policy line says the opposite")

    # Rules 5 and 6: key word coverage.
    if not missing:
        return result(SUPPORTED, "every key word is in the policy line")
    if present * 2 >= len(claim.keys):
        return result(PARTIAL, "policy never mentions: " + ", ".join(missing))
    return result(UNSUPPORTED, "policy never mentions: " + ", ".join(missing))


def _overall(claims: tuple[Claim, ...]) -> str:
    """Greetings are left out. With nothing left to judge, the answer makes no claim."""
    verdicts = {c.verdict for c in claims} - {NO_CLAIM}
    if not verdicts:
        return NO_CLAIM
    if verdicts == {SUPPORTED}:
        return SUPPORTED
    if verdicts == {UNSUPPORTED}:
        return UNSUPPORTED
    return PARTIAL
