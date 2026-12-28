# Which W3C entailments follow under the RDF-Based Semantics

W3C approved 149 checks that say, under the RDF-Based Semantics of OWL 2: this conclusion follows from this premise, or
it does not. Each of them has been examined:

| What W3C says | Right | Wrong |
| --- | --- | --- |
| It follows | 116 | 24 |
| It does not follow | 9 | 0 |

The programs in this folder show it. They need only Python 3, and read the documents of W3C from
`suites/w3c-owl2`:

```sh
python3 -I sources/w3c-owl2/evidence/countermodel.py  # The 24 and the 9 do not follow
python3 -I sources/w3c-owl2/evidence/proofs.py        # 115 of the 116 do
python3 -I sources/w3c-owl2/evidence/checks.py        # What each conclusion needs
```

The first one takes about half a minute of processor time, and does its 33 cases side by side. The second takes about ten
seconds.

## The reason in short

Take `DisjointClasses-001`. The premise says that no Boy is a Girl, and that Stewie is a Boy. The conclusion
says: *there is a class of everything that is not a Girl, and Stewie is in it.*

- Under the **Direct Semantics** a class is a set. The set of everything that is not a Girl always exists, so the
  conclusion follows.
- Under the **RDF-Based Semantics** a class is a thing in the universe that *has* a set of members. Not every
  set has such a thing. Nothing in the premise says that there is one for "not a Girl". What does follow is only
  that Stewie is not a Girl.

The other 23 are the same, with another class, a restriction or a list.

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
- **Restrictions.** Section 5.6, on its table of restrictions: "All the semantic conditions are "if-then" conditions, since the
  corresponding OWL 2 language constructs are class expressions." So they say which members a restriction has, and never
  that there is one.
