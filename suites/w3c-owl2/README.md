# Approved W3C test cases of OWL 2, one file per document

W3C published its approved test cases of OWL 2 as one large file. This folder has the same
355 cases with one file per document, and `index.json` with the questions about them.

- `cases/` has the documents, with the exact text of W3C. Files that end in `.derived.nt`
  or `.derived.ttl` are ours.
- `index.json` has the cases, their checks and the known mistakes in them (errata).
- `NOTICE.txt`, `LICENSE` and `AUTHORS.txt` say who made the cases and what you may do with them.

Do not edit this folder. `scripts/split_w3c_owl2.py` writes it from the archive in `corpus/`
and from `sources/w3c-owl2/`, and a test compares the result.

## Names

The `id` of a case has only the characters `A-Z a-z 0-9 . _ -`. The `name` is the exact identifier
that W3C gave. They differ for 11 cases, such as `one-two`, which W3C calls `one=two`.

## Versions in N-Triples

Most documents are in RDF/XML. So that a program can work with the facts without a reader for it, each document
also has a version in N-Triples, such as `premise.derived.nt` for `premise.rdf`. In `index.json` it is named
`premise-nt`, with `derived_from`. No check names it: the original is the document that counts.

- 489 are made from RDF/XML and 77 from Functional-Style Syntax. Where a case has both, the second is
  `premise-fs.derived.nt`. An empty file is right: 11 premises say nothing.
- `FS2RDF-no-builtin-prefixes-ar/premise.ofn` has no such version, because it is wrong (see below).
- They are made from the text of W3C as it is, so they have the same mistakes. The text of each literal stays as it
  was written, such as `"-0"`, and the output is the same on every run.
- `scripts/w3c_owl2_facts.py` makes them. All 566 are the same as what another reader makes, which shares no code with
  this script. A job of the CI repeats this with rdflib for all but 18. Those are in Functional-Style Syntax,
  which rdflib does not read, and have no other syntax beside them.

Two rules matter for a reader of RDF/XML, because common programs get them wrong:

