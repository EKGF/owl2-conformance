"""Reads RDF with rdflib and writes N-Triples that are always the same.

rdflib gives blank nodes new names in every run. Here they are numbered in the order in which they first occur,
and the lines keep the order of the document.
"""
import rdflib
from rdflib import BNode, Graph, Literal, URIRef

TOOL = "rdflib"
VERSION = rdflib.__version__
# Keep the text of a literal: 01 must not become 1.
rdflib.NORMALIZE_LITERALS = False


class _Recorder(Graph):
    """A graph that remembers the order of its facts."""

    def __init__(self) -> None:
        super().__init__()
        self.order: dict[tuple, None] = {}

    def add(self, triple):
        self.order.setdefault(triple)
        return super().add(triple)


def _text(text: str) -> str:
    escapes = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t"}
    return "".join(escapes.get(c, c) for c in text)


def convert(source: str, syntax: str, base: str | None = None) -> str:
    """The facts of a document in N-Triples."""
    graph = _Recorder()
    graph.parse(data=source, format=syntax, publicID=base)
    names: dict[BNode, str] = {}

    def term(value) -> str:
        if isinstance(value, URIRef):
            return f"<{value}>"
        if isinstance(value, BNode):
            return names.setdefault(value, f"_:b{len(names)}")
        if isinstance(value, Literal):
            quoted = f'"{_text(str(value))}"'
            if value.language:
                return f"{quoted}@{value.language}"
            string = "http://www.w3.org/2001/XMLSchema#string"
            return f"{quoted}^^<{value.datatype}>" if value.datatype and str(value.datatype) != string else quoted
        raise TypeError(f"{value!r} has no place in N-Triples")

    return "".join(f"{term(s)} {term(p)} {term(o)} .\n" for s, p, o in graph.order)
