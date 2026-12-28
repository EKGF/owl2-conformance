"""Prove that 115 conclusions of W3C cases do follow under the RDF-Based Semantics.

    python3 -I sources/w3c-owl2/evidence/proofs.py [case ...]

For each triple of a conclusion it assumes that the triple is false, applies rules, and looks for a
contradiction in every branch. Each rule is one line of a table of the specification, read from left
to right; its name says which table. For a blank node in a conclusion it looks for a thing that the
premise makes exist. No rule makes a class, a restriction or a list: only Table 5.6 and an assumption
bring in new individuals. "Not proved" says nothing, because the rules are not complete.
"""
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, permutations
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:  # `python3 -I` does not look here for modules.
    sys.path.insert(0, str(HERE))
from checks import Entailment, read_checks  # noqa: E402
from graph import instance, is_blank, is_literal  # noqa: E402
from interpretation import (  # noqa: E402
    ANNOTATION_PROPERTIES, CARDINALITIES, CLASS_ENDS, SAME, TYPE)

THING, NOTHING = "owl:Thing", "owl:Nothing"
EVERYTHING = (THING, "rdfs:Resource")
FUNCTIONAL, INVERSE_FUNCTIONAL, SYMMETRIC, TRANSITIVE = CHARACTERISTICS = [
    "owl:FunctionalProperty", "owl:InverseFunctionalProperty", "owl:SymmetricProperty",
    "owl:TransitiveProperty"]
PROPERTY_CLASSES = {*CHARACTERISTICS, "owl:ObjectProperty", "rdf:Property", "owl:DatatypeProperty",
                    "owl:AnnotationProperty"}
CLASSES_OF = CLASS_ENDS | {"owl:disjointUnionOf": "s", "owl:hasValue": "s", "owl:hasSelf": "s",
                           **dict.fromkeys(CARDINALITIES, "s")}
PROPERTIES_OF = {"rdfs:subPropertyOf": "so", "owl:equivalentProperty": "so", "owl:inverseOf": "so",
                 "rdfs:domain": "s", "rdfs:range": "s", "owl:propertyChainAxiom": "s",
                 "owl:onProperty": "o"}
PARTS = ("owl:someValuesFrom", "owl:allValuesFrom", "owl:hasValue", "owl:onClass",
         "owl:onDataRange", *CARDINALITIES)
# A triple with one of these is only proved if the premise states it: the rules cannot refute it.
NOT_REFUTABLE = ("owl:unionOf", "owl:intersectionOf", "owl:oneOf", "owl:hasKey",
                 "owl:propertyChainAxiom")
INTEGER = re.compile(r'"(-?\d+)"\^\^xsd:(?:integer|decimal|int|short|long|byte|unsigned[A-Z][a-z]*|'
                     r'nonNegativeInteger|nonPositiveInteger|positiveInteger|negativeInteger)')
BOUNDS = {"xsd:nonNegativeInteger": (0, None), "xsd:nonPositiveInteger": (None, 0),
          "xsd:short": (-2**15, 2**15 - 1), "xsd:byte": (-128, 127), "xsd:unsignedByte": (0, 255),
          "xsd:unsignedShort": (0, 2**16 - 1), "xsd:int": (-2**31, 2**31 - 1),
          "xsd:unsignedInt": (0, 2**32 - 1)}
BOOLEANS = ('"true"^^xsd:boolean', '"false"^^xsd:boolean')
MOST_NEW, MOST_BRANCHES = 60, 4000


def normal(term: str) -> str:
    """One way to write each integer."""
    found = INTEGER.fullmatch(term)
    return f'"{int(found[1])}"^^xsd:integer' if found else term


def number(term: str) -> int:
    return int(INTEGER.fullmatch(term)[1])


class Contradiction(Exception):
    """This branch cannot be: some statement would be true and false."""


class GaveUp(Exception):
    """The search became too large."""


