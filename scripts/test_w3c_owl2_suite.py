"""Check suites/w3c-owl2: the split gives the same bytes, and the index says what W3C says."""
from collections import Counter
import hashlib
import html
import importlib.util
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "suites/w3c-owl2"
LOGIC = ("consistent", "inconsistent", "entails", "not-entails")
TOP = {"index.json", "README.md", "NOTICE.txt", "LICENSE", "AUTHORS.txt"}

# `python3 -I` does not look beside this file for modules.
sys.dont_write_bytecode = True
SPEC = importlib.util.spec_from_file_location("split_w3c_owl2", ROOT / "scripts/split_w3c_owl2.py")
split = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = split
SPEC.loader.exec_module(split)

ARCHIVE = split.ARCHIVE.read_bytes()
facts = sys.modules["w3c_owl2_facts"]

N_TRIPLES = "application/n-triples"
INDEX = json.loads((SUITE / "index.json").read_bytes())
CASES = {case["id"]: case for case in INDEX["cases"]}
CHECKS = {check["id"]: check for case in INDEX["cases"] for check in case["checks"]}


def documents(case: dict) -> dict[str, dict]:
    return {document["name"]: document for document in case["documents"]}


def text(document: dict) -> str:
    return (SUITE / document["path"]).read_bytes().decode("utf-8")


def logic_checks(*wanted: str) -> list[dict]:
    """The logic checks that have all these profiles and semantics."""
    return [check for check in CHECKS.values() if check["kind"] in LOGIC
            and set(wanted) <= {*check["profiles"], *check["semantics"]}]


def logic(*wanted: str) -> Counter:
    """The same by kind, as W3C counts them: a check that was split by semantics counts once."""
    return Counter(kind for _, kind in {(check["id"].partition("/")[0], check["kind"])
                                        for check in logic_checks(*wanted)})


def rebuild(archive: bytes) -> dict[str, bytes]:
    """The split of a changed archive, with the checksum of that archive."""
    with mock.patch.object(split, "ARCHIVE_SHA256", hashlib.sha256(archive).hexdigest()):
        return split.build(archive)


class SplitTests(unittest.TestCase):
    def test_splitting_again_gives_the_same_bytes(self):
        files = split.build(ARCHIVE)
        self.assertEqual(split.differences(files, SUITE), [])
        self.assertEqual(split.build(ARCHIVE), files)
        with tempfile.TemporaryDirectory() as folder:
            split.write(files, Path(folder))
            self.assertEqual(split.differences(files, Path(folder)), [])

    def test_a_changed_missing_or_extra_file_is_a_difference(self):
        files = split.build(ARCHIVE)
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            split.write(files, folder)
            (folder / "LICENSE").unlink()
            (folder / "NOTICE.txt").write_text("other", encoding="utf-8")
            (folder / "cases/new.rdf").write_text("new", encoding="utf-8")
            self.assertEqual(split.differences(files, folder), [
                "missing: LICENSE", "left over: cases/new.rdf", "different: NOTICE.txt"])

    def test_no_check_chooses_its_datatypes(self):
        """OWL 2 fixes them, so the field is null. The format has it in every check."""
        for case in CASES.values():
            for check in case["checks"]:
                self.assertIsNone(check["recognized_datatypes"], check["id"])
                self.assertEqual(list(check)[-4:],
                                 ["semantics", "recognized_datatypes", "errata", "corrected"])

    def test_another_archive_is_refused(self):
        with self.assertRaisesRegex(split.SplitError, "SHA-256"):
            split.build(ARCHIVE + b"\n")

    def test_a_label_that_is_neither_stated_nor_denied_is_refused(self):
        stated = b'\t\t<test:profile rdf:resource="&test;EL" />\n'
        with self.assertRaisesRegex(split.SplitError, "profile EL must be either"):
            rebuild(ARCHIVE.replace(stated, b"", 1))

    def test_a_label_that_is_stated_and_denied_is_refused(self):
        denied = b'<owl:targetIndividual rdf:resource="&test;QL" />'
        with self.assertRaisesRegex(split.SplitError, "profile EL must be either"):
            rebuild(ARCHIVE.replace(denied, denied.replace(b"QL", b"EL"), 1))

    def test_an_import_that_the_case_does_not_have_is_refused(self):
        address = b'&lt;owl:imports rdf:resource="http://www.w3.org/2002/03owlt/miscellaneous/'
        self.assertIn(address, ARCHIVE)
        with self.assertRaisesRegex(split.SplitError, "does not have the import"):
            rebuild(ARCHIVE.replace(address, address + b"other-"))

    def test_an_erratum_for_an_unknown_check_is_refused(self):
        erratum = {"id": "x", "class": "wrong-label", "checks": {"no/check": None}}
        with self.assertRaisesRegex(split.SplitError, "unknown check no/check"):
            split.add_errata([], [erratum])

    def test_an_erratum_for_a_semantics_that_the_check_does_not_have_is_refused(self):
        check = {"id": "a/b", "kind": "entails", "semantics": ["owl2-direct-semantics"],
                 "errata": [], "corrected": None}
        erratum = {"id": "x", "class": "wrong-label", "semantics": "owl2-rdf-based-semantics",
                   "checks": {"a/b": "not-entails"}}
        with self.assertRaisesRegex(split.SplitError, "cannot be split"):
            split.add_errata([{"checks": [check]}], [erratum])

    def test_a_correction_that_cannot_be_right_is_refused(self):
        for kind, corrected in (("member", "member"), ("member", "refuse"), ("same", "member"),
                                ("entails", "not-member")):
            check = {"id": "a/b", "kind": kind, "errata": [], "corrected": None}
            erratum = {"id": "x", "class": "wrong-label", "checks": {"a/b": corrected}}
            with self.assertRaisesRegex(split.SplitError, "cannot be right"):
                split.add_errata([{"checks": [check]}], [erratum])


