"""Builds one OWL 2 RDF-Based interpretation from the premise of a case and a small model.

README.md in this folder explains it in words, models.py has the models, and countermodel.py checks
the result. The names IR, LV, IP, IC, IEXT and ICEXT are those of the specification:
https://www.w3.org/TR/owl2-rdf-based-semantics/

The universe is infinite: IR = B + LV + W.
  B   Finite: one element for each term of the vocabulary (all rdf:_n share one), for each name and
      blank node of the premise and the model, and a few spare things.
  LV  The value spaces of the 33 datatypes, and nothing else.
  W   A term w(a, p, b) for all a and b in IR and p in IP. If (a, b) is not in IEXT(p), then the term is
      the negative property assertion that Table 5.15 demands. Otherwise it is an ordinary thing.

A class extension is a finite set of tokens. The token of an element of B is the element itself, ("LV",
region) stands for a part of the data values, and "W" for all terms w(a, p, b).
"""
from dataclasses import dataclass, field
import re

W_TOKEN = "W"

CLASSES = """rdfs:Resource rdfs:Class rdfs:Literal rdfs:Datatype rdfs:Container
 rdfs:ContainerMembershipProperty rdf:Property rdf:List rdf:Statement rdf:Seq rdf:Bag rdf:Alt
 owl:AllDifferent owl:AllDisjointClasses owl:AllDisjointProperties owl:Annotation
 owl:AnnotationProperty owl:AsymmetricProperty owl:Axiom owl:Class owl:DataRange
 owl:DatatypeProperty owl:DeprecatedClass owl:DeprecatedProperty owl:FunctionalProperty
 owl:InverseFunctionalProperty owl:IrreflexiveProperty owl:NamedIndividual
 owl:NegativePropertyAssertion owl:Nothing owl:ObjectProperty owl:Ontology owl:OntologyProperty
 owl:ReflexiveProperty owl:Restriction owl:SymmetricProperty owl:Thing
 owl:TransitiveProperty""".split()
FACETS = """rdf:langRange xsd:length xsd:maxExclusive xsd:maxInclusive xsd:maxLength
 xsd:minExclusive xsd:minInclusive xsd:minLength xsd:pattern""".split()
ANNOTATION_PROPERTIES = """rdfs:comment rdfs:label rdfs:seeAlso rdfs:isDefinedBy owl:deprecated
 owl:versionInfo owl:backwardCompatibleWith owl:incompatibleWith owl:priorVersion""".split()
ONTOLOGY_PROPERTIES = """owl:backwardCompatibleWith owl:incompatibleWith owl:priorVersion
 owl:imports owl:versionIRI""".split()
OTHER_PROPERTIES = """rdf:type rdf:subject rdf:predicate rdf:object rdf:first rdf:rest rdf:value
 rdf:_n rdfs:domain rdfs:range rdfs:subClassOf rdfs:subPropertyOf rdfs:member owl:allValuesFrom
 owl:annotatedProperty owl:annotatedSource owl:annotatedTarget owl:assertionProperty
 owl:bottomObjectProperty owl:cardinality owl:complementOf owl:datatypeComplementOf
 owl:differentFrom owl:disjointUnionOf owl:disjointWith owl:distinctMembers owl:equivalentClass
 owl:equivalentProperty owl:hasKey owl:hasSelf owl:hasValue owl:intersectionOf owl:inverseOf
 owl:maxCardinality owl:maxQualifiedCardinality owl:members owl:minCardinality
 owl:minQualifiedCardinality owl:onClass owl:onDataRange owl:onDatatype owl:oneOf owl:onProperty
 owl:onProperties owl:propertyChainAxiom owl:propertyDisjointWith owl:qualifiedCardinality
 owl:sameAs owl:someValuesFrom owl:sourceIndividual owl:targetIndividual owl:targetValue
 owl:topObjectProperty owl:unionOf owl:withRestrictions""".split()