class Branch:
    """What must be true and what must be false, in one branch of the search.

    `false` has (x, owl:sameAs, y) for things that differ. `used` has the names of the rules.
    """

    def __init__(self, triples, false=(), used=None, new=0):
        self.true = {tuple(map(normal, triple)) for triple in triples}
        self.false, self.used, self.new = set(false), set() if used is None else used, new
        self.changed = False
        self.sort()

    def copy(self) -> "Branch":
        return Branch(self.true, self.false, self.used, self.new)

    def sort(self) -> None:
        self.by_name = {}
        for x, p, y in self.true:
            self.by_name.setdefault(p, set()).add((x, y))

    # Statements.

    def refute(self, rule: str):
        self.used.add(rule)
        raise Contradiction(rule)

    def add(self, x, p, y, rule: str) -> None:
        if p == SAME:
            if x != y:
                self.merge(x, y, rule)
            return
        if (x, p, y) in self.false:
            self.refute(rule)
        if (x, p, y) in self.true or (p == TYPE and y in EVERYTHING):
            return
        if p == TYPE and y == NOTHING:
            self.used.add(rule)
            self.refute("5.2 Nothing")
        self.used.add(rule)
        self.true.add((x, p, y))
        self.by_name.setdefault(p, set()).add((x, y))
        self.changed = True

    def deny(self, x, p, y, rule: str) -> None:
        if ((x, p, y) in self.true or (p == SAME and x == y)
                or (p == TYPE and y in EVERYTHING)):
            self.refute(rule)
        if (x, p, y) in self.false or (p == TYPE and y == NOTHING):
            return
        self.used.add(rule)
        self.false.add((x, p, y))
        if p == SAME:
            self.false.add((y, p, x))
        self.changed = True

    def merge(self, x, y, rule: str) -> None:
        """The two terms denote one thing: write one of them everywhere."""
        if self.differ(x, y):
            self.refute(f"{rule}, two values" if is_literal(x) and is_literal(y) else rule)
        if is_literal(x) or (is_blank(y) and not is_blank(x)):
            x, y = y, x
        self.used.add(rule)
        self.true, self.false = ({tuple(y if term == x else term for term in triple)
                                  for triple in triples} for triples in (self.true, self.false))
        self.sort()
        self.changed = True
        if self.true & self.false or any(p == SAME and a == b for a, p, b in self.false):
            self.refute(rule)

    # Questions.

    def differ(self, x, y) -> bool:
        return x != y and ((is_literal(x) and is_literal(y)) or (x, SAME, y) in self.false)

    def is_in(self, x, c) -> bool:
        return c in EVERYTHING or (x, TYPE, c) in self.true

    def is_not_in(self, x, c) -> bool:
        return c == NOTHING or (x, TYPE, c) in self.false

    def pairs(self, p) -> list[tuple]:
        return sorted(self.by_name.get(p, ()))

    def values(self, x, p) -> list:
        return [y for z, y in self.pairs(p) if z == x]

    def members(self, c) -> list:
        return [x for x, y in self.pairs(TYPE) if y == c]

    def things(self) -> list:
        return sorted({term for x, _, y in self.true | self.false for term in (x, y)})

    def items(self, node) -> list:
        items = []
        while node != "rdf:nil":
            items += self.values(node, "rdf:first")
            node, = self.values(node, "rdf:rest")
        return items

    def has_different(self, values, count: int) -> bool:
        """Whether so many of the values are known to differ from each other."""
        return count <= 0 or any(all(self.differ(x, y) for x, y in combinations(some, 2))
                                 for some in combinations(sorted(set(values)), count))

    # Rules without a choice.

    def step(self) -> bool:
        """Apply all rules once. True when something is new."""
        self.changed = False
        self.sorted_types()
        for rules in (self.class_rules, self.sequence_rules, self.property_rules,
                      self.characteristic_rules, self.key_rules, self.datatype_rules):
            rules()
            if self.changed:
                return True
        for node, p in self.pairs("owl:onProperty"):
            self.restriction_rules(node, p)
        return self.changed

    def sorted_types(self) -> None:
        self.inside, self.outside = {}, {}
        for triples, found in ((self.true, self.inside), (self.false, self.outside)):
            for x, p, c in sorted(triples):
                if p == TYPE:
                    found.setdefault(c, []).append(x)

    def is_below(self, c, d, rule: str) -> None:
        """Each member of c is one of d."""
        for x in self.inside.get(c, ()):
            self.add(x, TYPE, d, rule)
        for x in self.outside.get(d, ()):
            self.deny(x, TYPE, c, rule)

    def are_apart(self, c, d, rule: str) -> None:
        for one, other in ((c, d), (d, c)):
            for x in self.inside.get(one, ()):
                self.deny(x, TYPE, other, rule)

    def class_rules(self) -> None:
        for c, d in self.pairs(SAME):
            if c != d:
                return self.merge(c, d, "5.9 sameAs")
        for x, y in self.pairs("owl:differentFrom"):
            self.deny(x, SAME, y, "5.9 differentFrom")
        for c, d in self.pairs("rdfs:subClassOf"):
            self.is_below(c, d, "5.8 subClassOf")
        for c, d in self.pairs("owl:equivalentClass"):
            self.is_below(c, d, "5.9 equivalentClass")
            self.is_below(d, c, "5.9 equivalentClass")
        for c, d in self.pairs("owl:disjointWith"):
            self.are_apart(c, d, "5.9 disjointWith")
        for c, d in self.pairs("owl:complementOf"):
            self.are_apart(c, d, "5.4 complementOf")
            for one, other in ((c, d), (d, c)):
                for x in self.outside.get(one, ()):
                    self.add(x, TYPE, other, "5.4 complementOf")
        return None

    def sequence_rules(self) -> None:
        for c, node in self.pairs("owl:oneOf"):
            for x in self.items(node):
                self.add(x, TYPE, c, "5.5 oneOf")
        for c, node in self.pairs("owl:intersectionOf"):
            self.intersection(c, self.items(node))
        for p, rule in (("owl:unionOf", "5.4 unionOf"),
                        ("owl:disjointUnionOf", "5.9 disjointUnionOf")):
            for c, node in self.pairs(p):
                self.union(c, self.items(node), rule)
                if p == "owl:disjointUnionOf":
                    for d, e in permutations(self.items(node), 2):
                        self.are_apart(d, e, rule)
        for p in ("owl:members", "owl:distinctMembers"):
            for x, node in self.pairs(p):
                for y, z in combinations(self.items(node), 2):
                    if self.is_in(x, "owl:AllDifferent"):
                        self.deny(y, SAME, z, "5.10 AllDifferent")
                    if self.is_in(x, "owl:AllDisjointClasses"):
                        self.are_apart(y, z, "5.10 AllDisjointClasses")
                    if self.is_in(x, "owl:AllDisjointProperties"):
                        self.disjoint_properties(y, z, "5.10 AllDisjointProperties")

    def intersection(self, c, parts: list) -> None:
        rule = "5.4 intersectionOf"
        for d in parts:
            self.is_below(c, d, rule)
        for x in {x for d in parts for x in self.inside.get(d, ())} | {*self.outside.get(c, ())}:
            left = [d for d in parts if not self.is_in(x, d)]
            if not left:
                self.add(x, TYPE, c, rule)
            elif len(left) == 1 and self.is_not_in(x, c):
                self.deny(x, TYPE, left[0], rule)

    def union(self, c, parts: list, rule: str) -> None:
        for d in parts:
            self.is_below(d, c, rule)
        for x in {x for d in parts for x in self.outside.get(d, ())} | {*self.inside.get(c, ())}:
            left = [d for d in parts if not self.is_not_in(x, d)]
            if not left:
                self.deny(x, TYPE, c, rule)
            elif len(left) == 1 and self.is_in(x, c):
                self.add(x, TYPE, left[0], rule)

    def disjoint_properties(self, p, q, rule: str) -> None:
        if set(self.pairs(p)) & set(self.pairs(q)):
            self.refute(rule)

    def property_rules(self) -> None:
        for p, q in self.pairs("owl:propertyDisjointWith"):
            self.disjoint_properties(p, q, "5.9 propertyDisjointWith")
        for p, q in self.pairs("rdfs:subPropertyOf"):
            for x, y in self.pairs(p):
                self.add(x, q, y, "5.8 subPropertyOf")
        for p, q in self.pairs("owl:equivalentProperty"):
            for one, other in ((p, q), (q, p)):
                for x, y in self.pairs(one):
                    self.add(x, other, y, "5.9 equivalentProperty")
        for p, q in self.pairs("owl:inverseOf"):
            for one, other in ((p, q), (q, p)):
                for x, y in self.pairs(one):
                    self.add(y, other, x, "5.12 inverseOf")
        for p, c in self.pairs("rdfs:domain"):
            for x, _ in self.pairs(p):
                self.add(x, TYPE, c, "5.8 domain")
        for p, c in self.pairs("rdfs:range"):
            for _, y in self.pairs(p):
                self.add(y, TYPE, c, "5.8 range")
        for p, node in self.pairs("owl:propertyChainAxiom"):
            first, *others = self.items(node)
            paths = set(self.pairs(first))
            for q in others:
                paths = {(x, z) for x, y in paths for y2, z in self.pairs(q) if y == y2}
            for x, y in sorted(paths):
                self.add(x, p, y, "5.11 propertyChainAxiom")

    def characteristic_rules(self) -> None:
        for p in self.members("owl:ReflexiveProperty"):
            for x in self.things():
                self.add(x, p, x, "5.13 Reflexive")
        for p in self.members(SYMMETRIC):
            for x, y in self.pairs(p):
                self.add(y, p, x, "5.13 Symmetric")
        for p in self.members(TRANSITIVE):
            for x, y in self.pairs(p):
                for z in self.values(y, p):
                    self.add(x, p, z, "5.13 Transitive")
        for kind, end, rule in ((FUNCTIONAL, 0, "5.13 Functional"),
                                (INVERSE_FUNCTIONAL, 1, "5.13 InverseFunctional")):
            for p in self.members(kind):
                known = {}
                for pair in self.pairs(p):
                    other = known.setdefault(pair[end], pair[1 - end])
                    if other != pair[1 - end]:
                        return self.merge(other, pair[1 - end], rule)
        return None

    def key_rules(self) -> None:
        for c, node in self.pairs("owl:hasKey"):
            inside = [x for x in self.things() if self.is_in(x, c)]
            for x, y in combinations(inside, 2):
                if all({*self.values(x, p)} & {*self.values(y, p)} for p in self.items(node)):
                    return self.merge(x, y, "5.14 hasKey")
        return None

    def datatype_rules(self) -> None:
        """The value spaces of XML Schema: two booleans, and integers between bounds."""
        for x in self.members("xsd:boolean"):
            if x not in BOOLEANS and all(self.differ(x, value) for value in BOOLEANS):
                self.refute("datatype boolean: two values")
        for x in sorted({x for d in BOUNDS for x in self.members(d)}):
            bounds = [BOUNDS[d] for d in BOUNDS if self.is_in(x, d)]
            low = max((low for low, _ in bounds if low is not None), default=None)
            high = min((high for _, high in bounds if high is not None), default=None)
            if is_literal(x):
                value = number(x)
                if (low is not None and value < low) or (high is not None and value > high):
                    self.refute("datatypes: value spaces")
                continue
            for d, (least, most) in BOUNDS.items():
                if (self.is_not_in(x, d) and (least is None or (low is not None and low >= least))
                        and (most is None or (high is not None and high <= most))):
                    self.refute("datatypes: value spaces")
            if low is not None and high is not None and low >= high:
                if low > high:
                    self.refute("datatypes: value spaces")
                return self.merge(x, f'"{low}"^^xsd:integer', "datatypes: one value left")
        return None

    # Table 5.6.

    def counted(self, node) -> str:
        """The class or datatype whose members a number restriction counts."""
        return (self.values(node, "owl:onClass") + self.values(node, "owl:onDataRange")
                + [THING])[0]

    def limits(self, node):
        """The number restrictions of the node: name, kind of bound, number."""
        for name, bound in CARDINALITIES.items():
            for value in self.values(node, name):
                yield name, bound, number(value)

    def restriction_rules(self, node, p) -> None:
        pairs = self.pairs(p)
        inside, outside = self.members(node), self.outside.get(node, ())
        rule = "5.6 someValuesFrom"
        for c in self.values(node, "owl:someValuesFrom"):
            for x, y in pairs:
                if self.is_in(y, c):
                    self.add(x, TYPE, node, rule)
                elif self.is_not_in(x, node):
                    self.deny(y, TYPE, c, rule)
        rule = "5.6 allValuesFrom"
        for c in self.values(node, "owl:allValuesFrom"):
            for x, y in pairs:
                if self.is_in(x, node):
                    self.add(y, TYPE, c, rule)
                elif self.is_not_in(y, c):
                    self.deny(x, TYPE, node, rule)
        for name in ("owl:hasValue", "owl:hasSelf"):
            for a in self.values(node, name):
                rule = f"5.6 {name[4:]}"
                for x in inside:
                    self.add(x, p, a if name == "owl:hasValue" else x, rule)
                for x, y in pairs:
                    if y == (a if name == "owl:hasValue" else x):
                        self.add(x, TYPE, node, rule)
        c = self.counted(node)
        for name, bound, limit in self.limits(node):
            for x in sorted({x for x, _ in pairs}):
                good = [y for z, y in pairs if z == x and self.is_in(y, c)]
                if self.has_different(good, limit + (bound != "min")):
                    (self.add if bound == "min" else self.deny)(x, TYPE, node, f"5.6 {name[4:]}")
        parts = self.parts(node)
        for other, q in self.pairs("owl:onProperty"):
            if parts and other != node and q == p and self.parts(other) == parts:
                for x in inside:
                    self.add(x, TYPE, other, "5.6 equal parts")
                for x in outside:
                    self.deny(x, TYPE, other, "5.6 equal parts")
        if any(self.limits(node)):
            for x in sorted({*inside, *outside}):
                self.compare_limits(x, p)

    def parts(self, node) -> set:
        """What the restriction says. Two with the same parts have the same members."""
        return {(name, y) for name in PARTS for y in self.values(node, name)}

    def compare_limits(self, x, p) -> None:
        """Number restrictions that contradict or imply each other for x, whatever its values."""
        known = [(node, bound, limit) for node, q in self.pairs("owl:onProperty") if p == q
                 for name, bound, limit in self.limits(node) if "ualified" not in name]
        low, high, rule = 0, float("inf"), "5.6 numbers"
        for node, bound, limit in known:
            if self.is_in(x, node):
                low = max(low, limit) if bound != "max" else low
                high = min(high, limit) if bound != "min" else high
            elif self.is_not_in(x, node):
                if bound == "max" or (bound == "exact" and limit == 0):
                    low = max(low, limit + 1)
                elif bound == "min":
                    high = min(high, limit - 1)
        if low > high:
            self.refute(rule)
        for node, bound, limit in known:
            fits = {"min": low >= limit, "max": high <= limit, "exact": low == high == limit}
            fails = {"min": high < limit, "max": low > limit, "exact": not low <= limit <= high}
            if fits[bound]:
                self.add(x, TYPE, node, rule)
            elif fails[bound]:
                self.deny(x, TYPE, node, rule)

    # Rules with a choice, or with a new individual.

    def fresh(self) -> str:
        self.new += 1
        if self.new > MOST_NEW:
            raise GaveUp
        return f"_:new{self.new}"

    def choices(self) -> list[list] | None:
        """What to try next: alternatives, each a list of (is it true, triple, rule)."""
        for x in self.members("xsd:boolean"):
            if x not in BOOLEANS:
                rule = "datatype boolean: two values"
                return [[(True, (x, SAME, value), rule)] for value in BOOLEANS]
        for c, node in self.pairs("owl:oneOf"):
            items = self.items(node)
            for x in self.members(c):
                if x not in items:
                    return [[(True, (x, SAME, a), "5.5 oneOf")] for a in items
                            if not self.differ(a, x)]
        for node, p in self.pairs("owl:onProperty"):
            for x in self.things():
                if (x, TYPE, node) in self.true or (x, TYPE, node) in self.false:
                    found = self.values_to_find(node, p, x)
                    if found is not None:
                        return found
        for name, rule in (("owl:unionOf", "5.4 unionOf"),
                           ("owl:disjointUnionOf", "5.9 disjointUnionOf")):
            for c, node in self.pairs(name):
                parts = self.items(node)
                for x in self.members(c):
                    if not any(self.is_in(x, d) for d in parts):
                        return [[(True, (x, TYPE, d), rule)] for d in parts]
        for c, node in self.pairs("owl:intersectionOf"):
            parts = self.items(node)
            for x in sorted(x for x, p, d in self.false if (p, d) == (TYPE, c)):
                if not any(self.is_not_in(x, d) for d in parts):
                    return [[(False, (x, TYPE, d), "5.4 intersectionOf")] for d in parts]
        return None

    def values_to_find(self, node, p, x) -> list[list] | None:
        """The values that Table 5.6 demands of x, or the values that must be the same."""
        inside, values = self.is_in(x, node), self.values(x, p)
        for name, wanted, known in (("owl:someValuesFrom", True, self.is_in),
                                    ("owl:allValuesFrom", False, self.is_not_in)):
            for c in self.values(node, name):
                if inside == wanted and not any(known(y, c) for y in values):
                    y, rule = self.fresh(), f"5.6 {name[4:]}"
                    return [[(True, (x, p, y), rule), (wanted, (y, TYPE, c), rule)]]
        c = self.counted(node)
        good = [y for y in values if self.is_in(y, c)]
        for name, bound, limit in self.limits(node):
            rule = f"5.6 {name[4:]}"
            least = limit if inside and bound != "max" else (
                limit + 1 if not inside and bound == "max" else 0)
            if not self.has_different(good, least):
                new = [self.fresh() for _ in range(least)]
                return [[(True, (x, p, y), rule) for y in new]
                        + [(True, (y, TYPE, c), rule) for y in new]
                        + [(False, (y, SAME, z), rule) for y, z in combinations(new, 2)]]
            most = limit if inside and bound != "min" else (
                limit - 1 if not inside and bound == "min" else None)
            if most is not None and len(good) > most:
                return [[(True, (y, SAME, z), rule)] for y, z in combinations(good, 2)
                        if not self.differ(y, z)]
        return None

    def assume(self, statements: list) -> None:
        for is_true, triple, rule in statements:
            (self.add if is_true else self.deny)(*triple, rule)

    def is_refuted(self) -> bool:
        """Whether every way to go on ends in a contradiction."""
        todo, count = [self], 0
        while todo:
            branch, count = todo.pop(), count + 1
            if count > MOST_BRANCHES:
                raise GaveUp
            try:
                while branch.step():
                    pass
            except Contradiction:
                continue
            alternatives = branch.choices()
            if alternatives is None:
                return False
            for statements in reversed(alternatives):
                other = branch.copy()
                try:
                    other.assume(statements)
                except Contradiction:
                    continue
                todo.append(other)
        return True


