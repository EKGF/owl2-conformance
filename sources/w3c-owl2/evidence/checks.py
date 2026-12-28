"""The entailment checks of the suite that are asked under the RDF-Based Semantics.

    python3 -I sources/w3c-owl2/evidence/checks.py

prints what each conclusion needs that its premise does not have.
"""
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:  # `python3 -I` does not look here for modules.
    sys.path.insert(0, str(HERE))
from graph import Reader, components, instance, is_blank  # noqa: E402

SUITE = HERE.parents[2] / "suites/w3c-owl2"
RDF_BASED = "owl2-rdf-based-semantics"
EXPRESSIONS = {"owl:onProperty", "owl:complementOf", "owl:unionOf", "owl:intersectionOf",
               "owl:oneOf"}

# This case has documents in Functional-Style Syntax only. Its triples were made by hand with the
# Mapping to RDF Graphs.
ONTOLOGY, A, CLASS_A, DP = "<http://example.org/test>", *(
    f"<http://example.org/test#{name}>" for name in ("a", "A", "dp"))
HEADER = [(ONTOLOGY, "rdf:type", "owl:Ontology"), (DP, "rdf:type", "owl:DatatypeProperty")]
BY_HAND = {"Qualified-cardinality-boolean": (
    [*HEADER, (A, "rdf:type", "owl:NamedIndividual"), (CLASS_A, "rdf:type", "owl:Class"),
     (CLASS_A, "rdfs:subClassOf", "_:r"), ("_:r", "rdf:type", "owl:Restriction"),
     ("_:r", "owl:onProperty", DP), ("_:r", "owl:onDataRange", "xsd:boolean"),
     ("_:r", "owl:qualifiedCardinality", '"2"^^xsd:nonNegativeInteger'),
     (A, "rdf:type", CLASS_A)],
    [*HEADER, (A, DP, '"true"^^xsd:boolean'), (A, DP, '"false"^^xsd:boolean')])}


@dataclass
class Entailment:
    """One question: does the conclusion follow from the premise? `label` is the answer of W3C."""

    case: str
    label: bool
    errata: list[str]
    premise: list[tuple]
    conclusion: list[tuple]

    def new_parts(self) -> list[list]:
        """The parts of the conclusion that are not in the premise already.

        By the Interpolation Lemma (RDF Semantics, section 2), the others follow.
        """
        return [part for part in components(self.conclusion)
                if instance(part, self.premise) is None]

    def needs(self) -> str:
        parts = [part for part in self.new_parts()
                 if any(is_blank(term) for triple in part for term in triple)]
        names = {name for part in parts for _, name, _ in part}
        if "rdf:first" in names:
            return "a list"
        if names & EXPRESSIONS:
            return "a class or restriction"
        return "an individual" if parts else "nothing: it has only names"


def read_check(case: dict, check: dict) -> Entailment:
    documents = {document["name"]: document for document in case["documents"]}

    def read(name: str) -> list[tuple]:
        return Reader(SUITE / documents[name]["path"], documents[name]["base"]).triples
    if case["id"] in BY_HAND:
        premise, conclusion = BY_HAND[case["id"]]
    else:
        premise, conclusion = read(check["premise"]), read(check["goal"])
    for number, row in enumerate(case["imports"]):
        premise = premise + [tuple(f"_:i{number}{term[2:]}" if is_blank(term) else term
                                   for term in triple) for triple in read(row["document"])]
    return Entailment(case["id"], check["kind"] == "entails", check["errata"], premise, conclusion)


def read_checks(wanted=None) -> dict[str, Entailment]:
    """The checks by case. No case has two."""
    index = json.loads((SUITE / "index.json").read_bytes())
    return {case["id"]: read_check(case, check) for case in index["cases"]
            for check in case["checks"]
            if check["kind"] in ("entails", "not-entails") and RDF_BASED in check["semantics"]
            and (wanted is None or case["id"] in wanted)}


def main() -> int:
    found = Counter((check.label, check.needs()) for check in read_checks().values())
    for (label, needs), count in sorted(found.items(), reverse=True):
        print(f"{count:4} {'entails' if label else 'not-entails'}, needs {needs}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