class ContentTests(unittest.TestCase):
    def test_every_document_has_the_exact_text_of_the_archive(self):
        """Read the archive a second way, without an XML reader."""
        archive = ARCHIVE.decode("utf-8")
        name = r"test:(?:rdfXml|fs)\w*Ontology"
        of_archive = Counter(html.unescape(found) for found in
                             re.findall(rf"(?s)<{name} [^>]*>(.*?)</{name}>", archive))
        originals = [d for case in CASES.values() for d in case["documents"]
                     if d["derived_from"] is None]
        self.assertEqual(Counter(map(text, originals)), of_archive)
        syntaxes = Counter(document["media_type"] for document in originals)
        self.assertEqual(syntaxes, {"application/rdf+xml": 489, "text/owl-functional": 78})

    def test_every_file_is_in_the_index_with_its_checksum(self):
        listed = [d for case in CASES.values() for d in case["documents"]]
        for document in listed:
            digest = hashlib.sha256((SUITE / document["path"]).read_bytes()).hexdigest()
            self.assertEqual(digest, document["sha256"], document["path"])
        paths = {document["path"] for document in listed}
        self.assertEqual(len(paths), len(listed))
        found = {p.relative_to(SUITE).as_posix() for p in SUITE.rglob("*") if not p.is_dir()}
        self.assertEqual(found, paths | TOP)
        for path in paths:
            self.assertRegex(path, r"\A[A-Za-z0-9._/-]{1,120}\Z")

    def test_the_archive_is_the_one_that_the_index_names(self):
        named = INDEX["suite"]["archive"]
        self.assertEqual(named.keys(), {"file", "sha256"})
        archive = (ROOT / "corpus" / named["file"]).read_bytes()
        self.assertEqual(hashlib.sha256(archive).hexdigest(), named["sha256"])

    def test_ids_are_unique_and_sorted(self):
        ids = [case["id"] for case in INDEX["cases"]]
        self.assertEqual(ids, sorted(ids))
        checks = [check["id"] for case in INDEX["cases"] for check in case["checks"]]
        for names in (ids, checks, [erratum["id"] for erratum in INDEX["errata"]]):
            self.assertEqual(len({name.lower() for name in names}), len(names))

    def test_the_id_is_a_safe_form_of_the_name_that_w3c_gave(self):
        given = re.findall(r"<test:identifier [^>]*>(.*?)</test:identifier>", ARCHIVE.decode())
        self.assertEqual(sorted(map(html.unescape, given)),
                         sorted(case["name"] for case in CASES.values()))
        for case in CASES.values():
            self.assertRegex(case["id"], r"\A[A-Za-z0-9_][A-Za-z0-9._-]{0,119}\Z")
            self.assertEqual(case["id"], re.sub(r"[^A-Za-z0-9._-]+", "-", case["name"]))
        changed = [case["id"] for case in CASES.values() if case["id"] != case["name"]]
        self.assertEqual(len(changed), 11)

    def test_every_name_in_a_case_is_one_of_its_documents(self):
        for case in CASES.values():
            self.assertEqual(len(documents(case)), len(case["documents"]))
            known = {name for name, d in documents(case).items() if d["media_type"] != N_TRIPLES}
            used = {row["document"] for row in case["imports"]}
            for check in case["checks"]:
                for key in ("premise", "goal", "document"):
                    used |= {check[key]} if key in check else set()
                for key in ("premise_alternatives", "goal_alternatives", "documents"):
                    used |= set(check.get(key, []))
            self.assertEqual(used, known, case["id"])

    def test_a_derived_document_holds_the_whole_original(self):
        for document in (d for case in CASES.values() for d in case["documents"]):
            if derived := document["derived_from"]:
                self.assertEqual(list(derived), ["document", "part", "tool", "version"])
                self.assertIsNone(derived["part"])

    def test_a_document_without_its_own_base_needs_none(self):
        relative = re.compile(r"rdf:ID\s*=|rdf:(?:about|resource|datatype)\s*=\s*"
                              r"([\"'])(?![A-Za-z][\w+.-]*:|&)")
        needed = [d for case in CASES.values() for d in case["documents"]
                  if d["base"] == split.ARCHIVE_IRI and relative.search(text(d))]
        self.assertEqual(needed, [])