def kinds(premise: Branch) -> tuple[set, set]:
    """The terms that must be classes, and those that must be properties (Tables 5.2 and 5.3)."""
    classes, properties = {THING, NOTHING, *BOUNDS}, {*ANNOTATION_PROPERTIES}
    for x, p, y in premise.true:
        properties.add(p)
        for ends, found in ((CLASSES_OF, classes), (PROPERTIES_OF, properties)):
            found |= {term for end, term in (("s", x), ("o", y)) if end in ends.get(p, "")}
        if p == TYPE and y in ("owl:Class", "owl:Restriction", "rdfs:Class"):
            classes.add(x)
        if p == TYPE and y in PROPERTY_CLASSES:
            properties.add(x)
        if p in ("owl:intersectionOf", "owl:unionOf", "owl:disjointUnionOf"):
            classes |= {*premise.items(y)}
        if p in ("owl:hasKey", "owl:propertyChainAxiom"):
            properties |= {*premise.items(y)}
    return classes, properties


def ways_to_be_false(s, p, o) -> list[list]:
    """If the triple is false, one of these holds. This needs s and o to be of the right kind."""
    x, y, z = "_:x", "_:y", "_:z"

    def is_in(term, c):
        return True, (term, TYPE, c), "assumed"

    def is_not_in(term, c):
        return False, (term, TYPE, c), "assumed"

    def pair(first, q, second, is_true=True):
        return is_true, (first, q, second), "assumed"
    match p, o:
        case "rdfs:subClassOf", _:
            return [[is_in(x, s), is_not_in(x, o)]]
        case "owl:equivalentClass", _:
            return [[is_in(x, s), is_not_in(x, o)], [is_in(x, o), is_not_in(x, s)]]
        case "owl:disjointWith", _:
            return [[is_in(x, s), is_in(x, o)]]
        case "owl:complementOf", _:
            return [[is_in(x, s), is_in(x, o)], [is_not_in(x, s), is_not_in(x, o)]]
        case "rdfs:subPropertyOf", _:
            return [[pair(x, s, y), pair(x, o, y, False)]]
        case "owl:equivalentProperty", _:
            return [[pair(x, s, y), pair(x, o, y, False)], [pair(x, o, y), pair(x, s, y, False)]]
        case "rdfs:domain", _:
            return [[pair(x, s, y), is_not_in(x, o)]]
        case "rdfs:range", _:
            return [[pair(x, s, y), is_not_in(y, o)]]
        case "owl:differentFrom", _:
            return [[pair(s, SAME, o)]]
        case "rdf:type", "owl:SymmetricProperty":
            return [[pair(x, s, y), pair(y, s, x, False)]]
        case "rdf:type", "owl:TransitiveProperty":
            return [[pair(x, s, y), pair(y, s, z), pair(x, s, z, False)]]
    return [[pair(s, p, o, False)]]


