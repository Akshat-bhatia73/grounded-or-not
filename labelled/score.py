"""Score the checker against hand-labelled sentences.

    python3 -m labelled.score

Each row of sentences.tsv has what a person says the verdict should be
(`human`) and what the checker returned when the row was recorded (`checker`).
"""

from __future__ import annotations

import csv
from pathlib import Path

from grounded import SUPPORTED, check

HERE = Path(__file__).resolve().parent


def rows() -> list[dict[str, str]]:
    """Every labelled row, with the checker's verdict today added as `now`."""
    policy = (HERE / "policy.md").read_text(encoding="utf-8")
    with open(HERE / "sentences.tsv", encoding="utf-8", newline="") as f:
        labelled = list(csv.DictReader(f, delimiter="\t"))
    for row in labelled:
        claims = check(policy, row["sentence"]).claims
        assert len(claims) == 1, f"expected one sentence: {row['sentence']!r}"
        row["now"] = claims[0].verdict
    return labelled


def main() -> None:
    labelled = rows()
    wrong = [r for r in labelled if r["now"] != r["human"]]
    for row in labelled:
        mark = "ok   " if row["now"] == row["human"] else "WRONG"
        print(f"{mark} human={row['human']:<11} checker={row['now']:<11} [{row['kind']}] {row['sentence']}")
    passed_wrong = [r for r in wrong if r["now"] == SUPPORTED]
    marked_down = [r for r in wrong if r["human"] == SUPPORTED]
    print(f"\n{len(labelled) - len(wrong)} of {len(labelled)} match the human label")
    print(f"{len(passed_wrong)} wrong answers passed as supported")
    print(f"{len(marked_down)} true answers marked down")
    print(f"{len(wrong) - len(passed_wrong) - len(marked_down)} other mismatches")


if __name__ == "__main__":
    main()
