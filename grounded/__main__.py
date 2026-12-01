"""CLI: python -m grounded REFERENCE_FILE ANSWER_FILE

Exit code 0 if the whole answer is supported, 1 if it is not, 2 on bad usage.
"""

import sys

from grounded import SUPPORTED, check


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m grounded REFERENCE_FILE ANSWER_FILE", file=sys.stderr)
        return 2
    try:
        reference, answer = (open(path, encoding="utf-8").read() for path in argv)
    except OSError as err:
        print(f"cannot read {err.filename}: {err.strerror}", file=sys.stderr)
        return 2

    report = check(reference, answer)
    for claim in report.claims:
        print(f"[{claim.verdict.upper()}] {claim.text}")
        print(f"    {claim.reason}")
        if claim.evidence:
            print(f"    policy line: {claim.evidence}")
    print(f"\noverall: {report.verdict}")
    return 0 if report.verdict == SUPPORTED else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