- **All expressions.** [Section 8](https://www.w3.org/TR/owl2-rdf-based-semantics/#Appendix:_Comprehension_Conditions_.28Informative.29):
  "it is not generally ensured that an individual exists, which represents the denotation of such an expression".
  That section lists conditions that would make them exist, the "comprehension conditions". It is only
  informative. Section 1 says that they "are not part of the normative set of semantic conditions anymore", and
  section 9 that adding them "would lead to formal inconsistency of the resulting semantics".
- **Lists.** [RDF Semantics, section 3.3.3](https://www.w3.org/TR/2004/REC-rdf-mt-20040210/#collections):
  "the semantics does not require any collections to exist other than those mentioned explicitly in a graph (and
  the empty collection)."

## The 24 that do not follow

Each case has an interpretation of its own. It has as few things as the specification allows. The table says what
`models.py` adds to the premise, and why the conclusion is false. A property without a mention has only the
pairs that the premise states.

| Case | The interpretation | Why the conclusion is false |
| --- | --- | --- |
| `DisjointClasses-001` | Boy = {Stewie}, Girl = {gina} | No class has all but gina as its members |
| `DisjointClasses-003` | The same, and Dog = {rex} | The same, also for Dog |
| `New-Feature-DataQCR-001` | Nothing more | Nothing has `owl:minQualifiedCardinality` |
| `New-Feature-DisjointDataProperties-002` | Nothing more | No list starts with Peter |
| `New-Feature-DisjointObjectProperties-002` | Nothing more | No list starts with Peter |
| `New-Feature-ObjectQCR-001` | Man = {Stewie, Chris} | Nothing has `owl:minQualifiedCardinality` |
| `New-Feature-ObjectQCR-002` | Woman = {Meg} | No class has all but Meg as its members |
| `New-Feature-SelfRestriction-002` | Nothing more | Nothing has `owl:hasSelf` |
| `WebOnt-I5.2-006` | q = {(u, u)}, r = {(v, v)}, s = both pairs | No list starts with A. AorB has the right members, only the list `(A B)` is missing |
| `WebOnt-I5.24-003` | prop = {(u, v)}, A = {v} | Nothing has `owl:allValuesFrom` |
| `WebOnt-I5.26-009` | p = {(u, v)} | Nothing has `owl:minCardinality` |
| `WebOnt-I5.26-010` | p = {(u, v)} | Nothing has `owl:minCardinality` |
| `WebOnt-I5.5-005` | Nothing more | The only list is the empty one |
| `WebOnt-SymmetricProperty-002` | Nothing more | The only lists are `(a b)`, `(b)` and the empty one, and not `(a b c)` |
| `WebOnt-TransitiveProperty-002` | Nothing more | Nothing has `owl:someValuesFrom` |
| `WebOnt-cardinality-001` | c = {u}, p = {(u, v)} | Nothing has `owl:minCardinality` or `owl:maxCardinality` |
| `WebOnt-cardinality-002` | c = {u}, p = {(u, v)} | Nothing has `owl:cardinality` |
| `WebOnt-cardinality-003` | c = {u}, p = {(u, v), (u, w)} | As cardinality-001 |
| `WebOnt-cardinality-004` | c = {u}, p = {(u, v), (u, w)} | As cardinality-002 |
| `WebOnt-description-logic-901` | A = {a1, a2}, B = {b1, b2, b3}. For u, p leads to A, q to B and r to both | There is no restriction at all |
| `WebOnt-equivalentClass-006` | A = {u}, B = {v} | The only list is the empty one |
| `WebOnt-unionOf-003` | Nothing more | The lists have the things a and b, and never the class A |
| `WebOnt-unionOf-004` | Nothing more | The lists are `(A B)`, its tail, `(a)`, `(b)` and the empty one, and not `(a b)` |
| `bnode2somevaluesfrom` | Nothing more | Nothing has `owl:someValuesFrom` |

Some classes need a member that the premise does not name. The specification says that a class is the complement of `Girl` *if
and only if* it has the right members, whatever its name is. If nothing were a Girl, `owl:Thing` would be that class, and
the conclusion would be true. The same holds for unions, intersections and enumerations.

In `WebOnt-cardinality-002` and others, the premise has a restriction with the right members. That is not enough: the
conclusion asks for a thing with, say, `owl:cardinality`, and nothing gives an existing thing that property.

## The 9 that do not follow, as W3C says

| Case | The interpretation | Why the conclusion is false |
| --- | --- | --- |
| `New-Feature-Keys-004` | Peter and Peter_Griffin are one thing, the only member of the class | StPeter is another thing, and the key says nothing about it |
| `New-Feature-Keys-007` | Person = {Peter}, Man = {m}. Lois is married to m, who has the number of Peter | m is no Person, so the key does not make him Peter |
| `New-Feature-ObjectPropertyChain-BJP-004` | p = {(u, v), (v, w)} | (u, w) is not in p |
| `WebOnt-I4.6-004` | C1 = C2 = {u}, two different classes | The same members do not make them one class |
| `WebOnt-I5.8-007` | p = {(u, -1)} | -1 is an `xsd:short` and not an `xsd:unsignedByte` |
| `WebOnt-allValuesFrom-002` | r = {i}, and p has no pairs | i has no value for p |
| `WebOnt-description-logic-209` | 44 things, see `models.py` | The one R1 value of V16448 is in C120 |
| `WebOnt-description-logic-902` | As description-logic-901 | There is no restriction. Also, u has 5 values for r and not 6 |
| `WebOnt-equivalentClass-005` | c1 = {u}, c2 is empty, p = {(u, v)} | c1 and c2 have different members |

## The 116 that follow

- **115 are proved by `proofs.py`.** It assumes that a triple of the conclusion is false, applies the conditions of the
  specification, and finds a contradiction in every branch. It prints which conditions it used.
- **113 of the 116** have a conclusion with only names, apart from parts that the premise has already. Every name stands for
  something in every interpretation, so nothing can be missing.
- **Three need something without a name**, and get it: `WebOnt-AnnotationProperty-002` from the premise, and
  `WebOnt-someValuesFrom-003` and `somevaluesfrom2bnode` from the condition for `owl:someValuesFrom`, which says that
  there is a value.
- **One is argued here**, because the program does not count: `Consistent-but-all-unsat`. Its conclusion is that `a`, `b`, `c` and
  `2a` have no members.
  1. `a` is inside a class of at most three things, so it is finite. Say that it has n members.
  2. Where the premise says that each member of X has a value in Y, for a property that is functional and inverse
     functional, X has at most as many members as Y. The premise says this in both directions for `a` and `2a`, for `2a` and
     `bUNIONc`, for `a` and `b`, and for `b` and `c`. So all of them have n members.
  3. `b` and `c` are disjoint and `bUNIONc` is their union, so that has 2n members.
  4. n = 2n, so n = 0. A class without members is a subclass of `owl:Nothing`.

`WebOnt-imports-011` follows only if the imported document is read too.

## How an interpretation is built and checked

- **Built.** `interpretation.py` starts with the triples of the premise, the names of the vocabulary and the additions of
  `models.py`. The only lists are those of the premise, their tails and the empty list. The universe also has all values
  of the 33 datatypes. For each false statement it has the negative property assertion that Table 5.15 of the specification
  demands. So it is infinite. Then it computes each condition of the form "if and only if" until nothing changes.
- **Checked.** Other code, in `countermodel.py`, tests the conditions of Tables 5.1 to 5.15, and those of RDF, RDFS and the
  datatypes, by brute force on a finite part of the universe. The 33 cases together have 2,588,111 conditions of the form
  "if and only if". There are no errors. All premises are true and all conclusions are false.
- **Mistakes are noticed.** `scripts/test_w3c_owl2_evidence.py` tries wrong models, an extra class, list, restriction or
  pair, a changed table and a class with 1,000 members. It also takes triples away from the premises of proofs. No check
  is both proved and shown not to follow.

## What the programs do not check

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

These things were done by hand, and only reading can check them:

- How the value spaces of the datatypes overlap (from OWL 2 Syntax, section 4, and XML Schema). Only
  `WebOnt-I5.8-007` depends on it.
- That `owl:onProperties`, `owl:onDatatype`, `owl:withRestrictions` and `owl:datatypeComplementOf` have no pairs. No case
  among the 33 uses them.
- That the rules in `proofs.py` say the same as the tables of the specification.
- The triples of `Qualified-cardinality-boolean`, in `checks.py`. W3C has that case in Functional-Style Syntax only.
- That the 24 do follow under the Direct Semantics, as W3C says.

The checks `consistent` and `inconsistent` of the suite were not examined.

The premises and conclusions belong to W3C; see `NOTICE.txt` in `suites/w3c-owl2`.
