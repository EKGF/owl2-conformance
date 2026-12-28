# Approved W3C test cases of OWL 2, one file per document

W3C published its approved test cases of OWL 2 as one large file. This folder has the same
355 cases with one file per document, and `index.json` with the questions about them.

- `cases/` has the documents, with the exact text of W3C. Files that end in `.derived.ttl` are ours.
- `index.json` has the cases, their checks and the known mistakes in them (errata).
- `NOTICE.txt`, `LICENSE` and `AUTHORS.txt` say who made the cases and what you may do with them.

Do not edit this folder. `scripts/split_w3c_owl2.py` writes it from the archive in `corpus/`
and from `sources/w3c-owl2/`, and a test compares the result.

## Names

The `id` of a case has only the characters `A-Z a-z 0-9 . _ -`. The `name` is the exact identifier
that W3C gave. They differ for 11 cases, such as `one-two`, which W3C calls `one=two`.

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
question is asked. When a check is split by semantics, both halves keep the same `profiles`.

W3C states or denies each label for every case. None is missing, so nothing was guessed.

## Errata

W3C's files stay as they are, also where they are wrong. A check with a known mistake names an
erratum, with the reason and a link to the specification. `corrected` is the kind of check that
is right. It is null if no kind is, for example when two documents that should be the same are not.

### Seven conclusions that do not follow under the RDF-Based Semantics

W3C labels these cases as entailments under both semantics of OWL 2:
`DisjointClasses-001`, `DisjointClasses-003`, `New-Feature-DisjointDataProperties-002`,
`New-Feature-DisjointObjectProperties-002`, `New-Feature-ObjectQCR-002`, `WebOnt-I5.26-010` and
`WebOnt-I5.5-005`.

They follow under the Direct Semantics. Under the RDF-Based Semantics they do not. So each of them has two
checks: `entails` for the Direct Semantics, and `entails-rdf-based`, which has an erratum with `not-entails` as
the right answer. This contradicts approved tests of W3C, so please check it yourself. The folder
`sources/w3c-owl2/evidence` of the
[repository](https://github.com/legra-ai/owl2-conformance) has the explanation, with the
sections of the specification, and a program that shows it in a few seconds.

`WebOnt-I5.5-005/entails` has an erratum of its own: its documents have no ontology header, so strictly the Direct
Semantics does not cover them.

**Still open:** other cases also have a class expression or a list in their conclusion. They are being examined.
Until that is done, no erratum for such a case does not mean that its label was found to be right.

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
