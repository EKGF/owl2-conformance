"""One OWL 2 RDF-Based interpretation, built to make seven conclusions of W3C cases false.

README.md in this folder explains it in words, and countermodel.py checks it. The names IR, LV,
IP, IC, IEXT and ICEXT are those of the specification: https://www.w3.org/TR/owl2-rdf-based-semantics/

The universe is infinite: IR = B + LV + W.
  B   Finite: one element for each term of the vocabulary (all rdf:_n share one), for each name and
      blank node of the premises, and gina (the only Girl), rex (the only Dog) and junk (ill-typed
      literals and all other names).
  LV  The value spaces of the 33 datatypes, and nothing else.
  W   A term w(a, p, b) for all a and b in IR and p in IP. If (a, b) is not in IEXT(p), then the term is
      the negative property assertion that Table 5.15 demands. Otherwise it is an ordinary thing.

A class extension is a finite set of tokens. The token of an element of B is the element itself, ("LV",
region) stands for a part of the data values, and "W" for all terms w(a, p, b).
"""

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

# What the premises say about their own names, by property.
FACTS = {
    "fatherOf": [("Peter", "Stewie"), ("Peter", "Meg")],
    "hasFather": [("Stewie", "Peter")],
    "hasMother": [("Stewie", "Lois")],
    "hasChild": [("Stewie", "StewieJr")],
    "hasName": [("Peter", ("lit", "Peter Griffin"))],
    "hasAddress": [("Peter_Griffin", ("lit", "Peter Griffin"))],
    "hasZip": [("Petre", ("lit", "Peter Griffin"))],
    "owl:onProperty": [("_:r", "fatherOf")],
    "owl:onClass": [("_:r", "Woman")],
    "owl:maxQualifiedCardinality": [("_:r", ("lit", 1))],
}
LISTS = {"k": ("Boy", "Girl", "Dog"), "m": ("hasFather", "hasMother", "hasChild"),
         "n": ("hasName", "hasAddress", "hasZip")}
INDIVIDUALS = """Stewie Peter Lois StewieJr Meg Peter_Griffin Petre gina rex junk _:o _:ad _:adc
 _:adp""".split()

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


def token(x):
    """The token that stands for this element in a class extension."""
    if x in VALUES:
        return VALUES[x]
    return W_TOKEN if isinstance(x, tuple) and x[0] == "w" else x


def compose(first, second) -> set:
    """All (x, z) with (x, y) in the first and (y, z) in the second."""
    after = {}
    for y, z in second:
        after.setdefault(y, set()).add(z)
    return {(x, z) for x, y in first for z in after.get(y, ())}


def pairwise(items, test) -> bool:
    return all(test(a, b) for i, a in enumerate(items) for j, b in enumerate(items) if i != j)


