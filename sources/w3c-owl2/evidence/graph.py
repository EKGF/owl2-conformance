"""Reads RDF/XML documents into triples, and compares graphs that have blank nodes.

A term is a string: an IRI is `<...>` or has one of the PREFIXES, a blank node starts with `_:`, and
a literal is `"text"^^type`. A triple is a tuple of three terms.
"""
from pathlib import Path
from urllib.parse import urljoin
import xml.etree.ElementTree as ElementTree

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
XML = "{http://www.w3.org/XML/1998/namespace}"
PREFIXES = {RDF: "rdf:", "http://www.w3.org/2000/01/rdf-schema#": "rdfs:",
            "http://www.w3.org/2002/07/owl#": "owl:", "http://www.w3.org/2001/XMLSchema#": "xsd:"}


def is_blank(term: str) -> bool:
    return term.startswith("_:")


def is_literal(term: str) -> bool:
    return term.startswith('"')


def short(iri: str) -> str:
    for namespace, prefix in PREFIXES.items():
        if iri.startswith(namespace):
            return prefix + iri.removeprefix(namespace)
    return f"<{iri}>"


class Reader:
    """The triples of one RDF/XML document. It refuses the forms that the cases do not use."""

    def __init__(self, path: Path, address: str):
        self.triples, self.blanks, self.path = [], 0, path
        root = ElementTree.parse(path).getroot()
        if root.tag != f"{{{RDF}}}RDF":
            raise ValueError(f"{path} does not start with rdf:RDF")
        base, language = self.scope(root, address, "")
        for element in root:
            self.node(element, base, language)
        self.triples = list(dict.fromkeys(self.triples))

    @staticmethod
    def scope(element, base: str, language: str) -> tuple[str, str]:
        base = urljoin(base, element.get(f"{XML}base", base))
        return base.partition("#")[0], element.get(f"{XML}lang", language)

    def blank(self) -> str:
        self.blanks += 1
        return f"_:g{self.blanks}"

    @staticmethod
    def name(tag: str) -> str:
        return short(tag[1:].replace("}", ""))

    @staticmethod
    def address(base: str, reference: str) -> str:
        return short(urljoin(base, reference) if reference else base)

    @staticmethod
    def literal(text: str, kind: str | None, language: str) -> str:
        if kind is None and language:
            return f'"{text}"@{language.lower()}'
        return f'"{text}"^^{kind or "xsd:string"}'

    def attributes(self, element, *known) -> tuple[dict[str, str], dict[str, str]]:
        """The attributes of RDF/XML itself, and those that stand for a property."""
        own, others = {}, {}
        for key, value in element.attrib.items():
            if key.startswith(f"{{{RDF}}}") and key.removeprefix(f"{{{RDF}}}") in known:
                own[key.removeprefix(f"{{{RDF}}}")] = value
            elif key.startswith("{") and not key.startswith((XML, f"{{{RDF}}}")):
                others[key] = value
            elif not key.startswith(XML):
                raise ValueError(f"{self.path}: {element.tag} has the unknown attribute {key}")
        return own, others

    def node(self, element, base: str, language: str) -> str:
        base, language = self.scope(element, base, language)
        own, others = self.attributes(element, "about", "ID", "nodeID", "type")
        if "about" in own:
            subject = self.address(base, own["about"])
        elif "ID" in own:
            subject = self.address(base, f"#{own['ID']}")
        else:
            subject = f"_:n{own['nodeID']}" if "nodeID" in own else self.blank()
        if element.tag != f"{{{RDF}}}Description":
            self.triples.append((subject, "rdf:type", self.name(element.tag)))
        if "type" in own:
            self.triples.append((subject, "rdf:type", self.address(base, own["type"])))
        for key, value in others.items():
            self.triples.append((subject, self.name(key), self.literal(value, None, language)))
        for child in element:
            self.property(subject, child, base, language)
        return subject

    def property(self, subject: str, element, base: str, language: str) -> None:
        base, language = self.scope(element, base, language)
        own, others = self.attributes(element, "resource", "nodeID", "datatype", "parseType")
        name = self.name(element.tag)
        if others or name == "rdf:li" or len(own) > 1:
            raise ValueError(f"{self.path}: {name} has a form that this reader does not know")
        match own.get("parseType"):
            case "Collection":
                value = self.collection([self.node(child, base, language) for child in element])
            case "Resource":
                value = self.blank()
                for child in element:
                    self.property(value, child, base, language)
            case None if "resource" in own:
                value = self.address(base, own["resource"])
            case None if "nodeID" in own:
                value = f"_:n{own['nodeID']}"
            case None if len(element) == 1 and not own:
                value = self.node(element[0], base, language)
            case None if not len(element):
                kind = self.address(base, own["datatype"]) if "datatype" in own else None
                value = self.literal(element.text or "", kind, language)
            case _:
                raise ValueError(f"{self.path}: {name} has a form that this reader does not know")
        self.triples.append((subject, name, value))

    def collection(self, items: list[str]) -> str:
        cells = [self.blank() for _ in items] + ["rdf:nil"]
        for cell, item, rest in zip(cells, items, cells[1:]):
            self.triples += [(cell, "rdf:first", item), (cell, "rdf:rest", rest)]
        return cells[0]


def components(triples: list) -> list[list]:
    """Groups of triples that share blank nodes. A triple without one is a group of its own."""
    parent: dict[str, str] = {}

    def root(term):
        while parent.setdefault(term, term) != term:
            term = parent[term]
        return term
    for subject, _, value in triples:
        if is_blank(subject) and is_blank(value):
            parent[root(subject)] = root(value)
    groups = {}
    for triple in triples:
        blanks = [term for term in (triple[0], triple[2]) if is_blank(term)]
        groups.setdefault(root(blanks[0]) if blanks else triple, []).append(triple)
    return list(groups.values())


def instance(goal: list, facts, found: dict | None = None) -> dict | None:
    """What the blank nodes of the goal can stand for, so that each triple is one of the facts."""
    found = found or {}
    if not goal:
        return found
    terms = [tuple(found.get(term, term) for term in triple) for triple in goal]
    # The nodes that were found may be blank nodes of the facts, so remember which are still open.
    still_open = [tuple(is_blank(term) and term not in found for term in triple) for triple in goal]
    number = min(range(len(goal)), key=lambda i: sum(still_open[i]))
    (subject, name, value), (open_subject, _, open_value) = terms[number], still_open[number]
    rest = goal[:number] + goal[number + 1:]
    for x, p, y in facts:
        if p != name or not (open_subject or x == subject) or not (open_value or y == value):
            continue
        if open_subject and open_value and subject == value and x != y:
            continue
        more = ({subject: x} if open_subject else {}) | ({value: y} if open_value else {})
        result = instance(rest, facts, found | more)
        if result is not None:
            return result
    return None
