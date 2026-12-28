"""Split W3C's archive of the approved OWL 2 test cases into one file per document.

    python3 -I scripts/split_w3c_owl2.py            write suites/w3c-owl2 again
    python3 -I scripts/split_w3c_owl2.py --check    compare it with the archive, write nothing

The archive stays as it is. Everything in the suite comes from the archive, its licence and
sources/w3c-owl2 (README, notice, errata, documents in Turtle), so the same input gives the
same bytes. Each document that can be read also gets a version in N-Triples, by w3c_owl2_facts.py.
"""
import argparse
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import xml.etree.ElementTree as ElementTree

ROOT = Path(__file__).resolve().parents[1]
# `python3 -I` does not look beside this file for modules.
sys.path.insert(0, str(ROOT / "scripts"))
from w3c_owl2_facts import FactsError, Functional, RdfXml  # noqa: E402

ARCHIVE = ROOT / "corpus/owl2-testcases-all.rdf"
ARCHIVE_SHA256 = "6236dab71c2264903131042808e79e4aa41afab528f7cf6e633d2e3926b89b04"
ARCHIVE_IRI = "https://www.w3.org/2009/11/owl-test/approved/all.rdf"
RETRIEVED = "2026-12-19"
LICENCE_IRI = "https://www.w3.org/copyright/document-license-2023/"
SOURCES = ROOT / "sources/w3c-owl2"
SUITE = ROOT / "suites/w3c-owl2"
# The documents in Turtle were written by hand for inference-engine, in this commit.
BY_HAND = ("by hand, for https://github.com/legra-ai/inference-engine",
           "545387f9092d035694df7e233949267e01694f82")
# Raise the version when the script gives other bytes.
BY_SCRIPT = ("owl2-conformance scripts/w3c_owl2_facts.py", "1")

RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
OWL = "{http://www.w3.org/2002/07/owl#}"
TEST_IRI = "http://www.w3.org/2007/OWL/testOntology#"
TEST = f"{{{TEST_IRI}}}"
XML_BASE = "{http://www.w3.org/XML/1998/namespace}base"
MAX_PATH = 120
SAFE_PATH = re.compile(r"[A-Za-z0-9._/-]+")


class SplitError(Exception):
    """The archive or a source is not what this script expects."""


@dataclass(frozen=True)
class Syntax:
    """A syntax of ontology documents, in the archive or in a derived document."""

    prefix: str
    suffix: str
    extension: str
    media_type: str
    profile: str


RDF_XML = Syntax("rdfXml", "", "rdf", "application/rdf+xml", "rdf11-xml")
FUNCTIONAL = Syntax("fs", "-fs", "ofn", "text/owl-functional", "owl2-functional")
TURTLE = Syntax("", "-ttl", "derived.ttl", "text/turtle", "rdf11-turtle")
N_TRIPLES = Syntax("", "-nt", "derived.nt", "application/n-triples", "rdf11-n-triples")
# Every OWL 2 tool must read RDF/XML (Conformance, section 2.1), so it comes first.
ARCHIVE_SYNTAXES = (RDF_XML, FUNCTIONAL)
NORMATIVE = {RDF_XML: "RDFXML", FUNCTIONAL: "FUNCTIONAL"}

ROLES = {"premise": "PremiseOntology", "conclusion": "ConclusionOntology",
         "nonconclusion": "NonConclusionOntology"}
# Test type, kind of check, role of the goal.
LOGIC = (("ConsistencyTest", "consistent", None), ("InconsistencyTest", "inconsistent", None),
         ("PositiveEntailmentTest", "entails", "conclusion"),
         ("NegativeEntailmentTest", "not-entails", "nonconclusion"))
# The kind that is right where a check is wrong. No kind says that two documents differ.
CORRECTED = {"consistent": "inconsistent", "inconsistent": "consistent", "entails": "not-entails",
             "not-entails": "entails", "member": "not-member", "not-member": "member",
             "read": "refuse", "same": None}
# Property and value of a label, and its token in conformance-profiles.
PROFILES = (("species", "FULL", "owl2-full"), ("species", "DL", "owl2-dl"),
            ("profile", "EL", "owl2-el"), ("profile", "QL", "owl2-ql"),
            ("profile", "RL", "owl2-rl"))
