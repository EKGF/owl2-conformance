"""Show that seven conclusions of W3C cases do not follow under the RDF-Based Semantics of OWL 2.

    python3 -I sources/w3c-owl2/evidence/countermodel.py

It reads the seven cases from suites/w3c-owl2 and builds the interpretation of interpretation.py.
Then it tests the conditions of the specification by brute force on a finite sample, with code of its
own that reads only which pairs a property has. Last, it looks for the premises (all must be true) and
the conclusions (all must be false). It ends with 0 if everything is as README.md says. About 5 seconds.
"""
from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))  # `python3 -I` does not look here for modules.
from graph import Graph  # noqa: E402
from interpretation import (  # noqa: E402
    ABOUT_W, ANNOTATION_PROPERTIES, ASSERTION, CHARACTERISTICS, CLASSES, DATATYPES, DIFFERENT,
    FACETS, INFINITE, ONTOLOGY_PROPERTIES, REGIONS, SAME, SOURCE, TARGET, TOP, TOP_DATA, TYPE,
    VALUE, VALUES, Interpretation, pairwise)

SUITE = HERE.parents[2] / "suites/w3c-owl2"
CASES = ("DisjointClasses-001", "DisjointClasses-003", "New-Feature-ObjectQCR-002",
         "New-Feature-DisjointObjectProperties-002", "New-Feature-DisjointDataProperties-002",
         "WebOnt-I5.26-010", "WebOnt-I5.5-005")

# Of the properties without pairs, those that a restriction or datatype of its kind would need.
WITHOUT_PAIRS = """owl:someValuesFrom owl:allValuesFrom owl:hasValue owl:hasSelf owl:minCardinality
 owl:maxCardinality owl:cardinality owl:minQualifiedCardinality owl:qualifiedCardinality
 owl:onDataRange owl:onProperties owl:onDatatype owl:withRestrictions owl:datatypeComplementOf
 owl:bottomDataProperty owl:bottomObjectProperty""".split()


