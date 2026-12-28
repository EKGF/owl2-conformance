"""Check the evidence for the errata that contradict approved W3C entailments."""
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "sources/w3c-owl2/evidence"
sys.dont_write_bytecode = True
sys.path.insert(0, str(EVIDENCE))
import countermodel  # noqa: E402
import interpretation  # noqa: E402

ERRATUM = "class-or-list-need-not-exist"


def sample(**extra) -> countermodel.Sample:
    return countermodel.Sample(interpretation.Interpretation(**extra))


class EvidenceTests(unittest.TestCase):
    def test_the_interpretation_breaks_exactly_the_conclusions_with_the_erratum(self):
        found = sample()
        conditions = countermodel.Conditions(found)
        self.assertEqual(conditions.errors, [])
        self.assertEqual((len(found.elements), conditions.count), (1001, 71001))
        answers = countermodel.answers(found)
        self.assertEqual(set(answers.values()), {(True, False)})
        index = json.loads((ROOT / "suites/w3c-owl2/index.json").read_bytes())
        self.assertEqual(answers.keys(), {case["id"] for case in index["cases"]
                                          for check in case["checks"]
                                          if ERRATUM in check["errata"]})
        readme = (EVIDENCE / "README.md").read_text(encoding="utf-8")
        for case in answers:
            self.assertIn(f"| `{case}` |", readme)

    def test_a_conclusion_is_true_once_its_class_exists(self):
        answers = countermodel.answers(sample(extra_classes={"NoGirl": ["gina"]}))
        self.assertEqual([case for case, found in answers.items() if found == (True, True)],
                         ["DisjointClasses-001"])

    def test_a_conclusion_is_true_once_its_list_exists(self):
        answers = countermodel.answers(sample(extra_lists={"x": ("a",)}))
        self.assertEqual([case for case, found in answers.items() if found == (True, True)],
                         ["WebOnt-I5.5-005"])

    def test_a_mistake_in_a_table_is_found(self):
        wrong = interpretation.CHARACTERISTICS | {"owl:FunctionalProperty": set()}
        with mock.patch.object(interpretation, "CHARACTERISTICS", wrong):
            errors = countermodel.Conditions(sample()).errors
        self.assertTrue(errors)
        self.assertEqual({error[2] for error in errors}, {"owl:FunctionalProperty"})


if __name__ == "__main__":
    unittest.main()