SEMANTICS = (("semantics", "DIRECT", "owl2-direct-semantics"),
             ("semantics", "RDF-BASED", "owl2-rdf-based-semantics"))


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def plain(text: str) -> str:
    """A description on one line, without the few XHTML tags that some have."""
    return " ".join(re.sub(r"</?[A-Za-z][^<>]*>", "", text).split())


class Node:
    """One element of the archive with its properties."""

    def __init__(self, element: ElementTree.Element):
        self.iri = element.get(f"{RDF}about")
        self.properties: dict[str, list[str]] = {}
        for child in element:
            value = child.get(f"{RDF}resource")
            self.properties.setdefault(child.tag, []).append(
                (child.text or "") if value is None else value)

    def all(self, name: str) -> list[str]:
        return self.properties.get(f"{TEST}{name}", [])

    def one(self, name: str) -> str:
        values = self.all(name)
        if len(values) != 1:
            raise SplitError(f"{self.iri} has {len(values)} values of {name}, not 1")
        return values[0]

    def ontology(self, syntax: Syntax, role: str) -> str | None:
        name = f"{syntax.prefix}{role}"
        return self.one(name) if self.all(name) else None


@dataclass
class Document:
    """One file of the suite."""

    name: str
    syntax: Syntax
    path: str
    base: str | None
    content: bytes
    derived_from: str | None = None
    made: tuple[str, str] | None = None

    @classmethod
    def original(cls, name: str, syntax: Syntax, stem: str, text: str,
                 address: str | None = None) -> "Document":
        """A document of the archive. Its base is the address it had, without a fragment."""
        if syntax is RDF_XML and address is None:
            address = ElementTree.fromstring(text).get(XML_BASE)
        base = (address or ARCHIVE_IRI).partition("#")[0]
        return cls(name, syntax, f"{stem}.{syntax.extension}", base, text.encode())

    def declared_encoding(self) -> str | None:
        found = re.match(rb"<\?xml[^>]*?encoding\s*=\s*[\"']([^\"']+)", self.content)
        return found.group(1).decode() if found else None

    def imports(self) -> list[str]:
        if self.syntax is not RDF_XML:
            if re.search(rb"\bImport\s*\(|owl:imports", self.content):
                raise SplitError(f"{self.path} imports, which is only read in RDF/XML")
            return []
        root = ElementTree.fromstring(self.content)
        return [e.attrib[f"{RDF}resource"] for e in root.iter(f"{OWL}imports")]

    def facts(self, folder: str) -> "Document":
        """The RDF graph of an original document, in N-Triples."""
        try:
            graph = (RdfXml(self.content, self.base) if self.syntax is RDF_XML
                     else Functional(self.content))
        except FactsError as error:
            raise SplitError(f"{self.path}: {error}") from error
        return Document(f"{self.name}{N_TRIPLES.suffix}", N_TRIPLES,
                        f"{folder}/{self.name}.{N_TRIPLES.extension}", None,
                        graph.text().encode(), self.name, BY_SCRIPT)

    def index(self) -> dict:
        derived = self.derived_from and {
            "document": self.derived_from, "part": None,  # Always the whole document.
            "tool": self.made[0], "version": self.made[1]}
        return {"name": self.name, "path": self.path, "media_type": self.syntax.media_type,
                "base": self.base, "declared_encoding": self.declared_encoding(),
                "sha256": sha256(self.content), "derived_from": derived}