def prove(premise: list, triple: tuple) -> set[str] | None:
    """The rules in a proof of a triple without blank nodes, or None."""
    start = Branch(premise)
    s, p, o = triple = tuple(map(normal, triple))
    if triple in start.true:
        return set()
    classes, properties = kinds(start)
    if p == TYPE:
        for known, names, rule in (
                (classes, ("owl:Class", "rdfs:Class"), "5.2 and 5.3 kind"),
                (properties, ("owl:ObjectProperty", "rdf:Property"), "5.2 and 5.3 kind"),
                (ANNOTATION_PROPERTIES, ("owl:AnnotationProperty",), "5.3 kind"),
                (("xsd:integer", "xsd:string"), ("rdfs:Datatype",), "5.2 datatypes"),
                ((s,), (THING,), "5.2 Thing"), ((), ("owl:Ontology",), "")):
            if o in names:
                return {rule} if s in known else None
        if o in CHARACTERISTICS and s not in properties:
            return None
    for ends, known in ((CLASSES_OF, classes), (PROPERTIES_OF, properties)):
        if p != TYPE and any(end in ends.get(p, "") and term not in known
                             for end, term in (("s", s), ("o", o))):
            return None
    if p in NOT_REFUTABLE:
        return None
    used = set()
    for statements in ways_to_be_false(s, p, o):
        branch = Branch(start.true, used=used)
        try:
            branch.assume(statements)
            if not branch.is_refuted():
                return None
        except Contradiction:
            continue
        except GaveUp:
            return None
    return used - {"assumed"}


