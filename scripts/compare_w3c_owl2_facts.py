"""Compare the N-Triples of suites/w3c-owl2 with what rdflib reads from the original documents.

    uv run --no-project --with rdflib==7.6.0 python -I scripts/compare_w3c_owl2_facts.py

rdflib shares no code with w3c_owl2_facts.py. Two graphs are the same if only the names of their
blank nodes differ. rdflib reads no functional syntax, so such a document is compared with the
RDF/XML or the Turtle of the same ontology, where the suite has one.

The script knows where rdflib or W3C's own files differ, and why. It fails on any other
difference, and also when one of these goes away.
"""
from collections import Counter
import json
from pathlib import Path
import sys
from urllib.parse import urljoin
import xml.etree.ElementTree as ElementTree

import rdflib
from rdflib.compare import isomorphic

SUITE = Path(__file__).resolve().parents[1] / "suites/w3c-owl2"
# Keep the text of a literal: "01" must not become "1".
rdflib.NORMALIZE_LITERALS = False

# rdflib keeps rdf:datatype="/2001/XMLSchema#int" as it is. RDF/XML, section 2.14: "The base URI
# applies to all RDF/XML attributes that deal with RDF URI references which are rdf:about,
# rdf:resource, rdf:ID and rdf:datatype."
DATATYPES = {f"WebOnt-description-logic-{number}/premise" for number in (
    *range(601, 607), *range(608, 618), *range(623, 635), *range(641, 645),
    646, 650, 661, 665, 667)}
# rdflib keeps the order of XML attributes. RDF/XML, section 7.2.17, asks for Exclusive XML
# Canonicalization, which sorts them.
XML_LITERALS = {f"WebOnt-miscellaneous-{number}/premise" for number in (202, 203)}
# W3C's two documents do not say the same. Each of these has an erratum on its `same` check.
W3C = {"New-Feature-Keys-007/premise-fs", "New-Feature-Keys-007/nonconclusion-fs",
       "New-Feature-ObjectPropertyChain-001/conclusion-fs",
       "New-Feature-Rational-002/premise-fs", "New-Feature-Rational-003/premise-fs"}
# The same ontology, but W3C's RDF/XML has the two individuals of DifferentIndividuals in the
# other order. The order means nothing in OWL, but the triple is another one.
ORDER = {"New-Feature-ObjectQCR-001/premise-fs"}


def graph(document: dict, repair: bool = False) -> rdflib.Graph:
    found = rdflib.Graph().parse(SUITE / document["path"], format=document["media_type"],
                                 publicID=document["base"])
    result = rdflib.Graph()
    for subject, name, value in found:
        if isinstance(value, rdflib.Literal) and value.datatype:
            value = literal(value, document["base"] if repair else None)
        result.add((subject, name, value))
    return result


def literal(value: rdflib.Literal, base: str | None) -> rdflib.Literal:
    """RDF 1.1: "a" and "a"^^xsd:string are the same. With a base, also repair what rdflib does."""
    text, datatype = str(value), value.datatype
    if base:
        datatype = rdflib.URIRef(urljoin(base, datatype))
        if datatype == rdflib.RDF.XMLLiteral:
            text = ElementTree.canonicalize(f"<x>{text}</x>", with_comments=True)[3:-4]
    return rdflib.Literal(text, datatype=None if datatype == rdflib.XSD.string else datatype)


def main() -> int:
    index = json.loads((SUITE / "index.json").read_bytes())
    counts, different, failed = Counter(), set(), []
    for case in index["cases"]:
        documents = {document["name"]: document for document in case["documents"]}
        for facts in documents.values():
            if facts["media_type"] != "application/n-triples":
                continue
            name = facts["derived_from"]["document"]
            original, ours = documents[name], graph(facts)
            lines = (SUITE / facts["path"]).read_bytes().count(b"\n")
            if len(ours) != lines:
                failed.append(f"{case['id']}/{name}: {lines} lines, {len(ours)} triples")
            if original["media_type"] == "text/owl-functional":
                other = documents.get(name.removesuffix("-fs") if name.endswith("-fs")
                                      else f"{name}-ttl")
                if not other:
                    counts["nothing to compare with"] += 1
                    continue
                counts["functional syntax"] += 1
            else:
                other = original
                counts["RDF/XML"] += 1
            if isomorphic(ours, graph(other)):
                continue
            different.add(f"{case['id']}/{name}")
            if other is original and not isomorphic(ours, graph(other, repair=True)):
                failed.append(f"{case['id']}/{name}: also differs after the repair")
    known = DATATYPES | XML_LITERALS | W3C | ORDER
    failed += [f"{name}: a new difference" for name in sorted(different - known)]
    failed += [f"{name}: no longer different" for name in sorted(known - different)]
    print("\n".join(failed), file=sys.stderr)
    print(f"rdflib {rdflib.__version__}: {dict(counts)}, {len(different)} known differences, "
          f"{len(failed)} mistakes")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
