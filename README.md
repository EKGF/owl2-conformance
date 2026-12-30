# owl2-conformance

**Test how well your product follows OWL 2: with the approved test cases of the W3C, and with small cases for each rule of
OWL 2 RL.**

OWL is the W3C's language for saying what the words in your data mean. This crate has questions such as "does this follow
from that?" and "is there a contradiction in this?", with the right answers. You connect your product through one trait of
[`conformance-core`](https://github.com/EKGF/conformance-core). It asks the questions, judges the answers and shows the results.

Your product depends on this crate, as a development dependency. This crate depends on no reader or reasoner.

## The suites

| Type | What it has |
| --- | --- |
| `W3c` | The 355 approved test cases of the W3C, with 3,084 checks. The files are as the W3C published them. Known mistakes are listed apart, with a reason |
| `RlRules` | 163 cases of our own, with 279 checks, for the 78 rules of OWL 2 RL |

`W3c` has selections of checks that belong together:

| Method | Checks |
| --- | --- |
| `rl_with_rdf_based_semantics()` | What follows from ontologies in OWL 2 RL, as RDF graphs. Take this one for a product that applies rules |
| `logic(language, semantics)` | The same for OWL 2 Full, DL, EL, QL or RL, with the Direct or the RDF-Based Semantics |
| `membership(language)` | Which ontologies are in a language |
| `reading_rdf_xml()`, `reading_functional_syntax()` | Which documents can be read |
| `same_in_both_syntaxes()` | Whether two documents in different syntaxes state the same ontology |

For another choice, use `Selection` of `conformance-core` with `W3c::suite()`.

## Connect a rules engine

Put this in `tests/owl2.rs`, and `harness = false` for that test in `Cargo.toml`:

```rust,no_run
use owl2_conformance::conformance_core::index::MediaType;
use owl2_conformance::conformance_core::judge::Answer;
use owl2_conformance::conformance_core::product::{
    Asked, FactSink, Product, ProductIdentity, Question, Reply,
};
use owl2_conformance::conformance_core::runner::Runner;
use owl2_conformance::{RlRules, W3c};
use std::process::ExitCode;

struct MyRules;

impl Product for MyRules {
    fn identity(&self) -> Option<ProductIdentity> {
        Some(ProductIdentity { name: "my-rules".into(), version: "1.0.0".into(), iri: None })
    }

    fn reads(&self, media_type: &MediaType) -> bool {
        ["application/rdf+xml", "text/turtle", "application/n-triples"].contains(&media_type.as_str())
    }

    async fn answer(&self, question: &Question, facts: &mut FactSink) -> Reply {
        let (Asked::Consistency { premise } | Asked::Entailment { premise, .. }) = &question.asked
        else {
            return Answer::Unsupported("it only applies rules".into()).into();
        };
        // Read the premise and what it imports from `question.imports`. Send its facts, and all that follow, in N-Quads.
        let _document = premise.open().await.expect("the suite is not damaged");
        facts.send_all("<urn:a> <urn:p> <urn:b> .\n".as_bytes()).await.expect("the facts are right");
        Reply::Facts { contradiction: false }
    }
}

#[tokio::main]
async fn main() -> ExitCode {
    let w3c = W3c::open().expect("the suite is in the crate");
    let rules = RlRules::open().expect("the suite is in the crate");
    Runner::new(MyRules).select(w3c.rl_with_rdf_based_semantics()).select(rules.all()).main().await
}
```

`cargo test --test owl2` then has a test for each check. A reasoner that proves things returns an answer, such as
`Answer::Proved`, and sends no facts.

There is no special trait for a reasoner or a rules engine. `Product` takes both kinds of answer, and another trait would save
no more than the three lines that choose the premise.

- **Facts that hold in every graph count too.** Some checks ask for them, such as "`owl:Thing` is a class". So send them.
- **Give each name its facts.** If your product keeps one name for things that are the same, write the facts for all names.
- **Follow `owl:imports`.** `question.imports` has the documents that a case needs. Never use the network.

## What the results say

The table has a row for each kind of check, and never one total. A product that does nothing already passes every check where
there is nothing to find: 58 of the 98 checks for OWL 2 RL with the RDF-Based Semantics. Those are in a column of their own.

Seven of those 98 checks are wrong themselves. They say that something follows, but it follows only under the Direct
Semantics. They count neither for nor against a product.

The rules of OWL 2 RL do not find everything that follows. So a product that has all the rules and nothing else does not pass all
the W3C's checks. `RlRules` asks only for what the rules find.

## The cases for the rules

- Each of the 78 rules has a case where it finds something.
- Where the last member of a list matters, there are cases with three members in which only the last ones decide.
- Some cases need a rule and the value of a literal: `-other-spelling` and `-other-datatype` in the name say that a number is written in
  two ways. For OWL 2 a value is more than what is equal: one moment with two time zone offsets is two values (`dt-diff-time-zones`).
- A list, a key or a chain of properties has no maximum. The cases with `-long` have 33 properties or 40 classes.
- In the rules, a list is short for some facts. So a place with two values makes two lists, and each counts
  (`cls-uni-two-in-one-place`).
- Negative cases look like the others, but nothing follows. The title says why.
- Each case with a goal also asks whether its premise is free of contradictions. From a contradiction follows everything, so an
  engine that sees one everywhere would pass without this.
- RDF cannot say that a literal is the subject of a fact. So the cases for `dt-type2`, `dt-eq`, `dt-diff` and `dt-not-type` look at what
  other rules make of such a fact.
- Eight rules say only what other rules say together: `eq-sym`, `eq-trans`, `prp-eqp1`, `prp-eqp2`, `cls-int2`, `cls-uni`, `cax-eqc1`
  and `cax-eqc2`. Without one of them a product still finds the same, and passes. That is right.

Some cases need the meaning of a datatype, such as that `"1"` and `"01"` are the same `xsd:integer`. OWL 2 RL always has these
datatypes, so the index does not list them. If one of these cases fails, look first at how your product handles them:

| Cases | Datatypes that they need |
| --- | --- |
| `cls-maxc1`, `cls-maxc2`, `cls-maxqc1`, `cls-maxqc2`, `cls-maxqc3`, `cls-maxqc4` | `xsd:nonNegativeInteger` |
| `dt-eq`, `dt-diff`, `dt-not-type`, `dt-not-type-two-names` | `xsd:integer` |
| `cls-hv2-other-spelling`, `cls-oo-other-spelling`, `prp-npa2-other-spelling`, `prp-pdw-other-spelling` | `xsd:integer` |
| `cls-maxc2-other-datatype` | `xsd:integer` and `xsd:nonNegativeInteger` |
| `prp-key-other-spelling` | `xsd:decimal` and `xsd:integer` |
| `prp-fp-integer-and-double` | `xsd:double` and `xsd:integer` |
| `dt-diff-time-zones` | `xsd:dateTime` |
| `dt-not-type-in-plain-text` | `rdf:PlainLiteral` and `xsd:integer` |
| `dt-type2` | `xsd:decimal` and `xsd:integer` |
| `dt-type1` | All datatypes of OWL 2 RL |

In all other cases the answer is the same without them. `scripts/check_rules.py` proves both.

The choice of the cases never comes from a product either: **the text decides whether there is a case, never what a product can do.** If the
text settles an answer, a case belongs here, also if no product that we know passes it. A product that fails it can say so in its list of
known failures, with the reason. If the text leaves the answer open, there is no case, also if all products agree.

The results come from the specification and not from a product. `sources/owl2-rl-rules/rules.txt` has the 78 rules
as in the specification, and `scripts/check_rules.py` applies them to every case. It also leaves out the rule that a case is about, to see
that the case depends on it. For a negative case this proves less, because the rules find only a part of what follows. The
reason in the title is an argument by hand.

## Checks

The repository also has a program that runs the W3C's test cases against the Legra OWL and RDF crates. It is not in this crate. It checks
that they (a) read every document, (b) get the same ontology from every syntax, (c) write an ontology and read it back unchanged, and
(d) say in which profiles it is.

| Page | What it has |
| --- | --- |
| [The program](https://ekgf.org/owl2-conformance/program/) | How to run it, and what each check does |
| [Results](https://ekgf.org/owl2-conformance/report/) | What passes and what fails |
| [Errata](https://ekgf.org/owl2-conformance/errata/) | The mistakes in the test cases that the program found |
| [Comparison with other tools](https://ekgf.org/owl2-conformance/competitors/) | The same tests with other crates, and their features |
| [Source of the test cases](https://ekgf.org/owl2-conformance/source/) | Where the W3C's test cases come from |

Up to version 0.0.11 this crate was that program. If you installed it with `cargo install owl2-conformance`, see the page about the program
for the new command.

## Work on the suites

| Command | What it does |
| --- | --- |
| `python3 scripts/split_w3c_owl2.py` | Writes `suites/w3c-owl2` from `corpus/` and `sources/w3c-owl2` |
| `uv run scripts/write_rules.py` | Writes `suites/owl2-rl-rules` from `sources/owl2-rl-rules/cases.toml` |
| `python3 scripts/check_rules.py` | Proves the results of the cases for the rules |
| `python3 scripts/test_mistakes.py` | Shows that cases about values, lists and names find the mistakes they are for |
| `python3 scripts/test_package.py` | Checks what is in the package, and its size |

The first two have the option `--check`: change nothing, and fail if something differs. Do not edit the files in `suites/`.

The W3C has its documents in RDF/XML or in the Functional-Style Syntax. The suite also has them in N-Triples, so that a conclusion can be
compared with the facts of a product. A test compares those made from RDF/XML with their originals through another program.

## Licence

The code and our own cases: Apache-2.0, see `LICENSE`. The test cases of the W3C and the files made from them: the W3C Document License, see
`suites/w3c-owl2/NOTICE.txt`.