class Interpretation:
    """The interpretation. Every "if and only if" condition is computed until nothing changes.

    `extra_classes` maps a new class to the elements that it lacks, and `extra_lists` a new name to
    the members of a list. Both are for the tests: they show which addition makes a conclusion true.
    """

    def __init__(self, extra_classes=None, extra_lists=None):
        extra_classes, lists = extra_classes or {}, LISTS | (extra_lists or {})
        self.data_properties = frozenset(
            [*FACETS, TOP_DATA, "owl:bottomDataProperty", "hasName", "hasAddress", "hasZip"])
        self.properties = self.data_properties.union(
            OTHER_PROPERTIES, ANNOTATION_PROPERTIES, ONTOLOGY_PROPERTIES,
            ("fatherOf", "hasFather", "hasMother", "hasChild", "p"))
        self.datatypes = frozenset([*DATATYPES, "rdfs:Literal"])
        self.classes = self.datatypes.union(
            CLASSES, ("Boy", "Girl", "Dog", "Woman", "a", "_:r"), extra_classes)
        self.pairs = {p: frozenset() for p in self.properties if p not in INFINITE}
        self.pairs |= {p: frozenset(pairs) for p, pairs in FACTS.items()}
        self.sequences = {"rdf:nil": ()}
        for name, items in lists.items():
            cells = [f"_:{name}{i}" for i in range(1, len(items) + 1)]
            self.sequences |= {cell: tuple(items[i:]) for i, cell in enumerate(cells)}
            self.pairs["rdf:first"] |= set(zip(cells, items))
            self.pairs["rdf:rest"] |= set(zip(cells, [*cells[1:], "rdf:nil"]))
        self.named = self.properties | self.classes | self.sequences.keys() | set(INDIVIDUALS)
        self.universe = self.named | DATA_TOKENS | {W_TOKEN}
        self.members = self.first_members()
        self.members |= {c: self.universe - set(lacks) for c, lacks in extra_classes.items()}
        self.rounds = 0
        while self.step():
            self.rounds += 1
            if self.rounds > 60:
                raise RuntimeError("the conditions do not settle")

    def first_members(self) -> dict[str, frozenset]:
        members = {c: frozenset() for c in self.classes}
        members |= {c: self.universe for c in ("owl:Thing", "rdfs:Resource", "_:r")}
        members |= {c: self.classes for c in ("rdfs:Class", "owl:Class")}
        members |= {c: self.datatypes for c in ("rdfs:Datatype", "owl:DataRange")}
        members |= {c: self.properties for c in ("rdf:Property", "owl:ObjectProperty")}
        members |= {d: frozenset(("LV", name) for name, _, names in REGIONS if d in names)
                    for d in DATATYPES}
        members |= {c: frozenset(some) for c, some in {
            "rdfs:Literal": DATA_TOKENS, "rdf:List": self.sequences,
            "owl:DatatypeProperty": self.data_properties,
            "owl:AnnotationProperty": ANNOTATION_PROPERTIES,
            "owl:OntologyProperty": ONTOLOGY_PROPERTIES, "owl:Ontology": ["_:o"],
            "rdfs:ContainerMembershipProperty": ["rdf:_n"], "owl:Restriction": ["_:r"],
            "owl:NegativePropertyAssertion": [W_TOKEN], "owl:AllDifferent": ["_:ad"],
            "owl:AllDisjointClasses": ["_:adc"], "owl:AllDisjointProperties": ["_:adp"],
            "Boy": ["Stewie"], "Girl": ["gina"], "Dog": ["rex"], "Woman": ["Meg"]}.items()}
        return members

    def holds(self, p, x, y) -> bool:
        """Whether (x, y) is in IEXT(p). Exact for all x and y in IR."""
        if p == TYPE:
            return isinstance(y, str) and y in self.classes and token(x) in self.members[y]
        if p in (SAME, DIFFERENT):
            return (x == y) == (p == SAME)
        if p == TOP:
            return True
        if p == TOP_DATA:
            return y in VALUES
        if p not in ABOUT_W:
            return (x, y) in self.pairs[p]
        if not (isinstance(x, tuple) and x[0] == "w"):
            return False
        _, source, q, target = x
        if self.holds(q, source, target):
            return False
        if p == VALUE:
            return y == target and target in VALUES and q in self.data_properties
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
        return not any(self.holds(q, x, y) for x, y in self.pairs[p])

    def are_inverse(self, p, q) -> bool:
        if p in INFINITE or q in INFINITE:
            return p == q and p in (SAME, DIFFERENT, TOP)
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
        return compose(pairs, pairs) <= pairs  # owl:TransitiveProperty

    def subjects(self, p) -> frozenset:
        if p in INFINITE:
            return frozenset([W_TOKEN]) if p in ABOUT_W else self.universe
        return frozenset(token(x) for x, _ in self.pairs[p])

    def objects(self, p) -> frozenset:
        if p == TYPE:
            return frozenset(c for c in self.classes if self.members[c])
        if p in (TOP_DATA, VALUE):
            return DATA_TOKENS
        if p == ASSERTION:
            return self.properties - {TOP}
        return (self.universe if p in INFINITE
                else frozenset(token(y) for _, y in self.pairs[p]))

    def is_key(self, c, properties) -> bool:
        members = self.members[c]
        if not properties:
            return not members or (len(members) == 1 and members <= self.named)
        subjects = sorted({x for q in properties for x, _ in self.pairs[q] if token(x) in members},
                          key=str)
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
        members = self.members
        tests = {"rdfs:subClassOf": lambda c, d: members[c] <= members[d],
                 "owl:equivalentClass": lambda c, d: members[c] == members[d],
                 "owl:disjointWith": self.are_disjoint_classes,
                 "owl:complementOf": lambda c, d: members[c] == self.universe - members[d]}
        return {name: frozenset((c, d) for c in self.classes for d in self.classes if test(c, d))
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
            "owl:propertyChainAxiom", "owl:distinctMembers", "owl:members")}
        for s, items in self.sequences.items():
            of_classes = self.classes.issuperset(items)
            of_properties = self.properties.issuperset(items)
            new["owl:oneOf"] |= self.with_members(frozenset(items), s)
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
