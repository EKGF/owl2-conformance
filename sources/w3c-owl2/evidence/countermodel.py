"""Show for 33 entailment checks that the conclusion does not follow under the RDF-Based Semantics.

    python3 -I sources/w3c-owl2/evidence/countermodel.py [case ...]

For each case it reads the documents of W3C from suites/w3c-owl2 and builds the interpretation of
interpretation.py with the model of models.py. Then it tests the conditions of the specification by
brute force on a finite sample, with code of its own that reads only which pairs a property has. Last,
it looks for the premise (it must be true) and the conclusion (it must be false). The cases run side by
side. It ends with 0 if everything is as README.md says.
"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:  # `python3 -I` does not look here for modules.
    sys.path.insert(0, str(HERE))
from checks import read_checks  # noqa: E402
from graph import is_blank  # noqa: E402
from interpretation import (  # noqa: E402
    ABOUT_W, ANNOTATION_PROPERTIES, ASSERTION, CARDINALITIES, CHARACTERISTICS, CLASSES, DATATYPES,
    DIFFERENT, FACETS, INFINITE, ONTOLOGY_PROPERTIES, REGIONS, SAME, SOURCE, TARGET, TOP, TOP_DATA,
    TYPE, VALUE, Interpretation, pairwise)
from models import MODELS  # noqa: E402

# Properties that have no pairs in any of the interpretations.
WITHOUT_PAIRS = """owl:onProperties owl:onDatatype owl:withRestrictions owl:datatypeComplementOf
 owl:bottomDataProperty owl:bottomObjectProperty""".split()


class Sample:
    """A finite part of the universe, with the pairs that each property has in it."""

    def __init__(self, model: Interpretation):
        self.model, self.holds = model, model.holds
        base = sorted(model.named) + sorted(model.values, key=str)
        own = model.own_properties[:1]
        ends = [x for p in model.own_properties for pair in sorted(model.pairs[p], key=str)
                for x in pair]
        self.chosen = list(dict.fromkeys([
            "_:other", "owl:Thing", "rdfs:Class", "rdf:first", SAME, ("lit", 1),
            ("lit", "Peter Griffin"), *own, *ends[:6]]))
        # For the ranges: each class needs something that is not in it.
        for c in model.own_classes:
            lacks = model.named - model.members[c]
            if lacks and all(model.token(x) in model.members[c] for x in self.chosen):
                self.chosen.append(min(lacks))
        often = ("rdf:first", *own, "owl:bottomDataProperty", TYPE)
        terms = [("w", a, q, b) for a in self.chosen for q in sorted(model.properties)
                 for b in self.chosen]
        terms = [w for i, w in enumerate(terms) if i % 23 == 0 or w[2] in often]
        nested = [("w", terms[i], q, y) for i, q, y in
                  product((0, 5, 40), ("rdf:first", TYPE), ("_:other", terms[5], ("lit", 1)))]
        self.elements = base + terms + nested
        self.all = set(self.elements)
        self.about = self.chosen + terms[:3]
        blanks = [x for x in base if str(x).startswith("_:") and x not in self.chosen]
        few = self.chosen + blanks[:12] + terms[::9] + nested[:4]
        square = set(product(few, few))
        self.pairs = {p: set(pairs) for p, pairs in model.pairs.items()}
        self.pairs[TYPE] = {(x, c) for c in model.classes for x in self.elements
                            if self.holds(TYPE, x, c)}
        self.pairs[SAME] = {(x, x) for x in self.elements}
        self.pairs[TOP] = square
        self.pairs[DIFFERENT] = {(x, y) for x, y in square if x != y}
        self.pairs[TOP_DATA] = {(x, y) for x, y in square if y in model.values}
        for p in ABOUT_W:
            self.pairs[p] = {(x, y) for x in terms + nested for y in set(x[1:])
                             if y in self.all and self.holds(p, x, y)}
        self.members = {c: set() for c in model.classes}
        for x, c in self.pairs[TYPE]:
            self.members[c].add(x)

    def sequences(self) -> dict[str, list[tuple]]:
        """Every reading of every node as a list, from rdf:first and rdf:rest only."""
        first, rest = self.pairs["rdf:first"], self.pairs["rdf:rest"]

        def walk(node, seen):
            if node == "rdf:nil":
                return [()]
            return [(item, *tail) for x, item in first if x == node
                    for y, after in rest if y == node and after not in seen
                    for tail in walk(after, seen | {after})]
        return {node: walk(node, {node}) for node in {x for x, _ in first} | {"rdf:nil"}}


class Conditions:
    """Tests the conditions of the specification on a sample, and keeps what is wrong."""

    def __init__(self, sample: Sample):
        self.sample, self.holds = sample, sample.holds
        self.pairs, self.members = sample.pairs, sample.members
        self.classes, self.properties = self.members["rdfs:Class"], self.members["rdf:Property"]
        self.errors, self.count = [], 0
        self.vocabulary()
        self.domains_and_ranges()
        self.relations_of_classes()
        self.relations_of_properties()
        for node, readings in sample.sequences().items():
            for items in readings:
                self.sequence(node, items)
        self.restrictions()
        self.negative_assertions()

    def need(self, fits, *what) -> None:
        if not fits:
            self.errors.append(what)

    def iff(self, p, x, y, wanted) -> None:
        """An "if and only if" condition: the pair is there exactly when it is wanted."""
        self.count += 1
        self.need(((x, y) in self.pairs[p]) == bool(wanted), p, x, y, "should be", bool(wanted))

    def vocabulary(self) -> None:
        """Tables 5.1 and 5.2, the datatypes, and the axiomatic triples of RDF and RDFS."""
        m, model = self.members, self.sample.model
        self.need(self.properties == set(model.properties), "IP")
        self.need(self.classes == set(model.classes), "IC")
        self.need(m["rdfs:Resource"] == self.sample.all == m["owl:Thing"], "IR")
        self.need(not m["owl:Nothing"] and m["rdfs:Literal"] == set(model.values), "owl:Nothing, LV")
        for one, other in (("owl:Class", "rdfs:Class"), ("owl:DataRange", "rdfs:Datatype"),
                           ("owl:ObjectProperty", "rdf:Property")):
            self.need(m[one] == m[other], one, other)
        self.need(self.classes.issuperset(CLASSES + DATATYPES), "class names")
        self.need(m["rdfs:Datatype"].issuperset(DATATYPES), "datatype names")
        self.need(m["rdfs:Datatype"] <= self.classes, "IDC")
        self.need(all(m[d] <= m["rdfs:Literal"] for d in m["rdfs:Datatype"]), "datatypes in LV")
        for (_, value, names), d in product(REGIONS, DATATYPES):
            self.need((("lit", value) in m[d]) == (d in names), "value space", d, value)
        for kind in (*CHARACTERISTICS, "owl:DeprecatedProperty", "owl:AnnotationProperty",
                     "owl:DatatypeProperty", "owl:OntologyProperty",
                     "rdfs:ContainerMembershipProperty"):
            self.need(m[kind] <= self.properties, kind)
        self.need(m["owl:DeprecatedClass"] | m["owl:Restriction"] <= self.classes, "class kinds")
        self.need(m["owl:AnnotationProperty"].issuperset(ANNOTATION_PROPERTIES), "IOAP")
        self.need(m["owl:OntologyProperty"].issuperset(ONTOLOGY_PROPERTIES), "IOXP")
        self.need(m["owl:DatatypeProperty"].issuperset(
            [*FACETS, TOP_DATA, "owl:bottomDataProperty"]), "IODP")
        self.need(m["rdf:List"] == self.sample.sequences().keys(), "rdf:List has all sequences")
        self.need("rdf:_n" in m["rdfs:ContainerMembershipProperty"], "rdf:_n")
        for sub, above in (("rdf:Alt", "rdfs:Container"), ("rdf:Bag", "rdfs:Container"),
                           ("rdf:Seq", "rdfs:Container"), ("rdf:XMLLiteral", "rdfs:Literal"),
                           ("rdfs:ContainerMembershipProperty", "rdf:Property"),
                           ("rdfs:Datatype", "rdfs:Class")):
            self.need((sub, above) in self.pairs["rdfs:subClassOf"], sub, above)
        for sub, above in [("rdfs:isDefinedBy", "rdfs:seeAlso")] + [
                (p, "rdfs:member") for p in m["rdfs:ContainerMembershipProperty"]]:
            self.need((sub, above) in self.pairs["rdfs:subPropertyOf"], sub, above)
        for p in ("rdf:subject", "rdf:predicate", "rdf:object"):
            self.need((p, "rdf:Statement") in self.pairs["rdfs:domain"], p)

    def domains_and_ranges(self) -> None:
        """Table 5.3, and the domains and ranges of RDFS."""
        restriction, c, p = "owl:Restriction", "rdfs:Class", "rdf:Property"
        s, d, anything = "rdf:List", "rdfs:Datatype", "rdfs:Resource"
        negative = "owl:NegativePropertyAssertion"
        table = {
            (restriction, c): "owl:allValuesFrom owl:someValuesFrom owl:onClass",
            (restriction, "xsd:nonNegativeInteger"): """owl:cardinality owl:maxCardinality
             owl:minCardinality owl:maxQualifiedCardinality owl:minQualifiedCardinality
             owl:qualifiedCardinality""",
            (restriction, anything): "owl:hasSelf owl:hasValue", (restriction, d): "owl:onDataRange",
            (restriction, p): "owl:onProperty", (restriction, s): "owl:onProperties",
            (c, c): "owl:complementOf owl:disjointWith owl:equivalentClass rdfs:subClassOf",
            (c, s): "owl:disjointUnionOf owl:hasKey owl:intersectionOf owl:oneOf owl:unionOf",
            (p, p): """owl:equivalentProperty owl:inverseOf owl:propertyDisjointWith
             rdfs:subPropertyOf""",
            (p, s): "owl:propertyChainAxiom", (p, c): "rdfs:domain rdfs:range",
            (d, d): "owl:onDatatype owl:datatypeComplementOf", (d, s): "owl:withRestrictions",
            (negative, p): ASSERTION, (negative, anything): f"{SOURCE} {TARGET}",
            (negative, "rdfs:Literal"): VALUE, ("owl:AllDifferent", s): "owl:distinctMembers",
            (anything, s): "owl:members", (anything, "rdfs:Literal"): "rdfs:comment rdfs:label",
            (anything, c): TYPE, (s, anything): "rdf:first", (s, s): "rdf:rest"}
        rules = [(name, *ends) for ends, names in table.items() for name in names.split()]
        rules += [(name, anything, "rdfs:Literal") for name in self.members["owl:DatatypeProperty"]]
        rules += [(name, "owl:Ontology", "owl:Ontology")
                  for name in self.members["owl:OntologyProperty"]]
        for name, domain, range_ in rules:
            self.need(all(x in self.members[domain] and y in self.members[range_]
                          for x, y in self.pairs[name]), "Table 5.3", name)
        for name in WITHOUT_PAIRS:
            self.need(not self.pairs[name], "should have no pairs", name)

    def relations_of_classes(self) -> None:
        """Tables 5.4, 5.8 and 5.9."""
        # A set as an integer, with one bit for each element: much faster to compare.
        bits = {x: 1 << i for i, x in enumerate(self.sample.elements)}
        members = {c: sum(bits[x] for x in self.members[c]) for c in self.classes}
        everything = sum(bits.values())
        for (c, one), (d, other) in product(members.items(), repeat=2):
            self.iff("rdfs:subClassOf", c, d, not one & ~other)
            self.iff("owl:equivalentClass", c, d, one == other)
            self.iff("owl:disjointWith", c, d, not one & other)
            self.iff("owl:complementOf", c, d, one == everything ^ other)

    def is_subproperty(self, p, q) -> bool:
        # The sample has only some pairs of these three. No finite property holds all of them.
        if q not in INFINITE:
            return p not in (TOP, TOP_DATA, DIFFERENT) and self.pairs[p] <= self.pairs[q]
        return all(self.holds(q, x, y) for x, y in self.pairs[p])

    def share_no_pair(self, p, q) -> bool:
        if q not in INFINITE:
            return self.pairs[p].isdisjoint(self.pairs[q])
        return not any(self.holds(q, x, y) for x, y in self.pairs[p])

    def are_disjoint(self, p, q) -> bool:
        return self.share_no_pair(p, q) and self.share_no_pair(q, p)

    def relations_of_properties(self) -> None:
        """Tables 5.8, 5.9, 5.12 and 5.13."""
        for p, q in product(self.properties, repeat=2):
            below = self.is_subproperty(p, q)
            self.iff("rdfs:subPropertyOf", p, q, below)
            self.iff("owl:equivalentProperty", p, q, below and self.is_subproperty(q, p))
            self.iff("owl:propertyDisjointWith", p, q, self.are_disjoint(p, q))
            self.iff("owl:inverseOf", p, q, all(self.holds(q, y, x) for x, y in self.pairs[p])
                     and all(self.holds(p, y, x) for x, y in self.pairs[q]))
        for p in self.properties:
            subjects = {x for x, _ in self.pairs[p]}
            values = {y for _, y in self.pairs[p]}
            for c in self.classes:
                self.iff("rdfs:domain", p, c, subjects <= self.members[c])
                self.iff("rdfs:range", p, c, values <= self.members[c])
        for p in self.properties:
            pairs, after = self.pairs[p], {}
            for x, y in pairs:
                after.setdefault(x, set()).add(y)
            found = {
                "owl:FunctionalProperty": len({x for x, _ in pairs}) == len(pairs),
                "owl:InverseFunctionalProperty": len({y for _, y in pairs}) == len(pairs),
                "owl:ReflexiveProperty": all(self.holds(p, x, x) for x in self.sample.elements),
                "owl:IrreflexiveProperty": not any(
                    self.holds(p, x, x) for x in self.sample.elements),
                "owl:SymmetricProperty": all(self.holds(p, y, x) for x, y in pairs),
                "owl:AsymmetricProperty": not any(self.holds(p, y, x) for x, y in pairs),
                "owl:TransitiveProperty": all(
                    self.holds(p, x, z) for x, values in after.items()
                    for z in set().union(*(after.get(y, ()) for y in values)))}
            for kind, fits in found.items():
                self.iff(TYPE, p, kind, fits)

    def sequence(self, node, items) -> None:
        """Tables 5.4, 5.5, 5.9, 5.10, 5.11 and 5.14, for one list."""
        m, everything = self.members, self.sample.all
        of_classes, of_properties = (kind.issuperset(items)
                                     for kind in (self.classes, self.properties))
        extensions = [m[c] for c in items] if of_classes else []
        union, common = set().union(*extensions), everything.intersection(*extensions)
        classes_apart = of_classes and pairwise(items, lambda c, d: not m[c] & m[d])
        properties_apart = of_properties and pairwise(items, self.are_disjoint)
        one_of, one_key = set(items), self.key_test(items) if of_properties else None
        for c in self.classes:
            self.iff("owl:intersectionOf", c, node, of_classes and m[c] == common)
            self.iff("owl:unionOf", c, node, of_classes and m[c] == union)
            self.iff("owl:oneOf", c, node, m[c] == one_of)
            self.iff("owl:disjointUnionOf", c, node, classes_apart and m[c] == union)
            self.iff("owl:hasKey", c, node, one_key and one_key(m[c]))
        paths = self.chain(items) if of_properties else set()
        for p in self.properties:
            self.iff("owl:propertyChainAxiom", p, node, of_properties and all(
                self.holds(p, x, y) for x, y in paths))
        for kind, p, fits in (
                ("owl:AllDifferent", "owl:members", len(set(items)) == len(items)),
                ("owl:AllDifferent", "owl:distinctMembers", len(set(items)) == len(items)),
                ("owl:AllDisjointClasses", "owl:members", classes_apart),
                ("owl:AllDisjointProperties", "owl:members", properties_apart)):
            some = any((x, node) in self.pairs[p] for x in m[kind])
            self.need(some == bool(fits), "Table 5.10", kind, p, node)
        for kind in ("rdfs:Datatype", "rdfs:Literal"):
            self.need(not items or not m[kind].issuperset(items), "a list of data", node)

    def key_test(self, items):
        """Table 5.14: the test of whether these properties are a key for a class."""
        if not items:
            return lambda members: len(members) < 2
        found = [{} for _ in items]
        for q, values in zip(items, found):
            for x, y in self.pairs[q]:
                values.setdefault(x, set()).add(y)
        # All pairs of different things that share a value for every property, in any class.
        alike = [(x, y) for x, y in product(found[0], repeat=2) if x != y and all(
            values.get(x, set()) & values.get(y, set()) for values in found)]
        return lambda members: not any(x in members and y in members for x, y in alike)

    def chain(self, items) -> set:
        paths = {(x, x) for x in self.sample.elements}
        for q in items:
            paths = {(x, z) for x, y in paths for y2, z in self.pairs[q] if y == y2}
        return paths

    def restrictions(self) -> None:
        """Table 5.6, all lines but those with owl:onProperties."""
        for r, p in self.pairs["owl:onProperty"]:
            after = {}
            for x, y in self.pairs[p]:
                after.setdefault(x, set()).add(y)

            def parts(name):
                return [y for x, y in self.pairs[name] if x == r]

            def test(name, fits) -> None:
                self.count += 1
                good = {x for x in self.sample.elements if fits(x, after.get(x, set()))}
                self.need(self.members[r] == good, "Table 5.6", name, r)
            for c in parts("owl:someValuesFrom"):
                test("owl:someValuesFrom", lambda _, ys: ys & self.members[c])
            for c in parts("owl:allValuesFrom"):
                test("owl:allValuesFrom", lambda _, ys: ys <= self.members[c])
            for a in parts("owl:hasValue"):
                test("owl:hasValue", lambda _, ys: a in ys)
            for _ in parts("owl:hasSelf"):
                test("owl:hasSelf", lambda x, ys: x in ys)
            ranges = parts("owl:onDataRange")
            self.need(not ranges or p in self.members["owl:DatatypeProperty"], "Table 5.6", r)
            for name, bound in CARDINALITIES.items():
                compare = {"min": int.__ge__, "max": int.__le__, "exact": int.__eq__}[bound]
                kinds = parts("owl:onClass") + ranges if "ualified" in name else ["owl:Thing"]
                for (_, limit), c in product(parts(name), kinds):
                    test(name, lambda _, ys: compare(len(ys & self.members[c]), limit))

    def negative_assertions(self) -> None:
        """Table 5.15: each statement that is false has its negative property assertion."""
        for x, p, y in product(self.sample.about, self.properties, self.sample.about):
            w, is_false = ("w", x, p, y), not self.holds(p, x, y)
            found = self.holds(SOURCE, w, x) and self.holds(ASSERTION, w, p)
            self.need((found and self.holds(TARGET, w, y)) == is_false, "Table 5.15", w)
            data = p in self.members["owl:DatatypeProperty"] and y in self.members["rdfs:Literal"]
            self.need(self.holds(VALUE, w, y) == (data and is_false), "Table 5.15, data", w)


class Search:
    """Looks for elements that make all triples of a graph true at the same time."""

    def __init__(self, sample: Sample):
        self.sample = sample

    def find(self, triples, found=None) -> dict | None:
        """`triples` has elements, and blank nodes that start with "?"."""
        found = found or {}
        if not triples:
            return found
        terms = [tuple(found.get(term, term) for term in triple) for triple in triples]

        def cost(triple):
            return sum(map(self.is_open, triple)), triple[1] in INFINITE
        subject, p, value = triple = min(terms, key=cost)
        terms.remove(triple)
        if p not in self.sample.model.properties or not all(map(self.is_known, triple)):
            raise ValueError(f"the interpretation has no element for a name in {triple}")
        if not self.is_open(subject) and not self.is_open(value):
            return self.find(terms, found) if self.sample.holds(p, subject, value) else None
        for x, y in self.sample.pairs[p]:
            bound = {name: element for name, element in ((subject, x), (value, y))
                     if self.is_open(name)}
            if bound.get(subject, subject) == x and bound.get(value, value) == y:
                result = self.find(terms, found | bound)
                if result is not None:
                    return result
        if p in INFINITE and not (p == TYPE and not self.is_open(subject)):
            raise ValueError(f"the sample is too small to say that {triple} is false")
        return None

    @staticmethod
    def is_open(term) -> bool:
        return isinstance(term, str) and term.startswith("?")

    def is_known(self, term) -> bool:
        return self.is_open(term) or term in self.sample.all


@dataclass
class Result:
    """What the interpretation of one case shows."""

    case: str
    elements: int
    conditions: int
    errors: list[tuple]
    premise: bool
    conclusion: bool

    def is_good(self) -> bool:
        return not self.errors and self.premise and not self.conclusion

    def __str__(self) -> str:
        return (f"{'good' if self.is_good() else 'BAD '} {self.case}: premise {self.premise}, "
                f"conclusion {self.conclusion}, {self.elements} elements, {self.conditions} "
                f"if-and-only-if conditions, {len(self.errors)} errors")


def examine(case: str, model=None, more=(), change=None) -> Result:
    """Build and check one interpretation.

    The rest is for the tests: another model, more triples for the premise, and a function that
    changes the finished interpretation.
    """
    check = read_checks([case])[case]
    found = Interpretation(check.premise + list(more), model or MODELS[case])
    if change:
        change(found)
    sample = Sample(found)
    conditions = Conditions(sample)
    goal = found.elements([tuple(f"?{term[2:]}" if is_blank(term) else term for term in triple)
                           for triple in check.conclusion])
    search = Search(sample)
    return Result(case, len(sample.elements), conditions.count, conditions.errors,
                  all(search.find([triple]) is not None for triple in found.premise),
                  search.find(goal) is not None)


def examine_all(cases) -> list[Result]:
    """Each case in a process of its own, the largest first."""
    order = sorted(cases, key=lambda case: case != "WebOnt-description-logic-209")
    with ProcessPoolExecutor() as pool:
        return sorted(pool.map(examine, order), key=lambda result: result.case)


def main() -> int:
    results = examine_all(sys.argv[1:] or MODELS)
    for result in results:
        print(result)
        for error in result.errors[:25]:
            print("  ", *error)
    good = sum(result.is_good() for result in results)
    print(f"{good} of {len(results)} are good")
    return 0 if good == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
