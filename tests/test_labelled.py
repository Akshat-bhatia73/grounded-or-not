import unittest

from labelled.score import rows


class LabelledSet(unittest.TestCase):
    """The checker's verdict on every labelled sentence is the one on record.

    This does not assert the checker is right. Rows where `checker` differs
    from `human` are known mistakes. If a change moves any verdict, this fails
    and sentences.tsv has to be updated on purpose.
    """

    def test_verdicts_match_the_record(self):
        for row in rows():
            with self.subTest(sentence=row["sentence"]):
                self.assertEqual(row["now"], row["checker"])


if __name__ == "__main__":
    unittest.main()
