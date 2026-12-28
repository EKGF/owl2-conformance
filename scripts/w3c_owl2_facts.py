"""Turns a document of the W3C suite into the triples of its RDF graph, in N-Triples.

split_w3c_owl2.py uses it. It reads RDF/XML, and the Functional-Style Syntax as far as W3C's cases
use it. It stops at everything else, so nothing is lost without a word.
compare_w3c_owl2_facts.py compares the result with another program.

The output is the same on every run: the triples in a fixed order, each one once, and the blank
nodes numbered in the order in which they first occur. The text of a literal is exactly what the
document has.
"""
from itertools import count
import re
from urllib.parse import urljoin
from xml.dom import minidom
import xml.etree.ElementTree as ElementTree

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
OWL = "http://www.w3.org/2002/07/owl#"
XSD = "http://www.w3.org/2001/XMLSchema#"
XML = "{http://www.w3.org/XML/1998/namespace}"
XMLNS = "http://www.w3.org/2000/xmlns/"
TYPE, FIRST, REST, NIL = (f"<{RDF}{name}>" for name in ("type", "first", "rest", "nil"))
ESCAPES = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t"}
# Attributes and elements of RDF/XML itself, which cannot be a class or a property.
SYNTAX = {"RDF", "ID", "about", "bagID", "parseType", "resource", "nodeID", "datatype", "li",
          "aboutEach", "aboutEachPrefix"}


class FactsError(Exception):
    """The document has something that this script does not read."""


def iri(text: str) -> str:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9+.-]*:[^\x00-\x20<>\"{}|^`\\]*", text):
        raise FactsError(f"{text!r} is not an absolute IRI")
    return f"<{text}>"


def literal(text: str, datatype: str | None = None, language: str = "") -> str:
    quoted = '"' + "".join(ESCAPES.get(char, char) for char in text) + '"'
    if datatype in (None, f"{XSD}string"):  # RDF 1.1: a text without a datatype is xsd:string.
        return f"{quoted}@{language}" if language and datatype is None else quoted
    return f"{quoted}^^{iri(datatype)}"


class Triples:
    """The triples of one document."""

    def __init__(self):
        self.found: dict[tuple[str, str, str], None] = {}
        self.numbers = count(1)

    def blank(self) -> str:
        return f"_:n{next(self.numbers)}"

    def add(self, subject: str, name: str, value: str) -> None:
        self.found[subject, name, value] = None

    def list_of(self, items: list[str]) -> str:
        cells = [self.blank() for _ in items] + [NIL]
        for cell, item, rest in zip(cells, items, cells[1:]):
            self.add(cell, FIRST, item)
            self.add(cell, REST, rest)
        return cells[0]

    def text(self) -> str:
        names: dict[str, str] = {}

        def named(term: str) -> str:
            return names.setdefault(term, f"_:b{len(names)}") if term[0] == "_" else term
        return "".join(f"{' '.join(map(named, triple))} .\n" for triple in self.found)