class Sample:
    """A finite part of the universe, with the pairs that each property has in it."""

    def __init__(self, model: Interpretation):
        self.model, self.holds = model, model.holds
        base = sorted(model.named) + sorted(VALUES, key=str)
        self.chosen = ["Stewie", "gina", "owl:Thing", "rdfs:Class", "rdf:first", "hasName", "hasZip",
                       SAME, ("lit", 1), ("lit", "Peter Griffin")]
        often = ("rdf:first", "hasName", "owl:bottomDataProperty", TYPE)
        terms = [("w", a, q, b) for a in self.chosen for q in sorted(model.properties)
                 for b in self.chosen]
        terms = [w for i, w in enumerate(terms) if i % 23 == 0 or w[2] in often]
        nested = [("w", terms[i], q, y) for i, q, y in
                  product((0, 5, 40), ("rdf:first", TYPE), ("Stewie", terms[5], ("lit", 1)))]
        self.elements = base + terms + nested
        self.all = set(self.elements)
        self.about = self.chosen + terms[:3]
        few = [x for x in base if x in self.chosen or str(x).startswith("_:")]
        few += terms[::9] + nested[:4]
        square = set(product(few, few))
        self.pairs = {p: set(pairs) for p, pairs in model.pairs.items()}
        self.pairs[TYPE] = {(x, c) for c in model.classes for x in self.elements
                            if self.holds(TYPE, x, c)}
        self.pairs[SAME] = {(x, x) for x in self.elements}
        self.pairs[TOP] = square
        self.pairs[DIFFERENT] = {(x, y) for x, y in square if x != y}
        self.pairs[TOP_DATA] = {(x, y) for x, y in square if y in VALUES}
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
        self.restriction()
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
        self.need(not m["owl:Nothing"] and m["rdfs:Literal"] == set(VALUES), "owl:Nothing, LV")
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
        for c, d in product(self.classes, repeat=2):
            one, other = self.members[c], self.members[d]
            self.iff("rdfs:subClassOf", c, d, one <= other)
            self.iff("owl:equivalentClass", c, d, one == other)
            self.iff("owl:disjointWith", c, d, not one & other)
            self.iff("owl:complementOf", c, d, one == self.sample.all - other)

    def is_subproperty(self, p, q) -> bool:
        # The sample has only some pairs of these three. No finite property holds all of them.
        if p in (TOP, TOP_DATA, DIFFERENT) and q not in INFINITE:
            return False
        return all(self.holds(q, x, y) for x, y in self.pairs[p])

    def are_disjoint(self, p, q) -> bool:
        return not (any(self.holds(q, x, y) for x, y in self.pairs[p])
                    or any(self.holds(p, x, y) for x, y in self.pairs[q]))

    def relations_of_properties(self) -> None:
        """Tables 5.8, 5.9, 5.12 and 5.13."""
        for p, q in product(self.properties, repeat=2):
            below = self.is_subproperty(p, q)
            self.iff("rdfs:subPropertyOf", p, q, below)
            self.iff("owl:equivalentProperty", p, q, below and self.is_subproperty(q, p))
            self.iff("owl:propertyDisjointWith", p, q, self.are_disjoint(p, q))
            self.iff("owl:inverseOf", p, q, all(self.holds(q, y, x) for x, y in self.pairs[p])
                     and all(self.holds(p, y, x) for x, y in self.pairs[q]))
        for p, c in product(self.properties, self.classes):
            self.iff("rdfs:domain", p, c, all(self.holds(TYPE, x, c) for x, _ in self.pairs[p]))
            self.iff("rdfs:range", p, c, all(self.holds(TYPE, y, c) for _, y in self.pairs[p]))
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
                    self.holds(p, x, z) for x, y in pairs for z in after.get(y, ()))}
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
        for c in self.classes:
            self.iff("owl:intersectionOf", c, node, of_classes and m[c] == common)
            self.iff("owl:unionOf", c, node, of_classes and m[c] == union)
            self.iff("owl:oneOf", c, node, m[c] == set(items))
            self.iff("owl:disjointUnionOf", c, node, classes_apart and m[c] == union)
            self.iff("owl:hasKey", c, node, of_properties and self.is_key(c, items))
        for p in self.properties:
            self.iff("owl:propertyChainAxiom", p, node, of_properties and all(
                self.holds(p, x, y) for x, y in self.chain(items)))
        for kind, p, fits in (
                ("owl:AllDifferent", "owl:members", len(set(items)) == len(items)),
                ("owl:AllDifferent", "owl:distinctMembers", len(set(items)) == len(items)),
                ("owl:AllDisjointClasses", "owl:members", classes_apart),
                ("owl:AllDisjointProperties", "owl:members", properties_apart)):
            some = any((x, node) in self.pairs[p] for x in m[kind])
            self.need(some == bool(fits), "Table 5.10", kind, p, node)
        for kind in ("rdfs:Datatype", "rdfs:Literal"):
            self.need(not items or not m[kind].issuperset(items), "a list of data", node)

    def is_key(self, c, items) -> bool:
        members = self.members[c]
        if not items:
            return len(members) < 2
        values = [{x: {v for u, v in self.pairs[q] if u == x} for x, _ in self.pairs[q]
                   if x in members} for q in items]
        return not any(x != y and all(found.get(x, set()) & found.get(y, set())
                                      for found in values)
                       for x in values[0] for y in values[0])

    def chain(self, items) -> set:
        paths = {(x, x) for x in self.sample.elements}
        for q in items:
            paths = {(x, z) for x, y in paths for y2, z in self.pairs[q] if y == y2}
        return paths

    def restriction(self) -> None:
        """Table 5.6. One restriction occurs: at most 1 value of fatherOf that is a Woman."""
        for r, limit in self.pairs["owl:maxQualifiedCardinality"]:
            for (r2, p), (r3, c) in product(self.pairs["owl:onProperty"], self.pairs["owl:onClass"]):
                if r == r2 == r3:
                    good = {x for x in self.sample.elements if len(
                        {y for x2, y in self.pairs[p] if x2 == x and y in self.members[c]}
                    ) <= limit[1]}
                    self.need(self.members[r] == good, "Table 5.6", r)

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
        found = found or {}
        if not triples:
            return found
        terms = [tuple(found.get(term, term) for term in triple) for triple in triples]

        def cost(triple):
            return sum(map(self.is_blank, triple)), triple[1] in INFINITE
        subject, p, value = triple = min(terms, key=cost)
        terms.remove(triple)
        if p not in self.sample.model.properties or not all(map(self.is_known, triple)):
            raise ValueError(f"the interpretation has no element for a name in {triple}")
        if not self.is_blank(subject) and not self.is_blank(value):
            return self.find(terms, found) if self.sample.holds(p, subject, value) else None
        for x, y in self.sample.pairs[p]:
            bound = {name: element for name, element in ((subject, x), (value, y))
                     if self.is_blank(name)}
            if bound.get(subject, subject) == x and bound.get(value, value) == y:
                result = self.find(terms, found | bound)
                if result is not None:
                    return result
        if p in INFINITE:
            raise ValueError(f"the sample is too small to say that {triple} is false")
        return None

    @staticmethod
    def is_blank(term) -> bool:
        return isinstance(term, str) and term.startswith("?")

    def is_known(self, term) -> bool:
        return term in VALUES or self.is_blank(term) or term in self.sample.all


def answers(sample: Sample) -> dict[str, tuple[bool, bool]]:
    """For each case: whether its premise is true, and whether its conclusion is."""
    search = Search(sample)
    return {case: tuple(
        search.find(Graph(SUITE / "cases" / case / f"{role}.rdf").triples) is not None
        for role in ("premise", "conclusion")) for case in CASES}


def main() -> int:
    sample = Sample(Interpretation())
    conditions = Conditions(sample)
    print(f"{len(sample.elements)} elements, {conditions.count} if-and-only-if conditions, "
          f"{len(conditions.errors)} errors")
    for error in conditions.errors[:25]:
        print("  ", *error)
    found = answers(sample)
    for case, (premise, conclusion) in found.items():
        print(f"{case}: premise {premise}, conclusion {conclusion}")
    return 1 if conditions.errors or set(found.values()) != {(True, False)} else 0


if __name__ == "__main__":
    sys.exit(main())