def integer_types(number: int) -> list[str]:
    """The datatypes that have this integer in their value space."""
    bounds = {"long": (-2**63, 2**63 - 1), "int": (-2**31, 2**31 - 1),
              "short": (-2**15, 2**15 - 1), "byte": (-128, 127), "unsignedLong": (0, 2**64 - 1),
              "unsignedInt": (0, 2**32 - 1), "unsignedShort": (0, 2**16 - 1),
              "unsignedByte": (0, 255)}
    signs = {"nonNegativeInteger": number >= 0, "nonPositiveInteger": number <= 0,
             "positiveInteger": number > 0, "negativeInteger": number < 0}
    return (["xsd:integer", "xsd:decimal", "owl:rational", "owl:real"]
            + [f"xsd:{name}" for name, (low, high) in bounds.items() if low <= number <= high]
            + [f"xsd:{name}" for name, fits in signs.items() if fits])


def regions() -> list[tuple[str, object, list[str]]]:
    """The data values in parts: name, a value in it, the datatypes that hold the whole part.

    Taken from OWL 2 Syntax, section 4, and XML Schema.
    """
    text = """rdf:PlainLiteral xsd:string xsd:normalizedString xsd:token xsd:NMTOKEN xsd:Name
     xsd:NCName xsd:language""".split()
    edges = (-2**63 - 1, -2**63, -2**31 - 1, -2**15 - 1, -129, -1, 0, 1, 128, 256, 2**15, 2**16,
             2**31, 2**32, 2**63, 2**64)
    found = [(f"int{number}", number, integer_types(number)) for number in edges]
    found += [("decimal", "0.5", ["xsd:decimal", "owl:rational", "owl:real"]),
              ("rational", "1/3", ["owl:rational", "owl:real"]), ("real", "pi", ["owl:real"])]
    strings = (("langstring", "a@en"), ("string", "a\\tb"), ("normalized", " a"),
               ("token", "Peter Griffin"), ("nmtoken", "1a"), ("name", "a:b"), ("ncname", "a_b"),
               ("language", "en"))
    found += [(name, value, text[:count]) for count, (name, value) in enumerate(strings, 1)]
    found += [("dateTime", "2001-01-01T00:00:00", ["xsd:dateTime"]),
              ("dateTimeStamp", "2001-01-01T00:00:00Z", ["xsd:dateTime", "xsd:dateTimeStamp"])]
    found += [(name, f"some {name}", [f"xsd:{name}"]) for name in
              ("boolean", "double", "float", "hexBinary", "base64Binary", "anyURI")]
    return found + [("xml", "<a></a>", ["rdf:XMLLiteral"])]


REGIONS = regions()
DATATYPES = sorted({name for _, _, names in REGIONS for name in names})
DATA_TOKENS = frozenset(("LV", name) for name, _, _ in REGIONS)
# A sample value and its region. Some regions have a second value: no datatype has just one.
VALUES = {("lit", value): ("LV", name) for name, value, _ in REGIONS}
VALUES |= {("lit", f"{value} (2)"): ("LV", name) for name, value, _ in REGIONS
           if str(value).startswith("some")
           or name in ("xml", "dateTime", "dateTimeStamp", "language")}

CARDINALITIES = {"owl:minCardinality": "min", "owl:maxCardinality": "max",
                 "owl:cardinality": "exact", "owl:minQualifiedCardinality": "min",
                 "owl:maxQualifiedCardinality": "max", "owl:qualifiedCardinality": "exact"}
RESTRICTION_PARTS = ["owl:onProperty", "owl:onClass", "owl:onDataRange", "owl:someValuesFrom",
                     "owl:allValuesFrom", "owl:hasValue", "owl:hasSelf", *CARDINALITIES]
# The ends of these properties are classes: the subject (s), the value (o) or both.
CLASS_ENDS = {"rdfs:subClassOf": "so", "owl:equivalentClass": "so", "owl:disjointWith": "so",
              "owl:complementOf": "so", "owl:someValuesFrom": "so", "owl:allValuesFrom": "so",
              "owl:onClass": "so", "owl:intersectionOf": "s", "owl:unionOf": "s", "owl:oneOf": "s",
              "owl:hasKey": "s", "owl:onProperty": "s", "rdfs:domain": "o", "rdfs:range": "o",
              "rdf:type": "o"}