class RdfXml(Triples):
    """The graph of a document in RDF/XML."""

    def __init__(self, content: bytes, address: str):
        super().__init__()
        self.ids: set[str] = set()
        self.xml_literals = XmlLiterals(content)
        root = ElementTree.fromstring(content)
        if root.tag != f"{{{RDF}}}RDF":
            raise FactsError("the document does not start with rdf:RDF")
        self.no_text(root)
        base, language = self.scope(root, address, "")
        for element in root:
            self.node(element, base, language)

    @staticmethod
    def scope(element, base: str, language: str) -> tuple[str, str]:
        base = urljoin(base, element.get(f"{XML}base", "")).partition("#")[0]
        return base, element.get(f"{XML}lang", language)

    @staticmethod
    def no_text(element) -> None:
        for text in (element.text, *(child.tail for child in element)):
            if text and text.strip(" \t\r\n"):
                raise FactsError(f"{element.tag} has the text {text.strip()!r} between elements")

    @staticmethod
    def name(tag: str) -> str:
        """The IRI of a class or property, from the name of an element or attribute."""
        namespace, _, local = tag.removeprefix("{").partition("}")
        if tag[0] != "{" or (namespace == RDF and local in SYNTAX):
            raise FactsError(f"{tag} cannot stand for a class or property here")
        return iri(namespace + local)

    @staticmethod
    def resolve(base: str, reference: str) -> str:
        """An absolute reference stays as it is. urljoin of older versions of Python drops a "#"
        at the end, so it does not get the fragment."""
        if re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", reference):
            return iri(reference)
        address, mark, fragment = reference.partition("#")
        return iri((urljoin(base, address) if address else base) + mark + fragment)

    def identifier(self, base: str, name: str) -> str:
        """rdf:ID: the same name can occur once for each base."""
        found = self.resolve(base, f"#{name}")
        if found in self.ids:
            raise FactsError(f"rdf:ID {name} occurs twice")
        self.ids.add(found)
        return found

    @staticmethod
    def attributes(element, *known: str) -> tuple[dict[str, str], dict[str, str]]:
        """The attributes of RDF/XML itself, and those that stand for a property."""
        own, others = {}, {}
        for key, value in element.attrib.items():
            name = key.removeprefix(f"{{{RDF}}}")
            if key != name and name in known:
                own[name] = value
            elif not key.startswith(XML):
                others[key] = value
        return own, others

    def statements(self, subject: str, attributes: dict[str, str], base: str,
                   language: str) -> None:
        """Attributes that stand for a property."""
        for key, value in attributes.items():
            name = self.name(key)
            self.add(subject, name, self.resolve(base, value) if name == TYPE
                     else literal(value, None, language))

    def node(self, element, base: str, language: str) -> str:
        self.no_text(element)
        base, language = self.scope(element, base, language)
        own, others = self.attributes(element, "about", "ID", "nodeID")
        if len(own) > 1:
            raise FactsError(f"{element.tag} has two names: {own}")
        if "about" in own:
            subject = self.resolve(base, own["about"])
        elif "ID" in own:
            subject = self.identifier(base, own["ID"])
        else:
            subject = f"_:given {own['nodeID']}" if own else self.blank()
        if element.tag != f"{{{RDF}}}Description":
            self.add(subject, TYPE, self.name(element.tag))
        self.statements(subject, others, base, language)
        for child in element:
            self.property(subject, child, base, language)
        return subject

    def property(self, subject: str, element, base: str, language: str) -> None:
        base, language = self.scope(element, base, language)
        own, others = self.attributes(element, "resource", "nodeID", "datatype", "parseType")
        name, kind = self.name(element.tag), own.get("parseType")
        if len(own) > 1 or (others and (kind or "datatype" in own or len(element))):
            raise FactsError(f"{element.tag} has attributes that do not go together")
        if kind == "Literal":
            value = literal(next(self.xml_literals), f"{RDF}XMLLiteral")
        elif kind == "Collection":
            self.no_text(element)
            value = self.list_of([self.node(child, base, language) for child in element])
        elif kind == "Resource":
            self.no_text(element)
            value = self.blank()
            for child in element:
                self.property(value, child, base, language)
        elif kind:
            raise FactsError(f"rdf:parseType {kind} is not known")
        elif "resource" in own or "nodeID" in own or others:
            if len(element) or (element.text or "").strip():
                raise FactsError(f"{element.tag} names its value and also has content")
            if "nodeID" in own:
                value = f"_:given {own['nodeID']}"
            else:
                value = self.resolve(base, own["resource"]) if own else self.blank()
            self.statements(value, others, base, language)
        elif len(element):
            self.no_text(element)
            if own or len(element) > 1:
                raise FactsError(f"{element.tag} has more than one value")
            value = self.node(element[0], base, language)
        else:
            datatype = own.get("datatype")
            value = literal(element.text or "",
                            datatype and self.resolve(base, datatype)[1:-1], language)
        self.add(subject, name, value)



class XmlLiterals:
    """The contents of the elements with rdf:parseType="Literal", in the order of the document.

    OWL 2 uses RDF/XML of 2004, and its section 7.2.17 asks for Exclusive XML Canonicalization with
    comments. This class uses minidom, because ElementTree loses the prefixes of names.
    """

    TEXT = {"&": "&amp;", "<": "&lt;", ">": "&gt;", "\r": "&#xD;"}
    VALUE = {"&": "&amp;", "<": "&lt;", '"': "&quot;", "\t": "&#x9;", "\n": "&#xA;",
             "\r": "&#xD;"}

    def __init__(self, content: bytes):
        document = minidom.parseString(content)
        self.elements = iter([element for element in document.getElementsByTagNameNS("*", "*")
                              if element.getAttributeNS(RDF, "parseType") == "Literal"])

    def __next__(self) -> str:
        return "".join(self.write(child, {}) for child in next(self.elements).childNodes)

    def write(self, node, known: dict[str, str]) -> str:
        """`known` has the prefixes that an element around this one declares in the output."""
        if node.nodeType in (node.TEXT_NODE, node.CDATA_SECTION_NODE):
            return "".join(self.TEXT.get(char, char) for char in node.data)
        if node.nodeType == node.COMMENT_NODE:
            return f"<!--{node.data}-->"
        if node.nodeType != node.ELEMENT_NODE:
            raise FactsError(f"a literal has a node of type {node.nodeType}")
        attributes = [attribute for attribute in node.attributes.values()
                      if attribute.namespaceURI != XMLNS]
        used = {node.prefix or "": node.namespaceURI or ""}
        used |= {attribute.prefix: attribute.namespaceURI for attribute in attributes
                 if attribute.prefix and attribute.prefix != "xml"}
        new = {prefix: address for prefix, address in sorted(used.items())
               if known.get(prefix, "") != address}
        parts = [f'xmlns{":" if prefix else ""}{prefix}="{self.value(address)}"'
                 for prefix, address in new.items()]
        parts += [f'{attribute.nodeName}="{self.value(attribute.nodeValue)}"' for attribute in
                  sorted(attributes, key=lambda a: (a.namespaceURI or "", a.localName))]
        content = "".join(self.write(child, known | new) for child in node.childNodes)
        return f"<{' '.join([node.nodeName, *parts])}>{content}</{node.nodeName}>"

    def value(self, text: str) -> str:
        return "".join(self.VALUE.get(char, char) for char in text)


