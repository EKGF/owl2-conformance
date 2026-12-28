"""The counter-models: what each adds to the premise of its case. README.md says why they work.

No model gives a class that the premise defines, such as a restriction. Those are computed.
"""
from interpretation import Model

FIVE_VALUES = Model({"A": "a1 a2", "B": "b1 b2 b3"}, {
    "p": [("u", "a1"), ("u", "a2")], "q": [("u", "b1"), ("u", "b2"), ("u", "b3")],
    "r": [("u", "a1"), ("u", "a2"), ("u", "b1"), ("u", "b2"), ("u", "b3")]})
ONE_VALUE = Model({"c": "u"}, {"p": [("u", "v")]})
TWO_VALUES = Model({"c": "u"}, {"p": [("u", "v"), ("u", "w")]})

# W3C says that these follow. They have the erratum class-or-list-need-not-exist.
WRONG_ENTAILMENTS = {
    "DisjointClasses-001": Model({"Boy": "Stewie", "Girl": "gina"}),
    "DisjointClasses-003": Model({"Boy": "Stewie", "Girl": "gina", "Dog": "rex"}),
    "New-Feature-DataQCR-001": Model(),
    "New-Feature-DisjointDataProperties-002": Model(),
    "New-Feature-DisjointObjectProperties-002": Model(),
    "New-Feature-ObjectQCR-001": Model({"Man": "Stewie Chris"}),
    "New-Feature-ObjectQCR-002": Model({"Woman": "Meg"}),
    "New-Feature-SelfRestriction-002": Model(),
    "WebOnt-I5.2-006": Model(pairs={"q": [("u", "u")], "r": [("v", "v")],
                                    "s": [("u", "u"), ("v", "v")]}),
    "WebOnt-I5.24-003": Model({"A": "v"}, {"prop": [("u", "v")]}),
    "WebOnt-I5.26-009": Model(pairs={"p": [("u", "v")]}),
    "WebOnt-I5.26-010": Model(pairs={"p": [("u", "v")]}),
    "WebOnt-I5.5-005": Model(),
    "WebOnt-SymmetricProperty-002": Model(),
    "WebOnt-TransitiveProperty-002": Model(),
    "WebOnt-cardinality-001": ONE_VALUE,
    "WebOnt-cardinality-002": ONE_VALUE,
    "WebOnt-cardinality-003": TWO_VALUES,
    "WebOnt-cardinality-004": TWO_VALUES,
    "WebOnt-description-logic-901": FIVE_VALUES,
    "WebOnt-equivalentClass-006": Model({"A": "u", "B": "v"}),
    "WebOnt-unionOf-003": Model(),
    "WebOnt-unionOf-004": Model(),
    "bnode2somevaluesfrom": Model(),
}


def chains(*texts: str) -> list[tuple[str, str]]:
    """Pairs, written as paths: "a b c" has the pairs (a, b) and (b, c)."""
    return [pair for text in texts for pair in zip(text.split(), text.split()[1:])]


# W3C says that these do not follow, and is right.
RIGHT_NON_ENTAILMENTS = {
    "New-Feature-Keys-004": Model({"GriffinFamilyMember": "Peter"},
                                  same={"Peter_Griffin": "Peter"}),
    "New-Feature-Keys-007": Model({"Person": "Peter", "Man": "m"}, {
        "marriedTo": [("Lois", "m")], "hasSSN": [("m", '"123-45-6789"^^xsd:string')]}),
    "New-Feature-ObjectPropertyChain-BJP-004": Model(pairs={"p": [("u", "v"), ("v", "w")]}),
    "WebOnt-I4.6-004": Model({"C1": "u", "C2": "u"}),
    "WebOnt-I5.8-007": Model(pairs={"p": [("u", '"-1"^^xsd:integer')]}),
    "WebOnt-allValuesFrom-002": Model({"r": "i"}),
    # Found with the search of proofs.py: a branch that it cannot close.
    "WebOnt-description-logic-209": Model({
        "TOP": """V16448 V16457 V16460 V16462 V16465 n4 n9 n11 n12 n14 n16 n19 n22 n25 n28""",
        "C2": "V16449 n5 n10", "C8": "V16449 n5 n10", "C12": "V16459", "C4": "V16459",
        "C102": "n10", "C16": "", "C114": "", "C118": ""}, {"R1": chains(
            "V16439 n1 n2 n3 n4 n5", "V16439 n6 n7 n8 n9 n10", "V16441 n17 n18 n19",
            "V16442 n20 n21 n22", "n1 n23 n24 n25", "n2 n13 n14", "n3 n11", "n6 n26 n27 n28",
            "n7 n15 n16", "n8 n12")}),
    "WebOnt-description-logic-902": FIVE_VALUES,
    "WebOnt-equivalentClass-005": Model({"c1": "u"}, {"p": [("u", "v")]}),
}
MODELS = WRONG_ENTAILMENTS | RIGHT_NON_ENTAILMENTS