SPARE = ("_:other", "_:junk", "_:ad", "_:adc", "_:adp")


@dataclass
class Model:
    """What a counter-model adds to its premise. All names are the last part of an IRI.

    members: the members of a class, for the classes that the premise does not define.
    pairs: more pairs of a property, beside those that the premise states.
    same: names that stand for the same thing as another name.
    """

    members: dict[str, str] = field(default_factory=dict)
    pairs: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    same: dict[str, str] = field(default_factory=dict)


# The nine properties with infinitely many pairs. What holds between them is stated here by hand;
# README.md has the arguments.
INFINITE = (TYPE, SAME, DIFFERENT, TOP, TOP_DATA, SOURCE, ASSERTION, TARGET, VALUE) = (
    "rdf:type", "owl:sameAs", "owl:differentFrom", "owl:topObjectProperty", "owl:topDataProperty",
    "owl:sourceIndividual", "owl:assertionProperty", "owl:targetIndividual", "owl:targetValue")
ABOUT_W = (SOURCE, ASSERTION, TARGET, VALUE)
SUBPROPERTIES = ({(p, p) for p in INFINITE} | {(p, TOP) for p in INFINITE}
                 | {(p, DIFFERENT) for p in ABOUT_W} | {(VALUE, TOP_DATA), (VALUE, TARGET)})
DISJOINT = {frozenset(pair) for pair in (
    (TYPE, ASSERTION), (TYPE, VALUE), (TYPE, TOP_DATA), (TOP_DATA, ASSERTION), (SAME, DIFFERENT),
    (SAME, SOURCE), (SAME, ASSERTION), (SAME, TARGET), (SAME, VALUE), (ASSERTION, VALUE))}
CHARACTERISTICS = {
    "owl:FunctionalProperty": {SAME, *ABOUT_W},
    "owl:InverseFunctionalProperty": {SAME},
    "owl:ReflexiveProperty": {SAME, TOP},
    "owl:IrreflexiveProperty": {DIFFERENT, *ABOUT_W},
    "owl:SymmetricProperty": {SAME, DIFFERENT, TOP},
    "owl:AsymmetricProperty": set(ABOUT_W),
    "owl:TransitiveProperty": {SAME, TOP, TOP_DATA, ASSERTION, VALUE},
}


def compose(first, second) -> set:
    """All (x, z) with (x, y) in the first and (y, z) in the second."""
    after = {}
    for y, z in second:
        after.setdefault(y, set()).add(z)
    return {(x, z) for x, y in first for z in after.get(y, ())}


def pairwise(items, test) -> bool:
    return all(test(a, b) for i, a in enumerate(items) for j, b in enumerate(items) if i != j)


def integer_region(number: int) -> str:
    """The part of LV with this integer: the datatypes cannot tell its integers apart."""
    return next(name for name, value, _ in REGIONS
                if isinstance(value, int) and integer_types(value) == integer_types(number))


def string_region(text: str) -> str:
    for pattern, name in ((r"[a-zA-Z]{1,8}(-[a-zA-Z0-9]{1,8})*", "language"),
                          (r"[A-Za-z_][\w.-]*", "ncname"), (r"[\w.-]+", "nmtoken")):
        if re.fullmatch(pattern, text):
            return name
    if text != " ".join(text.split()):
        raise ValueError(f"no region is known for the string {text!r}")
    return "token"