# Structural Specification, table 2: each document has these, and cannot change them.
STANDARD_PREFIXES = {"rdf:": RDF, "rdfs:": RDFS, "xsd:": XSD, "owl:": OWL}
KINDS = {"Class": "Class", "Datatype": "Datatype", "ObjectProperty": "ObjectProperty",
         "DataProperty": "DatatypeProperty", "AnnotationProperty": "AnnotationProperty",
         "NamedIndividual": "NamedIndividual"}
# One triple for two operands.
PAIRS = {"SubClassOf": f"{RDFS}subClassOf", "SubDataPropertyOf": f"{RDFS}subPropertyOf",
         "ObjectPropertyDomain": f"{RDFS}domain", "ObjectPropertyRange": f"{RDFS}range",
         "DataPropertyDomain": f"{RDFS}domain", "DataPropertyRange": f"{RDFS}range",
         "InverseObjectProperties": f"{OWL}inverseOf"}
# One triple for each neighbouring pair of operands.
CHAINS = {"EquivalentClasses": "equivalentClass", "SameIndividual": "sameAs",
          "EquivalentObjectProperties": "equivalentProperty",
          "EquivalentDataProperties": "equivalentProperty"}
# One triple for two operands; for more, a node with a list.
DIFFERENT = {"DisjointClasses": ("disjointWith", "AllDisjointClasses", "members"),
             "DisjointObjectProperties": ("propertyDisjointWith", "AllDisjointProperties",
                                          "members"),
             "DisjointDataProperties": ("propertyDisjointWith", "AllDisjointProperties", "members"),
             "DifferentIndividuals": ("differentFrom", "AllDifferent", "members")}
# The class of a property.
CHARACTERISTICS = {f"{kind}ObjectProperty": f"{kind}Property" for kind in (
    "Functional", "InverseFunctional", "Reflexive", "Irreflexive", "Symmetric", "Asymmetric",
    "Transitive")} | {"FunctionalDataProperty": "FunctionalProperty"}
# A class or a data range that is made of a list.
LISTS = {"ObjectIntersectionOf": (f"{OWL}Class", "intersectionOf"),
         "ObjectUnionOf": (f"{OWL}Class", "unionOf"), "ObjectOneOf": (f"{OWL}Class", "oneOf"),
         "DataIntersectionOf": (f"{RDFS}Datatype", "intersectionOf"),
         "DataUnionOf": (f"{RDFS}Datatype", "unionOf"),
         "DataOneOf": (f"{RDFS}Datatype", "oneOf")}
COMPLEMENTS = {"ObjectComplementOf": (f"{OWL}Class", "complementOf"),
               "DataComplementOf": (f"{RDFS}Datatype", "datatypeComplementOf")}
VALUES = {"SomeValuesFrom": "someValuesFrom", "AllValuesFrom": "allValuesFrom",
          "HasValue": "hasValue"}
CARDINALITIES = {"MinCardinality": ("minCardinality", "minQualifiedCardinality"),
                 "MaxCardinality": ("maxCardinality", "maxQualifiedCardinality"),
                 "ExactCardinality": ("cardinality", "qualifiedCardinality")}

TOKEN = re.compile(r'''(?P<space>\s+|\#[^\n]*)
    |(?P<iri><[^<>\s]*>)
    |"(?P<text>(?:[^"\\]|\\["\\])*)"
    |(?P<mark>[()=]|\^\^)
    |@(?P<language>[A-Za-z0-9-]+)
    |(?P<name>[A-Za-z0-9_.-]*:?[A-Za-z0-9_.-]*)''', re.VERBOSE)


