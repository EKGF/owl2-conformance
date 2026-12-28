"""Check the evidence for each entailment check of the suite under the RDF-Based Semantics."""
import json
from pathlib import Path
import re
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "sources/w3c-owl2/evidence"
sys.dont_write_bytecode = True
sys.path.insert(0, str(EVIDENCE))
import checks  # noqa: E402
import countermodel  # noqa: E402
import interpretation  # noqa: E402
from interpretation import Model  # noqa: E402
import models  # noqa: E402
import proofs  # noqa: E402

ERRATUM = "class-or-list-need-not-exist"
BY_HAND = {"Consistent-but-all-unsat"}
CHECKS = checks.read_checks()


class VerdictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = countermodel.examine_all(models.MODELS)
        cls.proved = {case for case, rules in proofs.prove_all(CHECKS).items()
                      if rules is not None}

    def test_every_counter_model_is_good(self):
        for result in self.results:
            self.assertTrue(result.is_good(), f"{result} {result.errors[:5]}")
            self.assertGreater(result.conditions, 56000)

    def test_each_check_has_one_verdict_and_the_suite_agrees(self):
        self.assertEqual(len(CHECKS), 149)
        wrong = {case for case, check in CHECKS.items() if ERRATUM in check.errata}
        self.assertEqual(wrong, models.WRONG_ENTAILMENTS.keys())
        self.assertEqual({case for case, check in CHECKS.items() if not check.label},
                         models.RIGHT_NON_ENTAILMENTS.keys())
        self.assertEqual(self.proved, CHECKS.keys() - models.MODELS.keys() - BY_HAND)
        self.assertEqual((len(wrong), len(self.proved | BY_HAND)), (24, 116))

    def test_the_readme_has_the_same_cases_and_numbers(self):
        readme = (EVIDENCE / "README.md").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r"(?m)^\| `([^`]+)` \|", readme)), models.MODELS.keys())
        total = sum(result.conditions for result in self.results)
        self.assertIn(f"{total:,} conditions", readme)
        suite = (ROOT / "suites/w3c-owl2/README.md").read_text(encoding="utf-8")
        for row in ("| It follows | 116 | 24 |", "| It does not follow | 9 | 0 |"):
            self.assertIn(row, readme)
            self.assertIn(row, suite)