@dataclass
class Case:
    """One test case: its labels, documents and checks."""

    node: Node
    denied: set[tuple[str, str]]
    roles: dict[str, list[Document]] = field(default_factory=dict)
    imported: list[Document] = field(default_factory=list)
    addresses: dict[str, str] = field(default_factory=dict)
    facts: dict[str, Document] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.name = self.node.one("identifier")
        self.id = re.sub(r"[^A-Za-z0-9._-]+", "-", self.name)
        if self.node.one("status") != f"{TEST_IRI}Approved":
            raise SplitError(f"{self.id} is not approved")
        self.types = {t.removeprefix(TEST_IRI) for t in self.node.properties[f"{RDF}type"]}
        self.labels = {token: self.label(name, value)
                       for name, value, token in PROFILES + SEMANTICS}

    def label(self, name: str, value: str) -> bool:
        """Conformance, sections 3.2.4 to 3.2.6: a label is stated or denied, never left out."""
        stated = f"{TEST_IRI}{value}" in self.node.all(name)
        if stated == ((name, value) in self.denied):
            raise SplitError(f"{self.id}: {name} {value} must be either stated or denied")
        return stated

    def tokens(self, labels: tuple) -> list[str]:
        return [token for _, _, token in labels if self.labels[token]]

    def add_documents(self, others: dict[str, Node], derived: dict[str, bytes]) -> None:
        folder = f"cases/{self.id}"
        normative = {iri.removeprefix(TEST_IRI) for iri in self.node.all("normativeSyntax")}
        for role, suffix in ROLES.items():
            texts = {s: self.node.ontology(s, suffix) for s in ARCHIVE_SYNTAXES}
            found = [s for s in ARCHIVE_SYNTAXES if texts[s] is not None]
            for syntax in found:
                # The first one is the normative document; the others are named by syntax.
                name = f"{role}{syntax.suffix}" if self.roles.get(role) else role
                if NORMATIVE[syntax] not in normative:
                    raise SplitError(f"{self.id}: the {role} in {syntax.prefix} is not normative")
                self.roles.setdefault(role, []).append(
                    Document.original(name, syntax, f"{folder}/{role}", texts[syntax]))
        if self.id in derived:
            premise = self.roles["premise"][0]
            self.roles["premise"].append(Document(
                f"premise{TURTLE.suffix}", TURTLE, f"{folder}/premise.{TURTLE.extension}",
                premise.base, derived.pop(self.id), premise.name, BY_HAND))
        for number, iri in enumerate(sorted(self.node.all("importedOntology")), 1):
            address = others[iri].one("importedOntologyIRI")
            text = others[iri].ontology(RDF_XML, "InputOntology")
            if text is None:
                raise SplitError(f"{iri} has no document in RDF/XML")
            name = f"import-{number}"
            self.imported.append(
                Document.original(name, RDF_XML, f"{folder}/{name}", text, address))
        self.resolve_imports()

    def resolve_imports(self) -> None:
        """Find each import in the case: an imported document may import the premise again."""
        first = [documents[0] for documents in self.roles.values()]
        known = {d.base: d.name for d in reversed(self.imported + first)}
        for document in self.documents():
            for iri in document.imports():
                if iri not in known:
                    raise SplitError(f"{self.id} does not have the import {iri}")
                self.addresses[iri] = known[iri]

    def documents(self) -> list[Document]:
        """The documents that the checks can name: all but those in N-Triples."""
        return [d for documents in self.roles.values() for d in documents] + self.imported

    def add_facts(self, refused: set[str]) -> None:
        """Each original in N-Triples too, unless it is wrong and a reader must refuse it."""
        for document in self.documents():
            if document.derived_from is None and f"{self.id}/read-{document.name}" not in refused:
                self.facts[document.name] = document.facts(f"cases/{self.id}")

    def files(self) -> list[Document]:
        """All documents, those in N-Triples directly after their originals."""
        return [d for document in self.documents()
                for d in (document, self.facts.get(document.name)) if d]

    def checks(self) -> list[dict]:
        profiles, semantics = self.tokens(PROFILES), self.tokens(SEMANTICS)
        checks = []

        def add(name: str, kind: str, fields: dict, profiles: list, semantics: list) -> None:
            checks.append({"id": f"{self.id}/{name}", "kind": kind, **fields,
                           "profiles": profiles, "semantics": semantics,
                           "recognized_datatypes": None,  # OWL 2 fixes its datatypes itself.
                           "errata": [], "corrected": None})

        for test_type, kind, goal in LOGIC:
            if test_type in self.types:
                add(kind, kind, {**self.choice("premise", "premise"),
                                 **(self.choice("goal", goal) if goal else {})},
                    profiles, semantics)
        originals = [d for d in self.documents() if d.derived_from is None]
        for document in originals:
            add(f"read-{document.name}", "read", {"document": document.name},
                [document.syntax.profile], [])
        for role, documents in self.roles.items():
            same = [d for d in documents if d.derived_from is None]
            if len(same) > 1:
                add(f"same-{role}", "same", {"documents": [d.name for d in same]},
                    [d.syntax.profile for d in same], [])
        # A label is asked of the normative documents; `same` asks about the alternatives.
        normative = [ds[0].name for ds in self.roles.values()] + [d.name for d in self.imported]
        for _, _, token in PROFILES:
            kind = "member" if self.labels[token] else "not-member"
            add(f"{kind}-{token}", kind,
                {"documents": normative, "profile": token}, [token], [])
        return checks

    def choice(self, key: str, role: str) -> dict:
        first, *others = self.roles[role]
        return {key: first.name, f"{key}_alternatives": [d.name for d in others]}

    def index(self) -> dict:
        descriptions = [plain(text) for text in self.node.all("description")]
        return {"id": self.id, "name": self.name, "iri": self.node.iri,
                "title": " ".join(descriptions) or self.name,
                "origin": "w3c-approved", "documents": [d.index() for d in self.files()],
                "imports": [{"iri": iri, "document": self.addresses[iri], "reason": None}
                            for iri in sorted(self.addresses)],
                "checks": self.checks()}


