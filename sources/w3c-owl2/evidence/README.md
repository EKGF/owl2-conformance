# Why seven W3C conclusions do not follow under the RDF-Based Semantics

W3C approved seven test cases that say: the conclusion follows from the premise, under both semantics
of OWL 2. Under the RDF-Based Semantics that is wrong. This page says why, and the program beside it
shows it:

```sh
python3 -I sources/w3c-owl2/evidence/countermodel.py
```

It needs only Python 3 and takes a few seconds. It reads the documents of W3C from `suites/w3c-owl2`.

## The reason in short

Take `DisjointClasses-001`. The premise says that no Boy is a Girl, and that Stewie is a Boy. The conclusion
says: *there is a class of everything that is not a Girl, and Stewie is in it.*

- Under the **Direct Semantics** a class is a set. The set of everything that is not a Girl always exists, so the
  conclusion follows.
- Under the **RDF-Based Semantics** a class is a thing in the universe that *has* a set of members. Not every
  set has such a thing. Nothing in the premise says that there is one for "not a Girl". What does follow is only
  that Stewie is not a Girl.

The other six are the same, with another class, a restriction or a list:

| Case | The conclusion says that this exists |
| --- | --- |
| `DisjointClasses-001` | a class of everything that is not a Girl, with Stewie in it |
| `DisjointClasses-003` | the same for Girl and for Dog |
| `New-Feature-ObjectQCR-002` | the same for Woman |
| `New-Feature-DisjointObjectProperties-002` | a list of Peter, Lois and StewieJr |
| `New-Feature-DisjointDataProperties-002` | a list of Peter, Peter_Griffin and Petre |
| `WebOnt-I5.26-010` | a restriction "at least 1 value of p" |
| `WebOnt-I5.5-005` | a list with only the class `a`, and a class that is the union of that list |

## What the specifications say

- **What following means.** [RDF-Based Semantics, Definition 4.5](https://www.w3.org/TR/owl2-rdf-based-semantics/#Satisfaction.2C_Consistency_and_Entailment):
  a graph follows if *every* interpretation that satisfies the premise also satisfies the conclusion. So one
  interpretation that satisfies the premise and not the conclusion is enough to show that it does not follow.
- **Blank nodes.** [RDF Semantics, section 1.5](https://www.w3.org/TR/2004/REC-rdf-mt-20040210/#unlabel):
  "Blank nodes are treated as simply indicating the existence of a thing". In these conclusions the class,
  restriction or list is a blank node.
- **Classes.** [RDF-Based Semantics, section 7.1](https://www.w3.org/TR/owl2-rdf-based-semantics/#Example_on_Semantic_Differences),
  about the union of two classes: "there is no guarantee that there will also exist an individual in the universe that
  has this set union as its class extension." The section shows an example that follows under the Direct Semantics
  and not under the RDF-Based Semantics, for this reason.
- **All expressions.** [Section 8](https://www.w3.org/TR/owl2-rdf-based-semantics/#Appendix:_Comprehension_Conditions_.28Informative.29):
  "it is not generally ensured that an individual exists, which represents the denotation of such an expression".
  That section lists conditions that would make them exist, the "comprehension conditions". It is only
  informative. Section 1 says that they "are not part of the normative set of semantic conditions anymore", and
  section 9 that adding them "would lead to formal inconsistency of the resulting semantics".
- **Lists.** [RDF Semantics, section 3.3.3](https://www.w3.org/TR/2004/REC-rdf-mt-20040210/#collections):
  "the semantics does not require any collections to exist other than those mentioned explicitly in a graph (and
  the empty collection)."

## The interpretation

`interpretation.py` builds one interpretation that satisfies all seven premises and none of the
conclusions. It has as few things as the specification allows.

- `Boy` has one member, Stewie. `Girl` has one, gina. `Dog` has rex and `Woman` has Meg.
- The only lists are those of the premises, their tails and the empty list.
- The universe also has all values of the 33 datatypes. For each false statement it has the negative property assertion
  that Table 5.15 of the specification demands. So it is infinite.

`Girl` must have a member. The specification says that a class is the complement of `Girl` *if and only if* it has the
right members, whatever its name is. If nothing were a Girl, `owl:Thing` would be that class, and the conclusion
would be true.

You can check by eye that the conclusions are false:

| Conclusion needs | Why it is not there |
| --- | --- |
| a class with Stewie in it that is the complement of `Girl`, `Dog` or `Woman` | Stewie is only in `Boy`, `owl:Thing`, `rdfs:Resource` and the restriction of `New-Feature-ObjectQCR-002`. `Boy` lacks Peter, who is no Girl, Dog or Woman. The other three have everything as members, also gina, rex and Meg |
| a list that starts with Peter, or with `a` | `rdf:first` has nine values: three classes and six properties, and none of these |
| something with `owl:minCardinality` | no pair has that property, and no condition demands one |

## What the program checks, and what it does not

- It computes each condition of the form "if and only if" until nothing changes.
- Other code then tests the conditions of Tables 5.1 to 5.15, and those of RDF, RDFS and the datatypes, by brute force
  on 1,001 elements: 71,001 conditions of the form "if and only if", and the other tables. There are no errors.
- It reads the seven premises and conclusions from the files of W3C. All premises are true and all conclusions false.
- `scripts/test_w3c_owl2_evidence.py` also tries small changes. With a class "everything but gina", the first
  conclusion becomes true. With a list of only `a`, the last one does. With a mistake in a table, there are errors.

The universe is infinite, so a sample cannot prove everything. Nine properties have infinitely many pairs. These
facts about them are argued here, and the program checks them only on the sample:

- `owl:sameAs` is identity, `owl:differentFrom` is its opposite, and the two top properties relate everything to
  everything (or to every data value).
- A negative property assertion has at most one source, property, target and target value. So these four properties
  are functional.
- An assertion is built from its source, property and target, so it is never one of them. So the four are
  irreflexive and asymmetric, and what they relate is always different.
- `owl:assertionProperty` leads to properties, `owl:targetValue` to data values and `rdf:type` to classes.
  Nothing is two of these at once.

Two more things were typed in by hand: how the value spaces of the datatypes overlap (from OWL 2 Syntax, section 4,
and XML Schema), and that the optional `owl:onProperties` has no pairs. The seven conclusions do not depend on the
first.

The premises and conclusions belong to W3C; see `NOTICE.txt` in `suites/w3c-owl2`.