def triples(name: str) -> set[str]:
    """The lines of a document in N-Triples, by case and document."""
    case, _, document = name.partition("/")
    return set(text(documents(CASES[case])[f"{document}-nt"]).splitlines())


class FactsTests(unittest.TestCase):
    """The versions in N-Triples. compare_w3c_owl2_facts.py compares them with another program."""

    def test_every_original_but_the_wrong_one_has_a_version(self):
        without, made = set(), Counter()
        for case in CASES.values():
            order = [d["name"] for d in case["documents"]]
            for document in case["documents"]:
                derived = documents(case).get(document["name"] + "-nt")
                if derived is None:
                    if document["derived_from"] is None:
                        without.add(document["path"])
                    continue
                made[document["media_type"]] += 1
                self.assertEqual(derived, {
                    "name": document["name"] + "-nt",
                    "path": f"cases/{case['id']}/{document['name']}.derived.nt",
                    "media_type": N_TRIPLES, "base": None, "declared_encoding": None,
                    "sha256": derived["sha256"], "derived_from": {
                        "document": document["name"], "part": None,
                        "tool": "owl2-conformance scripts/w3c_owl2_facts.py", "version": "1"}})
                self.assertEqual(order.index(derived["name"]), order.index(document["name"]) + 1)
        self.assertEqual(without, {"cases/FS2RDF-no-builtin-prefixes-ar/premise.ofn"})
        self.assertEqual(made, {"application/rdf+xml": 489, "text/owl-functional": 77})

    def test_every_line_is_a_triple_that_occurs_once(self):
        iri = r"<[A-Za-z][A-Za-z0-9+.-]*:[^\x00-\x20<>\"{}|^`\\]*>"
        quoted = r'"(?:[^"\\\n\r\t]|\\[\\"nrt])*"'
        line = re.compile(rf"(?:{iri}|_:b\d+) {iri} "
                          rf"(?:{iri}|_:b\d+|{quoted}(?:\^\^{iri}|@[A-Za-z0-9-]+)?) \.")
        empty = 0
        for document in (d for case in CASES.values() for d in case["documents"]):
            if document["media_type"] == N_TRIPLES:
                content = text(document)
                lines = content.split("\n")
                self.assertEqual(lines.pop(), "", document["path"])
                self.assertTrue(all(map(line.fullmatch, lines)), document["path"])
                empty += not lines
                self.assertEqual(len(set(lines)), len(lines), document["path"])
                numbers = list(dict.fromkeys(re.findall(r"_:b(\d+) ", content)))
                self.assertEqual(numbers, [str(n) for n in range(len(numbers))])
        self.assertEqual(empty, 11)  # W3C's premise says nothing: the conclusion always holds.

    def test_the_text_of_a_literal_stays_as_it_is(self):
        integer, floating = (f"^^<{facts.XSD}{name}> ." for name in ("integer", "float"))
        for name, wanted in {
            "Plus-and-Minus-Zero-Integer/premise": f'"-0"{integer}',
            "Plus-and-Minus-Zero-are-Distinct/premise": f'"+0.0"{floating}',
            "Datatype-Float-Discrete-001/premise": f'"1.401298464324817e-45"{floating}',
            "WebOnt-miscellaneous-001/premise": '"vin"@fr .',
        }.items():
            self.assertTrue(any(line.endswith(wanted) for line in triples(name)), name)

    def test_a_relative_datatype_is_resolved(self):
        """RDF/XML, section 2.14. Some programs leave it as it is."""
        found = triples("WebOnt-description-logic-602/premise")
        self.assertTrue(any(line.endswith(f'"1"^^<{facts.XSD}int> .') for line in found))

    def test_xml_in_a_literal_is_in_the_canonical_form(self):
        """Two elements that differ in spaces and in the order of attributes give one literal."""
        values = {line for line in triples("WebOnt-miscellaneous-202/premise")
                  if "XMLLiteral> ." in line}
        self.assertEqual(len(values), 1)
        self.assertIn(r'<img xmlns=\"http://www.w3.org/1999/xhtml\" alt=\"Venn diagram\" '
                      r'longdesc=\"vn.html\" src=\"vn.png\" title=\"Venn\"></img>', values.pop())

    def test_rdf_xml(self):
        def read(content: str) -> list[str]:
            return facts.RdfXml(f'''<r:RDF xmlns:r="{facts.RDF}" xmlns:e="http://e.org/"
                xmlns:o="{facts.OWL}">{content}</r:RDF>'''.encode(), "http://b.org/d/x#f"
                                ).text().splitlines()

        for content, wanted in {
            '<e:C r:ID="a"/>': [f"<http://b.org/d/x#a> {facts.TYPE} <http://e.org/C> ."],
            '<e:C r:about="" e:p="1"/>': [f"<http://b.org/d/x> {facts.TYPE} <http://e.org/C> .",
                                          '<http://b.org/d/x> <http://e.org/p> "1" .'],
            '<r:Description r:about="y"><e:p xml:lang="en">a\t"b"</e:p></r:Description>':
                [r'<http://b.org/d/y> <http://e.org/p> "a\t\"b\""@en .'],
            '<r:Description r:nodeID="n"><e:p r:nodeID="n"/></r:Description>':
                ["_:b0 <http://e.org/p> _:b0 ."],
            '<r:Description r:about="#"><e:p r:resource="http://c.org/#"/></r:Description>':
                ["<http://b.org/d/x#> <http://e.org/p> <http://c.org/#> ."],
            '<r:Description r:about="y"><e:p r:parseType="Collection"/></r:Description>':
                [f"<http://b.org/d/y> <http://e.org/p> {facts.NIL} ."],
            '<r:Description r:about="y"><e:p r:parseType="Literal"><e:x b="2" a="1"/></e:p>'
            '</r:Description>': [r'<http://b.org/d/y> <http://e.org/p> '
                                 r'"<e:x xmlns:e=\"http://e.org/\" a=\"1\" b=\"2\"></e:x>"'
                                 f"^^<{facts.RDF}XMLLiteral> ."],
        }.items():
            self.assertEqual(read(content), wanted, content)
        for content in ('<e:C r:ID="a"/><e:C r:ID="a"/>', "<r:li/>", "text", '<e:C about="a"/>',
                        '<e:C r:about="a" r:ID="a"/>', '<e:C r:bagID="a"/>',
                        '<e:C><e:p r:ID="a">x</e:p></e:C>', "<e:C><r:li>x</r:li></e:C>",
                        '<e:C><e:p r:resource="a">x</e:p></e:C>', "<e:C><e:p>x<e:C/></e:p></e:C>",
                        '<e:C><e:p r:parseType="Other"/></e:C>', '<e:C r:about="a b"/>'):
            with self.assertRaises(facts.FactsError, msg=content):
                read(content)

    def test_functional_syntax(self):
        def read(content: str) -> list[str]:
            return facts.Functional(f"Prefix(:=<http://e.org/>) Ontology(<http://e.org/> {content})"
                                    .encode()).text().replace("http://e.org/", "").splitlines()[1:]

        owl = f"<{facts.OWL}"
        self.assertEqual(read("SubClassOf(:A ObjectExactCardinality(2 :p :B)) # The end\n"), [
            f"_:b0 {facts.TYPE} {owl}Restriction> .", f"_:b0 {owl}onProperty> <p> .",
            f'_:b0 {owl}qualifiedCardinality> "2"^^<{facts.XSD}nonNegativeInteger> .',
            f"_:b0 {owl}onClass> <B> .", f"<A> <{facts.RDFS}subClassOf> _:b0 ."])
        self.assertEqual(read("SameIndividual(:a :b :c)"),
                         [f"<a> {owl}sameAs> <b> .", f"<b> {owl}sameAs> <c> ."])
        for content in ("SubClassOf(:A :B", "SubClassOf(:A x:B)", "Nothing(:A :B)",
                        "SubClassOf(:A ObjectNothing(:B))", "SubClassOf(:A :B :C)",
                        'DataPropertyAssertion(:p :a "x@"^^rdf:PlainLiteral)',
                        "ObjectPropertyDomain(ObjectInverseOf(:p) :A)", "Import(<http://f.org/>)"):
            with self.assertRaises((facts.FactsError, ValueError, IndexError), msg=content):
                read(content)
        with self.assertRaisesRegex(facts.FactsError, "another meaning"):
            facts.Functional(b"Prefix(owl:=<http://e.org/>) Ontology()")


