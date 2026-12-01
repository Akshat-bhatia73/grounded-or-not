import contextlib
import io
import unittest
from pathlib import Path

from grounded import NO_CLAIM, PARTIAL, SUPPORTED, UNSUPPORTED, check
from grounded.__main__ import main

CASES = Path(__file__).resolve().parent.parent / "cases"
POLICY = (CASES / "policy.txt").read_text(encoding="utf-8")


def run(name):
    return check(POLICY, (CASES / name).read_text(encoding="utf-8"))


def verdicts(report):
    return [c.verdict for c in report.claims]


def one(reference, sentence):
    claims = check(reference, sentence).claims
    assert len(claims) == 1, claims
    return claims[0]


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
        claim = one(POLICY, "You can get a full refund within 60 days.")
        self.assertEqual(claim.verdict, UNSUPPORTED)
        self.assertIn("60", claim.reason)

    def test_flipped_negation_is_unsupported(self):
        claim = one(POLICY, "Sale items can be returned.")
        self.assertEqual(claim.verdict, UNSUPPORTED)
        self.assertEqual(claim.evidence, "Sale items cannot be returned.")

    def test_non_and_without_count_as_negation(self):
        policy = "Sale items are non-refundable. Gift cards are sold without an expiry date."
        self.assertEqual(one(policy, "Sale items are refundable.").verdict, UNSUPPORTED)
        self.assertEqual(one(policy, "Gift cards are sold with an expiry date.").verdict, UNSUPPORTED)
        self.assertEqual(one(policy, "Sale items are non-refundable.").verdict, SUPPORTED)

    def test_word_endings_do_not_change_the_verdict(self):
        self.assertEqual(one(POLICY, "Standard shipping will take 5 business days.").verdict, SUPPORTED)
        self.assertEqual(
            one(POLICY, "Customers can request a full refund within 30 days of purchasing.").verdict,
            SUPPORTED,
        )

    def test_number_formats(self):
        policy = "Orders over $1,000 ship free. The fee is 5%."
        self.assertEqual(one(policy, "Orders over $1000 ship free.").verdict, SUPPORTED)
        self.assertEqual(one(policy, "The fee is 5 percent.").verdict, SUPPORTED)
        self.assertEqual(one(policy, "Orders over $1,500 ship free.").verdict, UNSUPPORTED)

    def test_one_key_word_claim_can_be_supported(self):
        self.assertEqual(one("No refunds. Shipping is free.", "No refunds.").verdict, SUPPORTED)


class Splitting(unittest.TestCase):
    BULLETS = (
        "# Refund policy\n"
        "- Full refund within 30 days of purchase\n"
        "- Sale items cannot be returned\n"
        "1. Standard shipping takes 5 business days\n"
    )

    def test_each_bullet_is_its_own_policy_line(self):
        claim = one(self.BULLETS, "Sale items can be returned.")
        self.assertEqual(claim.verdict, UNSUPPORTED)
        self.assertEqual(claim.evidence, "Sale items cannot be returned")

    def test_abbreviation_does_not_split_a_sentence(self):
        text = "Refunds, e.g. for damaged items, are sent within 5 days."
        self.assertEqual(one(text, text).verdict, SUPPORTED)


class Greetings(unittest.TestCase):
    def test_greetings_are_not_judged(self):
        report = check(
            POLICY,
            "Thanks for reaching out! You can get a full refund within 30 days of purchase. "
            "Let me know if you need anything else.",
        )
        self.assertEqual(verdicts(report), [NO_CLAIM, SUPPORTED, NO_CLAIM])
        self.assertEqual(report.verdict, SUPPORTED)

    def test_a_greeting_does_not_hide_a_claim(self):
        self.assertEqual(one(POLICY, "Hi, sale items can be returned.").verdict, UNSUPPORTED)

    def test_nothing_to_judge(self):
        self.assertEqual(check(POLICY, "").verdict, NO_CLAIM)
        self.assertEqual(check(POLICY, "Thanks!").verdict, NO_CLAIM)
        self.assertEqual(check("", "Refunds take 30 days.").verdict, UNSUPPORTED)


class PlanTable(unittest.TestCase):
    """Every row of the 'Target behaviour' table in PLAN.md."""

    ROWS = [
        ("You can get a full refund within 30 days of purchase.", SUPPORTED, ()),
        ("You can get a full refund within 60 days.", UNSUPPORTED, None),
        ("You cannot get a full refund within 30 days of purchase.", UNSUPPORTED, None),
        ("Sale items can be returned.", UNSUPPORTED, None),
        ("You can get a full cash refund within 30 days of purchase.", PARTIAL, ("cash",)),
        ("You can get a full refund within 30 days, and we pay return shipping.",
         PARTIAL, ("pay", "return", "shipping")),
        ("Our office is open on weekends.", UNSUPPORTED, None),
    ]

    def test_rows(self):
        for sentence, expected, missing in self.ROWS:
            with self.subTest(sentence=sentence):
                claim = one(POLICY, sentence)
                self.assertEqual(claim.verdict, expected, claim.reason)
                if missing is not None:
                    self.assertEqual(claim.missing, missing)


class CommandLine(unittest.TestCase):
    def exit_code(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return main(list(argv))

    def test_exit_code_is_zero_only_when_supported(self):
        policy = str(CASES / "policy.txt")
        self.assertEqual(self.exit_code(policy, str(CASES / "supported.txt")), 0)
        self.assertEqual(self.exit_code(policy, str(CASES / "partial.txt")), 1)
        self.assertEqual(self.exit_code(policy, str(CASES / "unsupported.txt")), 1)

    def test_bad_usage(self):
        self.assertEqual(self.exit_code(), 2)
        self.assertEqual(self.exit_code("no-such-file.txt", "no-such-file.txt"), 2)


if __name__ == "__main__":
    unittest.main()