def read_cases(archive: bytes, refused: set[str]) -> list[Case]:
    if sha256(archive) != ARCHIVE_SHA256:
        raise SplitError(f"the archive has SHA-256 {sha256(archive)}, not {ARCHIVE_SHA256}")
    elements = ElementTree.fromstring(archive)
    denied: dict[str, set[tuple[str, str]]] = {}
    for element in elements.iter(f"{OWL}NegativePropertyAssertion"):
        source, name, value = (element.find(f"{OWL}{part}").get(f"{RDF}resource") for part in
                               ("sourceIndividual", "assertionProperty", "targetIndividual"))
        denied.setdefault(source, set()).add(
            (name.removeprefix(TEST_IRI), value.removeprefix(TEST_IRI)))
    others = {node.iri: node for node in map(Node, elements.iter(f"{OWL}Thing"))}
    derived = {path.stem: path.read_bytes() for path in (SOURCES / "derived").glob("*.ttl")}
    cases = [Case(node, denied.get(node.iri, set()))
             for node in map(Node, elements.iter(f"{TEST}TestCase"))]
    for case in cases:
        case.add_documents(others, derived)
        case.add_facts(refused)
    if derived:
        raise SplitError(f"derived documents without a case: {sorted(derived)}")
    return sorted(cases, key=lambda case: case.id)


def split_check(case: dict, check: dict, semantics: str) -> dict:
    """The half of a check for one semantics. The check itself keeps the other semantics."""
    if semantics not in check["semantics"] or len(check["semantics"]) < 2:
        raise SplitError(f"{check['id']} cannot be split for {semantics}")
    check["semantics"] = [other for other in check["semantics"] if other != semantics]
    suffix = semantics.removeprefix("owl2-").removesuffix("-semantics")
    half = {**check, "id": f"{check['id']}-{suffix}", "semantics": [semantics], "errata": []}
    case["checks"].insert(case["checks"].index(check) + 1, half)
    return half


def add_errata(cases: list[dict], errata: list[dict]) -> list[dict]:
    """Give each check its errata, and the kind that is right instead.

    An erratum that names a semantics is about that semantics only, so its checks are split first.
    All others name a check as it is after that. An erratum that names an unknown check, or a kind
    that cannot be right, is refused.
    """
    checks = {check["id"]: (case, check) for case in cases for check in case["checks"]}

    def find(name: str, erratum: dict) -> tuple[dict, dict]:
        if name not in checks:
            raise SplitError(f"the erratum {erratum['id']} names the unknown check {name}")
        return checks[name]

    for erratum in sorted(errata, key=lambda erratum: "semantics" not in erratum):
        for name, corrected in erratum["checks"].items():
            case, check = find(name, erratum)
            if "semantics" in erratum:
                check = split_check(case, check, erratum["semantics"])
                checks[check["id"]] = case, check
            if corrected not in (None, CORRECTED.get(check["kind"])):
                raise SplitError(f"{name} is {check['kind']}, so {corrected} cannot be right")
            if check["errata"] and check["corrected"] != corrected:
                raise SplitError(f"the errata of {name} do not agree on what is right")
            check["errata"].append(erratum["id"])
            check["corrected"] = corrected
    return [{key: erratum[key] for key in ("id", "class", "reason", "reference")}
            for erratum in sorted(errata, key=lambda erratum: erratum["id"])]