class CountTests(unittest.TestCase):
    def test_cases_and_logic_checks(self):
        self.assertEqual(len(CASES), 355)
        for wanted, counts in {
            (): (237, 118, 143, 9),
            ("owl2-dl",): (169, 97, 75, 9),
            ("owl2-el",): (54, 13, 28, 3),
            ("owl2-ql",): (39, 6, 20, 0),
            ("owl2-rl",): (56, 14, 28, 4),
            ("owl2-direct-semantics",): (237, 118, 143, 9),
            ("owl2-rdf-based-semantics",): (233, 118, 140, 9),
            ("owl2-rl", "owl2-rdf-based-semantics"): (54, 14, 26, 4),
        }.items():
            found = logic(*wanted)
            self.assertEqual(tuple(found[kind] for kind in LOGIC), counts, wanted)
        self.assertEqual(logic().total(), 507)
        self.assertEqual(len(logic_checks()), 685)
        self.assertEqual(len(CHECKS), 3084)
        found = Counter(check["kind"] for check in logic_checks())
        self.assertEqual(tuple(found[kind] for kind in LOGIC), (304, 139, 233, 9))
        for_rl = logic_checks("owl2-rl", "owl2-rdf-based-semantics")
        self.assertEqual(len(for_rl), 98)
        self.assertEqual(sum(bool(check["errata"]) for check in for_rl), 7)

    def test_checks_that_are_split_by_semantics(self):
        """Two errata are about one semantics. The half with the mistake has the new id."""
        direct, rdf_based = "owl2-direct-semantics", "owl2-rdf-based-semantics"
        for suffix, own, erratum, count in (
                ("-rdf-based", rdf_based, "class-or-list-need-not-exist", 24),
                ("-direct", direct, "no-ontology-header-for-direct-semantics", 154)):
            halves = [name for name in CHECKS if name.endswith(suffix)
                      and CHECKS[name]["kind"] in LOGIC]
            self.assertEqual(halves, [c["id"] for c in CHECKS.values() if erratum in c["errata"]])
            self.assertEqual(len(halves), count)
            for name in halves:
                half, other = CHECKS[name], CHECKS[name.removesuffix(suffix)]
                self.assertEqual((half["semantics"], half["errata"]), ([own], [erratum]))
                self.assertEqual(other["semantics"], [rdf_based if own == direct else direct])
                differ = {"id", "semantics", "errata", "corrected"}
                self.assertEqual({key: half[key] for key in half.keys() - differ},
                                 {key: other[key] for key in other.keys() - differ})
                self.assertEqual(other["errata"], ["no-ontology-header"]
                                 if name == "WebOnt-I5.5-005/entails-rdf-based" else [])

    def test_every_case_without_a_header_has_an_erratum_for_the_direct_semantics(self):
        """Mapping to RDF Graphs, section 3.1.2: each pattern has a triple with owl:Ontology."""
        header = re.compile(r"owl:Ontology\b(?!Property)|owl#Ontology\b(?!Property)|<Ontology\b")
        without = {name for name, case in CASES.items() if any(
            document["media_type"] == "application/rdf+xml" and not header.search(text(document))
            for document in case["documents"])}
        named = {name for name in CASES if name.startswith("rdfbased-sem-")}
        self.assertEqual(len(named), 87)
        self.assertEqual(without, named | {"WebOnt-I5.5-005"})
        for case in (CASES[name] for name in without):
            for check in case["checks"]:
                if check["kind"] in LOGIC and "owl2-direct-semantics" in check["semantics"]:
                    self.assertEqual(len(check["errata"]), 1, check["id"])
                    self.assertTrue(check["errata"][0].startswith("no-ontology-header"))
        for name in named:
            self.assertIn(f"{name}/not-member-owl2-dl", CHECKS)

    def test_cases_for_rl_with_the_rdf_based_semantics(self):
        wanted = {"owl2-rl", "owl2-rdf-based-semantics"}
        cases = [case for case in CASES.values() if any(
            wanted <= {*check["profiles"], *check["semantics"]} for check in case["checks"])]
        self.assertEqual(len(cases), 68)

    def test_language_checks(self):
        kinds = Counter(c["kind"] for c in CHECKS.values() if c["kind"] not in LOGIC)
        self.assertEqual(kinds, {"read": 567, "same": 57, "member": 803, "not-member": 972})
        members = Counter(c["profile"] for c in CHECKS.values() if c["kind"] == "member")
        self.assertEqual(members, {"owl2-full": 355, "owl2-dl": 266, "owl2-el": 67,
                                   "owl2-ql": 45, "owl2-rl": 70})

    def test_a_label_is_asked_of_the_normative_documents_only(self):
        """One document for each role and each import: no alternative, no derived document."""
        for case in CASES.values():
            normative = [d["name"] for d in case["documents"]
                         if not d["name"].endswith(("-fs", "-ttl", "-nt"))]
            for check in case["checks"]:
                if check["kind"] in ("member", "not-member"):
                    self.assertEqual(check["documents"], normative, check["id"])
        self.assertEqual(CHECKS["New-Feature-Keys-007/member-owl2-dl"]["documents"],
                         ["premise", "nonconclusion"])
        self.assertEqual(CHECKS["WebOnt-imports-011/member-owl2-rl"]["documents"],
                         ["premise", "conclusion", "import-1"])

    def test_the_readme_lists_every_document_that_repeats_a_standard_prefix(self):
        """Structural Specification, section 3.7: to the letter, none may declare them."""
        standard = {"owl": "http://www.w3.org/2002/07/owl#",
                    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
                    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
                    "xsd": "http://www.w3.org/2001/XMLSchema#"}
        declared = re.compile(r"Prefix\(\s*(owl|rdf|rdfs|xsd):\s*=\s*<([^>]*)>")
        repeated, changed = {}, set()
        for document in (d for case in CASES.values() for d in case["documents"]):
            found = dict(declared.findall(text(document)))
            path = document["path"].removeprefix("cases/")
            if any(address != standard[name] for name, address in found.items()):
                changed.add(path)
            elif found:
                repeated[path] = ", ".join(f"`{name}:`" for name in sorted(found))
        self.assertEqual(changed, {"FS2RDF-no-builtin-prefixes-ar/premise.ofn"})
        self.assertEqual(len(repeated), 35)
        readme = (SUITE / "README.md").read_text(encoding="utf-8")
        self.assertEqual(dict(re.findall(r"(?m)^\| `(\S+\.ofn)` \| (.*) \|$", readme)), repeated)

    def test_imports(self):
        found = {}
        for name, case in CASES.items():
            for row in case["imports"]:
                self.assertEqual(list(row), ["iri", "document", "reason"])
                self.assertIsNone(row["reason"])  # Each import has its document.
                found.setdefault(name, []).append({k: row[k] for k in ("iri", "document")})
        address = "http://www.w3.org/2002/03owlt/"
        both = [f"{address}miscellaneous/consistent00{number}" for number in (1, 2)]
        self.assertEqual(found, {
            "WebOnt-imports-011": [
                {"iri": f"{address}imports/support011-A", "document": "import-1"}],
            "WebOnt-miscellaneous-001": [{"iri": both[0], "document": "premise"},
                                         {"iri": both[1], "document": "import-1"}],
            "WebOnt-miscellaneous-002": [{"iri": both[0], "document": "import-1"},
                                         {"iri": both[1], "document": "premise"}]})
        # These two import each other. A premise is the document that the other case imports,
        # but for empty lines.
        one, two = (documents(CASES[f"WebOnt-miscellaneous-00{number}"]) for number in (1, 2))
        for premise, imported in ((one, two), (two, one)):
            self.assertEqual(*([line for line in text(document).splitlines() if line.strip()]
                               for document in (premise["premise"], imported["import-1"])))

    def test_documents_that_have_no_rdf(self):
        """Twenty premises and one conclusion are only in Functional-Style Syntax."""
        only = {case["id"] + "/" + d["name"] for case in CASES.values()
                for d in case["documents"]
                if d["media_type"] == "text/owl-functional" and not d["name"].endswith("-fs")}
        self.assertEqual(len(only), 21)
        self.assertEqual({n for n in only if n.endswith("/conclusion")},
                         {"Qualified-cardinality-boolean/conclusion"})
        derived = {case["id"]: d["derived_from"]["document"] for case in CASES.values()
                   for d in case["documents"] if d["media_type"] == "text/turtle"}
        self.assertEqual(derived, dict.fromkeys(
            ("Plus-and-Minus-Zero-are-Distinct", "functionality-clash", "string-integer-clash"),
            "premise"))

    def test_corrections(self):
        opposite = {"member": "not-member", "not-member": "member", "read": "refuse",
                    "same": None, "entails": "not-entails"} | dict.fromkeys(LOGIC[:2])
        for check in CHECKS.values():
            right = opposite[check["kind"]] if check["errata"] else None
            if check["kind"] in LOGIC and "owl2-direct-semantics" in check["semantics"]:
                right = None  # Without a header, nobody can say what the Direct Semantics gives.
            self.assertEqual(check["corrected"], right, check["id"])
        self.assertEqual(Counter(c["corrected"] for c in CHECKS.values() if c["errata"]),
                         {"not-member": 30, "member": 7, "not-entails": 24, "refuse": 1, None: 161})

    def test_errata(self):
        """The numbers of ERRATA.md and of the table of profile verdicts in REPORT.md."""
        wrong = [check for check in CHECKS.values() if check["errata"]]
        labels = Counter(c["profile"] for c in wrong if "profile" in c)
        self.assertEqual(labels, {"owl2-dl": 9, "owl2-el": 13, "owl2-ql": 7, "owl2-rl": 8})
        self.assertEqual({c["id"] for c in wrong if "profile" not in c
                          and c["kind"] not in LOGIC}, {
            "FS2RDF-no-builtin-prefixes-ar/read-premise-fs",
            "FS2RDF-no-builtin-prefixes-ar/same-premise",
            "New-Feature-Keys-007/same-premise", "New-Feature-Keys-007/same-nonconclusion",
            "New-Feature-ObjectPropertyChain-001/same-conclusion",
            "New-Feature-Rational-002/same-premise", "New-Feature-Rational-003/same-premise"})
        self.assertEqual({name for check in wrong for name in check["errata"]},
                         {erratum["id"] for erratum in INDEX["errata"]})
        self.assertLessEqual({erratum["class"] for erratum in INDEX["errata"]},
                             {"wrong-label", "wrong-file", "limit-of-syntax"})


if __name__ == "__main__":
    unittest.main()
