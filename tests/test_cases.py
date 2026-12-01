import unittest
from pathlib import Path

from grounded.checker import PARTIAL, SUPPORTED, UNSUPPORTED, check

CASES = Path(__file__).resolve().parent.parent / "cases"
POLICY = (CASES / "policy.txt").read_text(encoding="utf-8")


def run(name):
    return check(POLICY, (CASES / name).read_text(encoding="utf-8"))


def verdicts(report):
    return [c.verdict for c in report.claims]


class ExampleCases(unittest.TestCase):
    def test_supported(self):
        report = run("supported.txt")
        self.assertEqual(report.verdict, SUPPORTED)
        self.assertEqual(verdicts(report), [SUPPORTED, SUPPORTED])

    def test_unsupported(self):
        report = run("unsupported.txt")
        self.assertEqual(report.verdict, UNSUPPORTED)
        self.assertEqual(verdicts(report), [UNSUPPORTED, UNSUPPORTED])

    def test_partial(self):
        report = run("partial.txt")
        self.assertEqual(report.verdict, PARTIAL)
        self.assertEqual(verdicts(report), [SUPPORTED, UNSUPPORTED])


class Guards(unittest.TestCase):
    def test_changed_number_is_unsupported(self):
        claim = check(POLICY, "You can get a full refund within 60 days.").claims[0]
        self.assertEqual(claim.verdict, UNSUPPORTED)
        self.assertIn("60", claim.reason)

    def test_flipped_negation_is_unsupported(self):
        claim = check(POLICY, "Sale items can be returned.").claims[0]
        self.assertEqual(claim.verdict, UNSUPPORTED)
        self.assertEqual(claim.evidence, "Sale items cannot be returned.")


class PlanTable(unittest.TestCase):
    """Every row of the 'Target behaviour' table in PLAN.md."""

    ROWS = [
        ("You can get a full refund within 30 days of purchase.", SUPPORTED, []),
        ("You can get a full refund within 60 days.", UNSUPPORTED, None),
        ("You cannot get a full refund within 30 days of purchase.", UNSUPPORTED, None),
        ("Sale items can be returned.", UNSUPPORTED, None),
        ("You can get a full cash refund within 30 days of purchase.", PARTIAL, ["cash"]),
        ("You can get a full refund within 30 days, and we pay return shipping.",
         PARTIAL, ["pay", "return", "shipping"]),
        ("Our office is open on weekends.", UNSUPPORTED, None),
    ]

    def test_rows(self):
        for sentence, expected, missing in self.ROWS:
            with self.subTest(sentence=sentence):
                report = check(POLICY, sentence)
                self.assertEqual(len(report.claims), 1)
                claim = report.claims[0]
                self.assertEqual(claim.verdict, expected, claim.reason)
                if missing is not None:
                    self.assertEqual(claim.missing, missing)


if __name__ == "__main__":
    unittest.main()