class Functional(Triples):
    """The graph of a document in functional syntax, by the tables of section 2 of the Mapping."""

    def __init__(self, content: bytes):
        super().__init__()
        self.prefixes = dict(STANDARD_PREFIXES)
        self.tokens = list(self.split(content.decode()))[::-1]
        while self.tokens[-1] == ("name", "Prefix"):
            self.prefix()
        ontology = self.expression()
        if self.tokens or ontology[0] != "Ontology":
            raise FactsError("the document is not one ontology")
        self.ontology(ontology[1:])

    @staticmethod
    def split(text: str):
        place = 0
        while place < len(text):
            found = TOKEN.match(text, place)
            if not found or not found.group():
                raise FactsError(f"cannot read {text[place:place + 20]!r}")
            place = found.end()
            if found.lastgroup != "space":
                yield found.lastgroup, found[found.lastgroup]

    def take(self, *wanted: str) -> str:
        """The value of the next token, which must have one of these kinds or values."""
        kind, value = self.tokens.pop()
        if kind not in wanted and value not in wanted:
            raise FactsError(f"{value!r} instead of {' or '.join(wanted)}")
        return value

    def prefix(self) -> None:
        self.take("Prefix"), self.take("(")
        name = self.take("name")
        self.take("=")
        address = self.take("iri")[1:-1]
        if not name.endswith(":") or self.prefixes.get(name, address) != address:
            raise FactsError(f"the prefix {name} is wrong or already has another meaning")
        self.prefixes[name] = address
        self.take(")")

    def expression(self):
        """A term as text, or a list of the name of a construct and what it holds."""
        kind, value = self.tokens.pop()
        following = self.tokens[-1] if self.tokens else ("", "")
        if kind == "iri":
            return iri(value[1:-1])
        if kind == "text":
            return self.literal(re.sub(r"\\(.)", r"\1", value))
        if value == "(" or (kind == "name" and ":" not in value and following[1] == "("):
            found = [value]  # The two lists of keys in HasKey have no name, only "(".
            if value != "(":
                self.take("(")
            while self.tokens and self.tokens[-1][1] != ")":
                found.append(self.expression())
            self.take(")")
            return found
        prefix, colon, local = value.partition(":")
        if kind == "name" and prefix + colon in self.prefixes:
            return iri(self.prefixes[prefix + colon] + local)
        if kind == "name" and value.isdigit():
            return value
        raise FactsError(f"{value!r} is not a term with a known prefix")

    def literal(self, text: str) -> str:
        if self.tokens[-1][0] == "language":
            return literal(text, None, self.take("language"))
        if self.tokens[-1][1] != "^^":
            return literal(text)
        self.take("^^")
        datatype = self.expression()
        if datatype == f"<{RDF}PlainLiteral>":
            raise FactsError("rdf:PlainLiteral is not read")
        return literal(text, datatype[1:-1])

    def ontology(self, parts: list) -> None:
        names = []
        while parts and isinstance(parts[0], str):
            names.append(parts.pop(0))
        if len(names) > 2:
            raise FactsError("the ontology has more than two names")
        ontology = names[0] if names else self.blank()
        self.typed(ontology, "Ontology")
        for version in names[1:]:
            self.owl(ontology, "versionIRI", version)
        for name, *operands in parts:
            if name == "Annotation":
                self.annotation(ontology, operands)
            else:
                self.axiom(name, operands)

    def typed(self, subject: str, name: str) -> None:
        self.add(subject, TYPE, f"<{OWL}{name}>")

    def owl(self, subject: str, name: str, value: str) -> None:
        self.add(subject, f"<{OWL}{name}>", value)

    def annotation(self, subject: str, operands: list) -> None:
        *nested, name, value = operands
        self.annotated(nested, "Annotation", subject, name, value)

    def annotated(self, annotations: list, kind: str, *triple: str) -> None:
        """A triple, and a node with its annotations if it has any (Mapping, table 2)."""
        self.add(*triple)
        if annotations:
            node = self.blank()
            self.typed(node, kind)
            for name, term in zip(("Source", "Property", "Target"), triple):
                self.owl(node, f"annotated{name}", term)
            for name, *operands in annotations:
                if name != "Annotation":
                    raise FactsError(f"{name} instead of an annotation")
                self.annotation(node, operands)

    def axiom(self, name: str, operands: list) -> None:
        annotations = []
        while operands[0][0] == "Annotation":
            annotations.append(operands.pop(0))
        if name == "Declaration":
            (kind, entity), = operands
            return self.annotated(annotations, "Axiom", entity, TYPE, f"<{OWL}{KINDS[kind]}>"
                                  if kind != "Datatype" else f"<{RDFS}Datatype>")
        if name == "SubObjectPropertyOf" and operands[0][0] == "ObjectPropertyChain":
            (_, *chain), parent = operands
            return self.annotated(annotations, "Axiom", parent, f"<{OWL}propertyChainAxiom>",
                                  self.list_of(chain))
        if name == "HasKey":
            of, *keys = operands
            keys = [key for part in keys for key in part[1:]]
            return self.annotated(annotations, "Axiom", self.term(of), f"<{OWL}hasKey>",
                                  self.list_of(keys))
        terms = [self.term(operand) for operand in operands]
        if name in PAIRS or name == "SubObjectPropertyOf":
            subject, value = terms
            triple = subject, f"<{PAIRS.get(name, f'{RDFS}subPropertyOf')}>", value
        elif name in CHARACTERISTICS:
            subject, = terms
            triple = subject, TYPE, f"<{OWL}{CHARACTERISTICS[name]}>"
        elif name == "ClassAssertion":
            of, individual = terms
            triple = individual, TYPE, of
        elif name in ("ObjectPropertyAssertion", "DataPropertyAssertion"):
            of, source, value = terms
            triple = source, of, value
        elif name in DIFFERENT and len(terms) == 2:
            triple = terms[0], f"<{OWL}{DIFFERENT[name][0]}>", terms[1]
        elif name == "DisjointUnion":
            triple = terms[0], f"<{OWL}disjointUnionOf>", self.list_of(terms[1:])
        elif annotations:
            raise FactsError(f"{name} with annotations is not read")
        else:
            return self.other_axiom(name, terms)
        return self.annotated(annotations, "Axiom", *triple)

    def other_axiom(self, name: str, terms: list[str]) -> None:
        """An axiom that is not one triple."""
        if name in CHAINS:
            for left, right in zip(terms, terms[1:]):
                self.owl(left, CHAINS[name], right)
        elif name in DIFFERENT:
            node, (_, kind, members) = self.blank(), DIFFERENT[name]
            self.typed(node, kind)
            self.owl(node, members, self.list_of(terms))
        elif name in ("NegativeObjectPropertyAssertion", "NegativeDataPropertyAssertion"):
            of, source, value = terms
            node = self.blank()
            self.typed(node, "NegativePropertyAssertion")
            self.owl(node, "sourceIndividual", source)
            self.owl(node, "assertionProperty", of)
            self.owl(node, "targetIndividual" if "Object" in name else "targetValue", value)
        else:
            raise FactsError(f"{name} is not read")

    def term(self, expression) -> str:
        """The name or the node of an expression."""
        if isinstance(expression, str):
            return expression
        name, *operands = expression
        node = self.blank()
        if name in LISTS or name in COMPLEMENTS:
            kind, link = (LISTS | COMPLEMENTS)[name]
            self.add(node, TYPE, f"<{kind}>")
            terms = [self.term(operand) for operand in operands]
            if name in COMPLEMENTS:
                value, = terms
                self.owl(node, link, value)
            else:
                self.owl(node, link, self.list_of(terms))
        elif name == "DatatypeRestriction":
            of, *facets = operands
            self.add(node, TYPE, f"<{RDFS}Datatype>")
            self.owl(node, "onDatatype", of)
            limits = []
            for facet, value in zip(facets[::2], facets[1::2], strict=True):
                limits.append(self.blank())
                self.add(limits[-1], facet, value)
            self.owl(node, "withRestrictions", self.list_of(limits))
        else:
            self.restriction(node, name, operands)
        return node

    def restriction(self, node: str, name: str, operands: list) -> None:
        kind = re.sub("^(Object|Data)", "", name)
        self.typed(node, "Restriction")
        if kind in CARDINALITIES:
            number, of, *qualifier = operands
            self.owl(node, "onProperty", self.term(of))
            self.owl(node, CARDINALITIES[kind][bool(qualifier)],
                     literal(number, f"{XSD}nonNegativeInteger"))
            if qualifier:
                value, = qualifier
                self.owl(node, "onClass" if name.startswith("Object") else "onDataRange",
                         self.term(value))
        elif name == "ObjectHasSelf":
            of, = operands
            self.owl(node, "onProperty", self.term(of))
            self.owl(node, "hasSelf", literal("true", f"{XSD}boolean"))
        elif kind in VALUES:
            of, value = operands
            self.owl(node, "onProperty", self.term(of))
            self.owl(node, VALUES[kind], self.term(value))
        else:
            raise FactsError(f"{name} is not read")