def find(premise: list, part: list) -> set[str] | None:
    """The rules that make things exist for the blank nodes of this part, or None."""
    branch = Branch(premise)
    for _ in range(3):
        while branch.step():
            pass
        things = {(x, TYPE, THING) for x in branch.things()}
        if instance(part, branch.true | things) is not None:
            return branch.used | {"5.2 Thing"}
        alternatives = branch.choices()
        if alternatives is None or len(alternatives) != 1:
            return None
        branch.assume(alternatives[0])
    return None


def rules_for(check: Entailment) -> set[str] | None:
    """The rules in a proof of the whole conclusion, or None if it was not proved."""
    used = set()
    for part in check.new_parts():
        blank = any(is_blank(term) for triple in part for term in triple)
        found = find(check.premise, part) if blank else prove(check.premise, part[0])
        if found is None:
            return None
        used |= found
    return used


def prove_all(checks: dict[str, Entailment]) -> dict[str, set[str] | None]:
    with ProcessPoolExecutor() as pool:
        return dict(zip(checks, pool.map(rules_for, checks.values(), chunksize=4)))


def main() -> int:
    results = prove_all(read_checks(sys.argv[1:] or None))
    for case, rules in results.items():
        # Without a rule: each thing is itself, and is in owl:Thing.
        print(f"{case}: " + ("not proved" if rules is None
                             else f"follows by {', '.join(sorted(rules))}" if rules
                             else "follows at once"))
    print(f"{sum(rules is not None for rules in results.values())} of {len(results)} are proved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
