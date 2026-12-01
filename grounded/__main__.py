"""CLI: python -m grounded REFERENCE_FILE ANSWER_FILE"""

import sys

from grounded.checker import UNSUPPORTED, check


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m grounded REFERENCE_FILE ANSWER_FILE", file=sys.stderr)
        return 2
    with open(argv[0], encoding="utf-8") as f:
        reference = f.read()
    with open(argv[1], encoding="utf-8") as f:
        answer = f.read()

    report = check(reference, answer)
    for claim in report.claims:
        print(f"[{claim.verdict.upper()}] {claim.text}")
        print(f"    {claim.reason}")
        if claim.evidence:
            print(f"    policy line: {claim.evidence}")
    print(f"\noverall: {report.verdict}")
    return 1 if any(c.verdict == UNSUPPORTED for c in report.claims) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