def authors(cases: list[Case]) -> str:
    lines = ["The authors of the test cases, as the archive of W3C names them.", ""]
    for case in cases:
        name = "" if case.name == case.id else f" ({case.name})"
        lines.append(f"{case.id}{name}: {', '.join(case.node.all('creator'))}")
    return "\n".join(lines) + "\n"


def licence() -> bytes:
    """The licence text that is beside the archive, without the notice for that one file."""
    _, _, text = (ROOT / "corpus/LICENSE").read_text(encoding="utf-8").partition("-" * 74 + "\n\n")
    if not text.startswith("W3C Document License - 2023 version"):
        raise SplitError("corpus/LICENSE does not have the licence text where it was")
    return text.encode()


def build(archive: bytes) -> dict[str, bytes]:
    """All files of the suite by path."""
    errata = json.loads((SOURCES / "errata.json").read_text(encoding="utf-8"))
    refused = {name for erratum in errata for name, corrected in erratum["checks"].items()
               if corrected == "refuse"}
    cases = read_cases(archive, refused)
    indexed = [case.index() for case in cases]
    index = {
        "format": 1,
        "suite": {"id": "w3c-owl2-2009", "title": "Approved W3C test cases of OWL 2",
                  "source": ARCHIVE_IRI, "retrieved": RETRIEVED, "licence": LICENCE_IRI,
                  "archive": {"file": ARCHIVE.name, "sha256": ARCHIVE_SHA256}},
        "cases": indexed, "errata": add_errata(indexed, errata)}
    files = {"index.json": (json.dumps(index, indent=2, ensure_ascii=False) + "\n").encode(),
             "README.md": (SOURCES / "README.md").read_bytes(),
             "NOTICE.txt": (SOURCES / "NOTICE.txt").read_bytes(), "LICENSE": licence(),
             "AUTHORS.txt": authors(cases).encode()}
    others = len(files)
    documents = [document for case in cases for document in case.files()]
    files |= {document.path: document.content for document in documents}
    if len({path.lower() for path in files}) != len(documents) + others:
        raise SplitError("two files have the same path, or paths that differ only in case")
    if len({case.id.lower() for case in cases}) != len(cases):
        raise SplitError("two cases have the same id, or ids that differ only in case")
    for path in files:
        if len(path) > MAX_PATH or not SAFE_PATH.fullmatch(path):
            raise SplitError(f"{path} is not a safe path")
    return files


def differences(files: dict[str, bytes], folder: Path) -> list[str]:
    found = {path.relative_to(folder).as_posix(): path
             for path in folder.rglob("*") if not path.is_dir()}
    return ([f"missing: {path}" for path in sorted(files.keys() - found.keys())]
            + [f"left over: {path}" for path in sorted(found.keys() - files.keys())]
            + [f"different: {path}" for path in sorted(files.keys() & found.keys())
               if files[path] != found[path].read_bytes()])


def write(files: dict[str, bytes], folder: Path) -> None:
    """Write the suite; only the folder of the cases is emptied first."""
    shutil.rmtree(folder / "cases", ignore_errors=True)
    for path, content in files.items():
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("--check", action="store_true", help="compare, write nothing")
    check = parser.parse_args().check
    try:
        files = build(ARCHIVE.read_bytes())
    except SplitError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if not check:
        write(files, SUITE)
    found = differences(files, SUITE)
    for line in found:
        print(line, file=sys.stderr)
    print(f"{len(files)} files, {sum(map(len, files.values()))} bytes, {len(found)} differences")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
