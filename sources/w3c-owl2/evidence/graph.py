"""Reads the RDF/XML documents of the seven cases into triples."""
from pathlib import Path
import re
from urllib.parse import urljoin
import xml.etree.ElementTree as ElementTree

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
PREFIXES = {RDF: "rdf:", "http://www.w3.org/2000/01/rdf-schema#": "rdfs:",
            "http://www.w3.org/2002/07/owl#": "owl:", "http://www.w3.org/2001/XMLSchema#": "xsd:"}


class Graph:
    """The triples of one RDF/XML document, for the few forms of RDF/XML that the cases use.

    A name is the last part of its IRI, or has a prefix. A blank node starts with "?".
    """

    def __init__(self, path: Path):
        self.triples, self.blanks, self.names = [], 0, {}
        root = ElementTree.parse(path).getroot()
        self.base = root.get("{http://www.w3.org/XML/1998/namespace}base")
        for element in root:
            self.node(element)

    def name(self, iri: str) -> str:
        for namespace, prefix in PREFIXES.items():
            if iri.startswith(namespace):
                return prefix + iri.removeprefix(namespace)
        name = re.split("[#/]", iri)[-1]
        if self.names.setdefault(name, iri) != iri:
            raise ValueError(f"{iri} and {self.names[name]} would get the same name")
        return name

    def blank(self) -> str:
        self.blanks += 1
        return f"?{self.blanks}"

    @staticmethod
    def attributes(element, *allowed) -> dict[str, str]:
        found = {key.removeprefix(f"{{{RDF}}}"): value for key, value in element.attrib.items()}
        if not found.keys() <= set(allowed) or len(found) > 1:
            raise ValueError(f"{element.tag} has attributes that this reader does not know: {found}")
        return found

    def node(self, element) -> str:
        found = self.attributes(element, "about", "ID", "nodeID")
        if "nodeID" in found:
            subject = f"?_{found['nodeID']}"
        elif found:
            reference = found["about"] if "about" in found else f"#{found['ID']}"
            subject = self.name(urljoin(self.base, reference))
        else:
            subject = self.blank()
        kind = self.name(element.tag[1:].replace("}", ""))
        if kind != "rdf:Description":
            self.triples.append((subject, "rdf:type", kind))
        for child in element:
            self.triples.append((subject, self.name(child.tag[1:].replace("}", "")),
                                 self.value(child)))
        return subject

    def value(self, element):
        found = self.attributes(element, "resource", "datatype", "parseType")
        if "resource" in found:
            return self.name(urljoin(self.base, found["resource"]))
        if found.get("parseType") == "Collection":
            return self.collection([self.node(child) for child in element])
        if len(element) == 1 and not found:
            return self.node(element[0])
        if len(element) or "parseType" in found:
            raise ValueError(f"{element.tag} has a form that this reader does not know")
        number = "datatype" in found and self.name(found["datatype"]) in (
            "xsd:int", "xsd:nonNegativeInteger")
        if "datatype" in found and not number:
            raise ValueError(f"this reader does not know the datatype {found['datatype']}")
        return "lit", int(element.text) if number else element.text

    def collection(self, items: list) -> str:
        cells = [self.blank() for _ in items] + ["rdf:nil"]
        for cell, item, rest in zip(cells, items, cells[1:]):
            self.triples += [(cell, "rdf:first", item), (cell, "rdf:rest", rest)]
        return cells[0]