class MistakeTests(unittest.TestCase):
    """The programs must notice a mistake, or their answer means nothing."""

    def assert_conclusion_is_true(self, *arguments, **others):
        result = countermodel.examine(*arguments, **others)
        self.assertEqual((result.errors, result.premise, result.conclusion), ([], True, True))

    def test_a_conclusion_is_true_once_its_class_exists(self):
        self.assert_conclusion_is_true("DisjointClasses-001", more=[
            ("<x#NoGirl>", "owl:complementOf", "<http://example.org/Girl>")])

    def test_a_conclusion_is_true_once_its_list_exists(self):
        a = "<http://www.w3.org/2002/03owlt/I5.5/premises005#a>"
        self.assert_conclusion_is_true("WebOnt-I5.5-005", more=[
            ("_:list", "rdf:first", a), ("_:list", "rdf:rest", "rdf:nil")])

    def test_a_conclusion_is_true_once_its_restriction_exists(self):
        p = next(x for x, _, y in CHECKS["bnode2somevaluesfrom"].premise
                 if y == "owl:ObjectProperty")
        self.assert_conclusion_is_true("bnode2somevaluesfrom", more=[
            ("_:r", "rdf:type", "owl:Restriction"), ("_:r", "owl:onProperty", p),
            ("_:r", "owl:someValuesFrom", "owl:Thing")])

    def test_a_conclusion_is_true_once_its_pair_exists(self):
        self.assert_conclusion_is_true("New-Feature-ObjectPropertyChain-BJP-004", Model(
            pairs={"p": [("u", "v"), ("v", "w"), ("u", "w")]}))

    def test_a_premise_is_false_with_a_wrong_model(self):
        for case, model in (("WebOnt-cardinality-002", Model({"c": "u v"}, {"p": [("u", "v")]})),
                            ("New-Feature-Keys-004",
                             Model({"GriffinFamilyMember": "Peter Peter_Griffin"}))):
            result = countermodel.examine(case, model)
            self.assertEqual((result.errors, result.premise), ([], False), case)

    def test_a_key_is_tested_for_all_members_of_a_large_class(self):
        """An older program looked at 400 members only, in an order that depended on chance."""
        many = " ".join(f"m{number}" for number in range(1000))
        model = Model({"GriffinFamilyMember": f"{many} Peter Peter_Griffin"},
                      {"hasName": [(name, '"other"^^xsd:string') for name in many.split()[:1]]})

        def claim_the_key(found):
            node = next(y for x, p, y in found.premise if p == "owl:hasKey")
            found.pairs["owl:hasKey"] |= {("GriffinFamilyMember", node)}
        result = countermodel.examine("New-Feature-Keys-004", model, change=claim_the_key)
        self.assertEqual([error[:2] for error in result.errors],
                         [("owl:hasKey", "GriffinFamilyMember")])
        with_one = Model(model.members, model.pairs, {"Peter_Griffin": "Peter"})
        self.assertEqual(countermodel.examine("New-Feature-Keys-004", with_one).errors, [])

    def test_a_wrong_class_or_pair_is_found(self):
        def change_a_restriction(found):
            node = next(x for x, p, _ in found.premise if p == "owl:someValuesFrom")
            found.members[node] |= {"_:other"}

        def add_a_union(found):
            found.pairs["owl:unionOf"] |= {("A", "rdf:nil")}
        errors = countermodel.examine("WebOnt-I5.2-006", change=change_a_restriction).errors
        self.assertIn("Table 5.6", {error[0] for error in errors})
        errors = countermodel.examine("WebOnt-equivalentClass-006", change=add_a_union).errors
        self.assertIn(("owl:unionOf", "A", "rdf:nil"), [error[:3] for error in errors])

    def test_a_mistake_in_a_table_is_found(self):
        case = "New-Feature-SelfRestriction-002"
        wrong = interpretation.CHARACTERISTICS | {"owl:FunctionalProperty": set()}
        with mock.patch.object(interpretation, "CHARACTERISTICS", wrong):
            errors = countermodel.examine(case).errors
        self.assertEqual({error[2] for error in errors}, {"owl:FunctionalProperty"})
        wrong = interpretation.DISJOINT | {frozenset((interpretation.TYPE, interpretation.SOURCE))}
        with mock.patch.object(interpretation, "DISJOINT", wrong):
            errors = countermodel.examine(case).errors
        self.assertEqual({error[0] for error in errors}, {"owl:propertyDisjointWith"})

    def test_a_proof_fails_when_the_premise_loses_a_triple(self):
        """Only facts about the vocabulary, and "x is x", need nothing from the premise."""
        def is_proved_without(check, triple):
            rest = [other for other in check.premise if other != triple]
            return proofs.rules_for(checks.Entailment(
                check.case, True, [], rest, check.conclusion)) is not None
        small = [check for case, check in CHECKS.items() if len(check.premise) <= 30
                 and case not in models.MODELS]
        self.assertGreater(len(small), 100)
        self.assertEqual({check.case for check in small if all(
            is_proved_without(check, triple) for triple in check.premise
            if triple[1] not in ("rdf:first", "rdf:rest"))}, {f"rdfbased-sem-{name}" for name in (
                "class-nothing-type", "class-thing-type", "eqdis-sameas-rflxv",
                "prop-backwardcompatiblewith-type-annot", "prop-comment-type",
                "prop-deprecated-type", "prop-incompatiblewith-type-annot",
                "prop-isdefinedby-type", "prop-label-type", "prop-priorversion-type-annot",
                "prop-seealso-type", "prop-versioninfo-type")})


if __name__ == "__main__":
    unittest.main()