- 37 premises, such as `WebOnt-description-logic-602`, have `rdf:datatype="/2001/XMLSchema#int"`. This is relative to the
  base address ([RDF/XML, section 2.14](https://www.w3.org/TR/2004/REC-rdf-syntax-grammar-20040210/#section-Syntax-ID-xml-base)),
  so the datatype is `xsd:int`.
- Three premises, `WebOnt-miscellaneous-202` to `-204`, have XML in a literal. The RDF/XML of 2004, on which OWL 2 is based,
  asks for Exclusive XML Canonicalization
  ([section 7.2.17](https://www.w3.org/TR/2004/REC-rdf-syntax-grammar-20040210/#parseTypeLiteralPropertyElt)).
  RDF 1.1 has another rule there, which gives other text for the same XML.

## What each check asks

| Kind | Question |
| --- | --- |
| `consistent`, `inconsistent` | Is the premise, with its imports, free of contradictions? |
| `entails`, `not-entails` | Does the goal follow from the premise? |
| `read` | Can the document be read? For RDF/XML this asks for the RDF graph, not for the OWL ontology that the graph stands for. For Functional-Style Syntax it asks for the ontology |
| `same` | Do two documents in different syntaxes state the same ontology? W3C says so for 57 pairs |
| `member`, `not-member` | Are the documents in this profile of OWL 2? |

**Each document is an ontology of its own.** For `member` and `not-member`, judge the premise and
the conclusion (or non-conclusion) one by one, each with its own imports. Do not merge them. The
label holds if it holds for each of them, so `not-member` means that at least one is outside
the profile. An imported document is listed because it is part of the ontology that imports it. It is
not judged alone. Documents in a second syntax are not listed: `same` asks about those.

**`profiles` are labels of the documents.** For a logic check they say in which profiles W3C puts the
documents of the case. They do not depend on `semantics`, which says under which semantics the
question is asked. When a check is split by semantics, both halves keep the same `profiles`. A check is split
when a known mistake is about one of its two semantics. The half with the mistake gets a new id, with the
semantics at the end.

W3C states or denies each label for every case. None is missing, so nothing was guessed.

## Errata

W3C's files stay as they are, also where they are wrong. A check with a known mistake names an
erratum, with the reason and a link to the specification. `corrected` is the kind of check that
is right. It is null if no kind is, for example when two documents that should be the same are not.

### Entailments under the RDF-Based Semantics

W3C labels 149 entailment checks for the RDF-Based Semantics: 140 `entails` and 9 `not-entails`. All of them
have been examined, and each has a program or an argument in the folder `sources/w3c-owl2/evidence` of the
[repository](https://github.com/legra-ai/owl2-conformance).

| What W3C says | Right | Wrong |
| --- | --- | --- |
| It follows | 116 | 24 |
| It does not follow | 9 | 0 |

The 24 follow under the Direct Semantics, but not under the RDF-Based Semantics. Their conclusions say that a certain
class, restriction or list exists, and nothing in the premise makes it exist. So each of them has two checks:
`entails` for the Direct Semantics, and `entails-rdf-based`, which has the erratum `class-or-list-need-not-exist` with
`not-entails` as the right answer. This contradicts approved tests of W3C, so please check it yourself. The folder
has the explanation, with the sections of the specification, and a program that shows it.

The checks `consistent` and `inconsistent` have not been examined in this way.

### Cases without an ontology header

The 87 cases `rdfbased-sem-*` and the case `WebOnt-I5.5-005` are labelled for both semantics, but their documents have no
ontology header. Then no OWL 2 ontology can be read from them, and the Direct Semantics has nothing to say. W3C itself says
of the 87 that they are not in OWL 2 DL. So their checks are split too. The one without a suffix, such as `entails`,
is for the RDF-Based Semantics and has no erratum for this. The one that ends in `-direct` is for the Direct Semantics
and has the erratum `no-ontology-header-for-direct-semantics`. Its `corrected` is null: no answer is right.

`WebOnt-I5.5-005/entails` was split already for the reason above. There, `entails` is the half for the Direct
Semantics, and it has the erratum `no-ontology-header`.

### A doubt without an erratum

`WebOnt-I5.26-009` is labelled DL. Its conclusion says that a class is equivalent to itself, as
`EquivalentClasses(X X)`. The Structural Specification asks for at least two class expressions, and says that
duplicates SHOULD be removed, which leaves one. But the Mapping to RDF Graphs (table 16) does not ask for two
different ones, and SHOULD is not MUST. So the label stays.

## Standard prefixes: two readings of the specification

The prefixes `owl:`, `rdf:`, `rdfs:` and `xsd:` have fixed addresses in OWL 2. The
[Structural Specification, section 3.7](https://www.w3.org/TR/owl2-syntax/#Functional-Style_Syntax),
says of an ontology document: "it MUST NOT declare a prefix name listed in Table 2." These four are in
that table. Still, 36 of the 78 documents in Functional-Style Syntax declare one or more of them.

- **To the letter**, all 36 are wrong, and a reader must refuse them.
- **By meaning**, 35 of them do no harm. They give each prefix the address that it has already, so
  every name in the document means the same with or without the declaration.

This suite follows the second reading: the 35 documents below count as readable and have no erratum
for this. A strict product that refuses them follows the letter of the specification. It can list the
checks that need these documents as known failures, with this section as the reason.

The other document is `FS2RDF-no-builtin-prefixes-ar/premise.ofn`. It gives all four prefixes the address
`http://example.org/`, which changes what the names mean. It is wrong in both readings and has an erratum.

| Document in `cases/` | Standard prefixes that it declares |
| --- | --- |
| `Consistent-Datatype-restrictions-with-Different-Types/premise.ofn` | `xsd:` |
| `Consistent-owl-real-range-with-DataOneOf/premise.ofn` | `owl:`, `xsd:` |
| `Consistent-dateTime/premise.ofn` | `xsd:` |
| `Contradicting-datatype-Restrictions/premise.ofn` | `xsd:` |
| `Contradicting-dateTime-restrictions/premise.ofn` | `xsd:` |
| `Datatype-DataComplementOf-001/premise.ofn` | `xsd:` |
| `Datatype-Float-Discrete-001/premise.ofn` | `xsd:` |
| `Different-types-in-Datatype-Restrictions-and-Complement/premise.ofn` | `xsd:` |
| `Inconsistent-Byte-Filler/premise.ofn` | `xsd:` |
| `Inconsistent-Data-Complement-with-the-Restrictions/premise.ofn` | `xsd:` |
| `Inconsistent-Disjoint-Dataproperties/premise.ofn` | `xsd:` |
| `Minus-Infinity-is-not-in-owl-real/premise.ofn` | `owl:`, `xsd:` |
| `New-Feature-AnnotationAnnotations-001/premise.ofn` | `rdfs:` |
| `New-Feature-AxiomAnnotations-001/premise.ofn` | `rdfs:` |
| `New-Feature-BottomDataProperty-001/premise.ofn` | `owl:`, `rdfs:` |
| `New-Feature-BottomObjectProperty-001/premise.ofn` | `owl:` |
| `New-Feature-DataQCR-001/conclusion.ofn` | `xsd:` |
| `New-Feature-Keys-001/premise.ofn` | `owl:` |
| `New-Feature-Keys-002/premise.ofn` | `owl:` |
| `New-Feature-NegativeDataPropertyAssertion-001/premise.ofn` | `xsd:` |
| `New-Feature-Rational-001/premise.ofn` | `owl:` |
| `New-Feature-Rational-002/premise.ofn` | `owl:`, `xsd:` |
| `New-Feature-Rational-003/premise.ofn` | `owl:`, `xsd:` |
| `New-Feature-TopObjectProperty-001/premise.ofn` | `owl:` |
| `Plus-and-Minus-Zero-Integer/premise.ofn` | `xsd:` |
| `Plus-and-Minus-Zero-are-Distinct/premise.ofn` | `xsd:` |
| `Qualified-cardinality-boolean/premise.ofn` | `xsd:` |
| `Qualified-cardinality-boolean/conclusion.ofn` | `xsd:` |
| `consistent-dataproperty-disjointness/premise.ofn` | `xsd:` |
| `consistent-integer-filler/premise.ofn` | `xsd:` |
| `datatype-restriction-min-max-inconsistency/premise.ofn` | `xsd:` |
| `functionality-clash/premise.ofn` | `xsd:` |
| `inconsistent-integer-filler/premise.ofn` | `xsd:` |
| `inconsistent_datatypes/premise.ofn` | `xsd:` |
| `string-integer-clash/premise.ofn` | `xsd:` |