class Interpretation:
    """The interpretation. Every "if and only if" condition is computed until nothing changes."""

    def __init__(self, premise: list[tuple], model: Model):
        self.values, self.same, self.iris = dict(VALUES), model.same, {}
        self.premise = self.elements(premise)
        self.model = model
        self.facts = [(x, p, y) for x, p, y in self.premise
                      if p in ("rdf:first", "rdf:rest", "owl:members", "owl:distinctMembers")
                      or p in RESTRICTION_PARTS or not self.is_vocabulary(p)]
        self.facts += [(self.element(x), p, self.element(y))
                       for p, pairs in model.pairs.items() for x, y in pairs]
        self.name_properties()
        self.name_classes()
        self.pairs = {p: frozenset() for p in self.properties if p not in INFINITE}
        for p in {p for _, p, _ in self.facts}:
            self.pairs[p] = frozenset((x, y) for x, q, y in self.facts if p == q)
        first, rest = dict(self.pairs["rdf:first"]), dict(self.pairs["rdf:rest"])
        self.sequences = {"rdf:nil": ()}
        for cell in first:
            items, node = [], cell
            while node != "rdf:nil":
                items.append(first[node])
                node = rest[node]
            self.sequences[cell] = tuple(items)
        self.ontologies = self.typed("owl:Ontology") or frozenset(["_:o"])
        things = {term for x, _, y in self.premise + self.facts for term in (x, y)}
        self.named = frozenset().union(
            self.properties, self.classes, self.sequences, self.ontologies, SPARE,
            things - self.values.keys(), *(names.split() for names in model.members.values()))
        self.universe = self.named | DATA_TOKENS | {W_TOKEN}
        self.members = self.first_members()
        self.define_classes()
        self.settle(self.step)

    @staticmethod
    def settle(step) -> None:
        for _ in range(200):
            if not step():
                return
        raise RuntimeError("the conditions do not settle")

    @staticmethod
    def is_vocabulary(term) -> bool:
        return isinstance(term, str) and term.startswith(("rdf:", "rdfs:", "owl:", "xsd:"))

    def element(self, term: str):
        """The element that a term of a document, or a name of a model, denotes."""
        if term.startswith("<"):
            name = re.split("[#/]", term[1:-1])[-1] or "_:ontology"
            if self.iris.setdefault(name, term) != term:
                raise ValueError(f"{term} and {self.iris[name]} would get the same name")
            return self.same.get(name, name)
        if not term.startswith('"'):
            return term
        text, kind = re.fullmatch(r'"(.*)"\^\^(.*)', term, re.DOTALL).groups()
        if kind == "xsd:boolean":
            return "lit", {"true": "some boolean", "false": "some boolean (2)"}[text]
        value, region = ((text, string_region(text)) if kind == "xsd:string"
                         else (int(text), integer_region(int(text))))
        self.values.setdefault(("lit", value), ("LV", region))
        return "lit", value

    def elements(self, triples: list[tuple]) -> list[tuple]:
        return [tuple(map(self.element, triple)) for triple in triples]

    def typed(self, *kinds) -> frozenset:
        return frozenset(x for x, p, y in self.premise if p == TYPE and y in kinds)

    def name_properties(self) -> None:
        kinds = [c for c in CLASSES if c.endswith("Property")]
        if self.typed("owl:AnnotationProperty", "owl:OntologyProperty"):
            raise ValueError("no model has annotation or ontology properties of its own")
        self.data_properties = self.typed("owl:DatatypeProperty").union(
            FACETS, (TOP_DATA, "owl:bottomDataProperty"))
        self.own_properties = sorted(self.typed(*kinds) | {
            p for _, p, _ in self.facts if not self.is_vocabulary(p)})
        self.properties = self.data_properties.union(
            OTHER_PROPERTIES, ANNOTATION_PROPERTIES, ONTOLOGY_PROPERTIES, self.own_properties)

    def name_classes(self) -> None:
        self.datatypes = frozenset([*DATATYPES, "rdfs:Literal"])
        found = {end for x, p, y in self.premise for name, end in (("s", x), ("o", y))
                 if name in CLASS_ENDS.get(p, "")}
        found |= self.typed("owl:Class", "owl:Restriction") | self.model.members.keys()
        self.own_classes = sorted(found - self.datatypes - {*CLASSES})
        self.classes = self.datatypes.union(CLASSES, self.own_classes)

    def first_members(self) -> dict[str, frozenset]:
        members = {c: frozenset() for c in self.classes}
        members |= {c: self.universe for c in ("owl:Thing", "rdfs:Resource")}
        members |= {c: self.classes for c in ("rdfs:Class", "owl:Class")}
        members |= {c: self.datatypes for c in ("rdfs:Datatype", "owl:DataRange")}
        members |= {c: self.properties for c in ("rdf:Property", "owl:ObjectProperty")}
        members |= {d: frozenset(("LV", name) for name, _, names in REGIONS if d in names)
                    for d in DATATYPES}
        members |= {c: self.typed(c).union(some) for c, some in {
            "rdfs:Literal": DATA_TOKENS, "rdf:List": self.sequences,
            "owl:DatatypeProperty": self.data_properties,
            "owl:AnnotationProperty": ANNOTATION_PROPERTIES,
            "owl:OntologyProperty": ONTOLOGY_PROPERTIES, "owl:Ontology": self.ontologies,
            "rdfs:ContainerMembershipProperty": ["rdf:_n"], "owl:Restriction": (),
            "owl:NamedIndividual": (), "owl:NegativePropertyAssertion": [W_TOKEN],
            "owl:AllDifferent": ["_:ad"], "owl:AllDisjointClasses": ["_:adc"],
            "owl:AllDisjointProperties": ["_:adp"]}.items()}
        return members | {c: frozenset(map(self.element, names.split()))
                          for c, names in self.model.members.items()}

    def define_classes(self) -> None:
        """Give each class that the premise defines the members that its definition demands."""
        definitions = {}
        for x, p, y in self.premise:
            if x not in self.model.members and p in (
                    "owl:onProperty", "owl:complementOf", "owl:intersectionOf", "owl:unionOf",
                    "owl:oneOf", "owl:equivalentClass"):
                definitions.setdefault(x, []).append((p, y))
        after = {p: {} for p in self.own_properties}
        for p, found in after.items():
            for x, y in self.pairs[p]:
                found.setdefault(x, set()).add(y)

        def step() -> bool:
            changed = False
            for c, wanted in definitions.items():
                for p, y in wanted:
                    found = self.defined(c, p, y, after)
                    changed |= found != self.members[c]
                    self.members[c] = found
            return changed
        self.settle(step)

    def defined(self, c, p, y, after) -> frozenset:
        match p:
            case "owl:onProperty":
                return self.restriction(c, after[y])
            case "owl:complementOf":
                return self.universe - self.members[y]
            case "owl:equivalentClass":
                return self.members[y]
            case "owl:oneOf":
                return frozenset(map(self.token, self.sequences[y]))
        extensions = [self.members[d] for d in self.sequences[y]]
        return (self.universe.intersection(*extensions) if p == "owl:intersectionOf"
                else frozenset().union(*extensions))

    def restriction(self, node, after: dict) -> frozenset:
        """The members that Table 5.6 gives. `after` has the values of each subject."""
        def parts(name):
            return [y for x, y in self.pairs[name] if x == node]

        def having(test) -> frozenset:
            return frozenset(x for x, ys in after.items() if test(x, ys))

        def count(c, ys) -> int:
            return sum(self.token(y) in self.members[c] for y in ys)
        found = [having(lambda _, ys, c=c: count(c, ys) > 0) for c in parts("owl:someValuesFrom")]
        # A subject without a value is always in these.
        found += [self.universe - having(lambda _, ys, c=c: count(c, ys) < len(ys))
                  for c in parts("owl:allValuesFrom")]
        found += [having(lambda _, ys, a=a: a in ys) for a in parts("owl:hasValue")]
        found += [having(lambda x, ys: x in ys) for _ in parts("owl:hasSelf")]
        kind = (parts("owl:onClass") + parts("owl:onDataRange") + ["owl:Thing"])[0]
        for name, bound in CARDINALITIES.items():
            for _, limit in parts(name):
                low = (self.universe if limit == 0 or bound == "max"
                       else having(lambda _, ys, n=limit: count(kind, ys) >= n))
                high = having(lambda _, ys, n=limit: count(kind, ys) > n)
                found.append(low if bound == "min" else low - high)
        if len(set(found)) != 1:
            raise ValueError(f"the premise does not define the restriction {node} in one way")
        return found[0]

    def token(self, x):
        """The token that stands for this element in a class extension."""
        if x in self.values:
            return self.values[x]
        return W_TOKEN if isinstance(x, tuple) and x[0] == "w" else x

    def holds(self, p, x, y) -> bool:
        """Whether (x, y) is in IEXT(p). Exact for all x and y in IR."""
        if p == TYPE:
            return isinstance(y, str) and y in self.classes and self.token(x) in self.members[y]
        if p in (SAME, DIFFERENT):
            return (x == y) == (p == SAME)
        if p == TOP:
            return True
        if p == TOP_DATA:
            return y in self.values
        if p not in ABOUT_W:
            return (x, y) in self.pairs[p]
        if not (isinstance(x, tuple) and x[0] == "w"):
            return False
        _, source, q, target = x
        if self.holds(q, source, target):
            return False
        if p == VALUE:
            return y == target and target in self.values and q in self.data_properties
        return y == {SOURCE: source, ASSERTION: q, TARGET: target}[p]

    def is_subproperty(self, p, q) -> bool:
        if p in INFINITE:
            return (p, q) in SUBPROPERTIES
        return all(self.holds(q, x, y) for x, y in self.pairs[p])

    def are_disjoint(self, p, q) -> bool:
        if p in INFINITE and q in INFINITE:
            return frozenset((p, q)) in DISJOINT
        if p in INFINITE:
            p, q = q, p
        if q not in INFINITE:
            return self.pairs[p].isdisjoint(self.pairs[q])
        return not any(self.holds(q, x, y) for x, y in self.pairs[p])

    def are_inverse(self, p, q) -> bool:
        if p in INFINITE or q in INFINITE:
            return p == q and p in (SAME, DIFFERENT, TOP)
        if len(self.pairs[p]) != len(self.pairs[q]):
            return False
        return self.pairs[p] == {(y, x) for x, y in self.pairs[q]}

    def has_characteristic(self, p, kind) -> bool:
        if p in INFINITE:
            return p in CHARACTERISTICS[kind]
        pairs = self.pairs[p]
        match kind:
            case "owl:FunctionalProperty":
                return len({x for x, _ in pairs}) == len(pairs)
            case "owl:InverseFunctionalProperty":
                return len({y for _, y in pairs}) == len(pairs)
            case "owl:ReflexiveProperty":
                return False  # The universe is infinite and these pairs are not.
            case "owl:IrreflexiveProperty":
                return all(x != y for x, y in pairs)
            case "owl:SymmetricProperty":
                return all((y, x) in pairs for x, y in pairs)
            case "owl:AsymmetricProperty":
                return all((y, x) not in pairs for x, y in pairs)
        after = {}  # What is left is owl:TransitiveProperty.
        for x, y in pairs:
            after.setdefault(x, set()).add(y)
        return all(after.get(y, set()) <= after[x] for x, y in pairs)

    def subjects(self, p) -> frozenset:
        if p in INFINITE:
            return frozenset([W_TOKEN]) if p in ABOUT_W else self.universe
        return frozenset(self.token(x) for x, _ in self.pairs[p])

    def objects(self, p) -> frozenset:
        if p == TYPE:
            return frozenset(c for c in self.classes if self.members[c])
        if p in (TOP_DATA, VALUE):
            return DATA_TOKENS
        if p == ASSERTION:
            return self.properties - {TOP}
        return (self.universe if p in INFINITE
                else frozenset(self.token(y) for _, y in self.pairs[p]))

    def is_key(self, c, properties) -> bool:
        members = self.members[c]
        if not properties:
            return not members or (len(members) == 1 and members <= self.named)
        subjects = sorted({x for q in properties for x, _ in self.pairs[q]
                           if self.token(x) in members}, key=str)
        shared = {q: compose(self.pairs[q], {(y, x) for x, y in self.pairs[q]}) for q in properties}
        return not any(x != y and all((x, y) in shared[q] for q in properties)
                       for x in subjects for y in subjects)

    def chain(self, properties) -> set:
        pairs = self.pairs[properties[0]]
        for q in properties[1:]:
            pairs = compose(pairs, self.pairs[q])
        return pairs

    def step(self) -> bool:
        """Compute every condition again. False when nothing changed."""
        new = self.class_pairs() | self.property_pairs() | self.sequence_pairs()
        kinds = {kind: frozenset(p for p in self.properties if self.has_characteristic(p, kind))
                 for kind in CHARACTERISTICS}
        changed = (any(self.pairs[p] != new[p] for p in new)
                   or any(self.members[kind] != kinds[kind] for kind in kinds))
        self.pairs |= new
        self.members |= kinds
        return changed

    def class_pairs(self) -> dict[str, frozenset]:
        # A set as an integer, with one bit for each token: much faster to compare.
        bits = {x: 1 << i for i, x in enumerate(self.universe)}
        members = {c: sum(bits[x] for x in self.members[c]) for c in self.classes}
        everything = sum(bits.values())
        tests = {"rdfs:subClassOf": lambda c, d: not c & ~d, "owl:equivalentClass": int.__eq__,
                 "owl:disjointWith": lambda c, d: not c & d,
                 "owl:complementOf": lambda c, d: c == everything ^ d}
        return {name: frozenset((c, d) for c, one in members.items()
                                for d, other in members.items() if test(one, other))
                for name, test in tests.items()}

    def are_disjoint_classes(self, c, d) -> bool:
        return not self.members[c] & self.members[d]

    def property_pairs(self) -> dict[str, frozenset]:
        tests = {"rdfs:subPropertyOf": self.is_subproperty,
                 "owl:equivalentProperty": lambda p, q: (self.is_subproperty(p, q)
                                                         and self.is_subproperty(q, p)),
                 "owl:propertyDisjointWith": self.are_disjoint, "owl:inverseOf": self.are_inverse}
        new = {name: frozenset((p, q) for p in self.properties for q in self.properties
                               if test(p, q)) for name, test in tests.items()}
        for name, ends in (("rdfs:domain", self.subjects), ("rdfs:range", self.objects)):
            found = {p: ends(p) for p in self.properties}
            new[name] = frozenset((p, c) for p in self.properties for c in self.classes
                                  if found[p] <= self.members[c])
        return new

    def sequence_pairs(self) -> dict[str, frozenset]:
        new = {name: set() for name in (
            "owl:intersectionOf", "owl:unionOf", "owl:oneOf", "owl:disjointUnionOf", "owl:hasKey",
            "owl:propertyChainAxiom")}
        # The pairs that the premise states stay; Conditions tests whether they are right.
        new |= {name: {(x, y) for x, p, y in self.facts if p == name}
                for name in ("owl:distinctMembers", "owl:members")}
        for s, items in self.sequences.items():
            of_classes = self.classes.issuperset(items)
            of_properties = self.properties.issuperset(items)
            new["owl:oneOf"] |= self.with_members(
                frozenset(map(self.token, items)), s)
            if of_classes:
                extensions = [self.members[c] for c in items]
                union = self.with_members(frozenset().union(*extensions), s)
                new["owl:unionOf"] |= union
                new["owl:intersectionOf"] |= self.with_members(
                    self.universe.intersection(*extensions), s)
                if pairwise(items, self.are_disjoint_classes):
                    new["owl:disjointUnionOf"] |= union
                    new["owl:members"].add(("_:adc", s))
            if of_properties:
                new["owl:hasKey"] |= {(c, s) for c in self.classes if self.is_key(c, items)}
                new["owl:propertyChainAxiom"] |= {
                    (p, s) for p in self.properties if self.has_chain(p, items)}
                if pairwise(items, self.are_disjoint):
                    new["owl:members"].add(("_:adp", s))
            if pairwise(items, lambda x, y: x != y):
                new["owl:distinctMembers"].add(("_:ad", s))
                new["owl:members"].add(("_:ad", s))
        return {name: frozenset(pairs) for name, pairs in new.items()}

    def with_members(self, wanted, s) -> set:
        return {(c, s) for c in self.classes if self.members[c] == wanted}

    def has_chain(self, p, items) -> bool:
        if not items:
            return self.has_characteristic(p, "owl:ReflexiveProperty")
        return all(self.holds(p, x, y) for x, y in self.chain(items))
