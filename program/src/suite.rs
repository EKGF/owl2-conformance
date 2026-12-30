//! The suite of the library `owl2-conformance`, put to our crates.
//!
//! `REPORT.md` comes from W3C's archive itself, read by `manifest.rs`. The
//! library has the same cases as one file per document, with its own list of
//! errata. Here our crates answer its questions, so the two have to agree.

use std::collections::BTreeMap;

use iri_rfc3987::Iri;
use owl2_conformance::conformance_core::Arguments;
use owl2_conformance::conformance_core::index::{CheckId, MediaType};
use owl2_conformance::conformance_core::judge::{Answer, ErratumAnswer, Grade, ProductErrorKind};
use owl2_conformance::conformance_core::product::{
    Asked, FactSink, ImportedInput, Input, Product, ProductIdentity, Question, Reply,
};
use owl2_conformance::conformance_core::runner::{Runner, Selection};
use owl2_conformance::{Language, W3c};
use tokio::io::AsyncReadExt as _;

use crate::closure::OntologyClosure;
use crate::imports::{ImportClosure, ImportedDeclarations};
use crate::label::Label;
use crate::mapping::MappingFailure;
use crate::ontology::ParsedOntology;
use crate::read::{DocumentScope, Parsed, PropertyRoles};
use crate::syntax::Syntax;
use crate::verdict::Verdict;

/// Our readers, the reverse mapping and the validator, as one product.
struct OurCrates;

impl Syntax {
    fn from_media_type(media_type: &MediaType) -> Option<Self> {
        match media_type.as_str() {
            "application/rdf+xml" => Some(Self::RdfXml),
            "text/owl-functional" => Some(Self::Functional),
            _ => None,
        }
    }
}

impl Label {
    fn from_profile(profile: &str) -> Option<Self> {
        match profile {
            "owl2-dl" => Some(Self::Dl),
            "owl2-el" => Some(Self::El),
            "owl2-ql" => Some(Self::Ql),
            "owl2-rl" => Some(Self::Rl),
            _ => None,
        }
    }
}

fn internal(error: impl std::fmt::Display) -> Answer {
    Answer::error(ProductErrorKind::Internal, error.to_string())
}

impl OurCrates {
    /// Reads one document. `Err` has the answer when it can't be read.
    async fn parse(input: &Input, name: &str) -> Result<Parsed, Answer> {
        let syntax = Syntax::from_media_type(input.media_type())
            .ok_or_else(|| Answer::Unsupported(input.media_type().to_string()))?;
        let scope = format!("urn:owl2-conformance:suite:{name}");
        let base = input.base().map_or(scope.as_str(), |base| base.as_str());
        let scope = DocumentScope::new(
            Iri::parse_owned(scope.clone()).map_err(|error| internal(format!("{error:?}")))?,
            Iri::parse_owned(base.to_owned()).map_err(|error| internal(format!("{error:?}")))?,
        );
        let mut text = Vec::new(); // bounded: one test document
        let mut document = input.open().await.map_err(internal)?;
        document.read_to_end(&mut text).await.map_err(internal)?;
        syntax
            .read(text.as_slice(), &scope, &PropertyRoles::default())
            .await
            .map_err(|failure| Answer::error(ProductErrorKind::Syntax, failure.0))
    }

    /// The documents that an ontology with `direct` imports is made of,
    /// besides itself. One that is not in the suite is an error.
    async fn closure(
        direct: &[Iri<String>],
        available: &[ImportedInput],
    ) -> Result<Result<ImportClosure, MappingFailure>, Answer> {
        // bounded: a handful of documents for each case
        let mut pending: Vec<String> = direct.iter().map(ToString::to_string).collect();
        let mut graphs = Vec::new();
        let mut declarations = ImportedDeclarations::default();
        while let Some(iri) = pending.pop() {
            let import = available
                .iter()
                .find(|import| import.iri.as_str() == iri)
                .ok_or_else(|| internal(format!("the suite does not have the import {iri}")))?;
            let iri = import.iri.as_str();
            if graphs.iter().any(|(seen, _)| *seen == iri) {
                continue;
            }
            let name = format!("import:{}", graphs.len());
            let Parsed::Graph(graph) = Self::parse(&import.input, &name).await? else {
                return Err(internal("an imported document is not in RDF/XML"));
            };
            let accepted = graph.accepted_items(&ImportedDeclarations::default()).await;
            let accepted = match accepted {
                Ok(accepted) => accepted,
                Err(failure) => return Ok(Err(failure)),
            };
            declarations.add(&accepted);
            pending.extend(accepted.imports().iter().map(ToString::to_string));
            graphs.push((iri, graph));
        }
        Ok(ImportClosure::map(declarations, &graphs).await)
    }

    /// The ontology of a document with what it imports, or why its graph is
    /// none of OWL 2 DL.
    async fn ontology(
        input: &Input,
        name: &str,
        available: &[ImportedInput],
    ) -> Result<Result<OntologyClosure, MappingFailure>, Answer> {
        let parsed = Self::parse(input, name).await?;
        let direct = match &parsed {
            Parsed::Ontology(ontology) => ontology.imports().to_vec(),
            Parsed::Graph(graph) => {
                match graph.accepted_items(&ImportedDeclarations::default()).await {
                    Ok(accepted) => accepted.imports().to_vec(),
                    Err(failure) => return Ok(Err(failure)),
                }
            }
        };
        let imports = match Self::closure(&direct, available).await? {
            Ok(imports) => imports,
            Err(failure) => return Ok(Err(failure)),
        };
        let ontology: ParsedOntology = match parsed {
            Parsed::Ontology(ontology) => *ontology,
            Parsed::Graph(graph) => match graph.to_ontology_with(imports.declarations()).await {
                Ok(ontology) => ontology,
                Err(failure) => return Ok(Err(failure)),
            },
        };
        Ok(Ok(imports.closure_of(OntologyClosure::alone(ontology))))
    }

    async fn same(documents: &[Input; 2], available: &[ImportedInput]) -> Result<Answer, Answer> {
        let [left, right] = documents;
        let left = Self::ontology(left, "left", available).await?;
        let right = Self::ontology(right, "right", available).await?;
        Ok(match (left, right) {
            (Ok(left), Ok(right)) => match left.root().structural_difference(right.root()) {
                None => Answer::Same,
                Some(difference) => Answer::Different(difference.to_string()),
            },
            (Err(failure), _) | (_, Err(failure)) => Answer::Different(failure.to_string()),
        })
    }

    async fn member(
        documents: &[Input],
        label: Label,
        available: &[ImportedInput],
    ) -> Result<Answer, Answer> {
        let mut undecided = None;
        for (index, document) in documents.iter().enumerate() {
            let name = format!("document:{index}");
            let Ok(closure) = Self::ontology(document, &name, available).await? else {
                return Ok(Answer::NotMember);
            };
            match closure.verdicts().await.map_err(internal)?.of(label) {
                Verdict::Member => {}
                Verdict::Excluded(_) => return Ok(Answer::NotMember),
                Verdict::Undecided(reason) => undecided = Some(reason.clone()),
                Verdict::Unread => return Err(internal("no verdict")),
            }
        }
        undecided.map_or(Ok(Answer::Member), |reason| {
            Err(Answer::error(ProductErrorKind::Limit, reason))
        })
    }
}

impl Product for OurCrates {
    fn identity(&self) -> Option<ProductIdentity> {
        None
    }

    fn reads(&self, media_type: &MediaType) -> bool {
        Syntax::from_media_type(media_type).is_some()
    }

    async fn answer(&self, question: &Question, _: &mut FactSink) -> Reply {
        let imports = &question.imports;
        let answer = match &question.asked {
            Asked::Reading { document } => match Self::parse(document, "document").await {
                Ok(_) => Ok(Answer::Accepted),
                Err(Answer::Error(error)) if error.kind == ProductErrorKind::Syntax => {
                    Ok(Answer::Refused)
                }
                Err(other) => Err(other),
            },
            Asked::Sameness { documents } => Self::same(documents, imports).await,
            Asked::Membership { documents, profile } => {
                match Label::from_profile(profile.as_str()) {
                    Some(label) => Self::member(documents, label, imports).await,
                    None => Err(Answer::Unsupported(profile.to_string())),
                }
            }
            _ => Err(Answer::Unsupported("our crates do not reason".to_owned())),
        };
        answer.unwrap_or_else(|other| other).into()
    }
}

/// How many checks got each grade, and every check that did not pass.
async fn grades(selection: Selection) -> BTreeMap<String, usize> {
    let log = std::env::temp_dir().join(format!(
        "owl2-conformance-{}-{}.log",
        std::process::id(),
        selection.to_string().replace("::", "-"),
    ));
    let arguments = Arguments {
        quiet: true,
        logfile: Some(log.to_string_lossy().into_owned()),
        ..Arguments::default()
    };
    let outcome = Runner::new(OurCrates)
        .select(selection)
        .run(&arguments)
        .await
        .expect("the suite runs");
    // Only what the runner prints; the assertions below say what is wrong.
    let _ = std::fs::remove_file(log);
    let [result] = outcome.results() else {
        panic!("one selection has one result");
    };
    assert!(result.is_complete());
    let mut failed: Vec<(&CheckId, String)> = Vec::new();
    let mut grades = BTreeMap::new();
    for record in &result.records {
        let grade = record.result.grade().expect("the suite is not damaged");
        if !matches!(grade, Grade::Passed | Grade::Erratum(_)) {
            failed.push((&record.check, format!("{:?}", record.result)));
        }
        *grades.entry(grade.to_string()).or_default() += 1;
    }
    assert!(failed.is_empty(), "{failed:#?}");
    grades
}

fn counts<const N: usize>(expected: [(Grade, usize); N]) -> BTreeMap<String, usize> {
    expected
        .into_iter()
        .map(|(grade, count)| (grade.to_string(), count))
        .collect()
}

const AS_CORRECTED: Grade = Grade::Erratum(ErratumAnswer::AsCorrected);

/// Without the imported document, every verdict would be about a part of the
/// ontology only.
#[tokio::test]
async fn an_import_that_the_suite_does_not_have_is_an_error() {
    let missing = Iri::parse_owned("http://example.org/missing".to_owned()).expect("an IRI");
    let Err(answer) = OurCrates::closure(&[missing], &[]).await else {
        panic!("the import was left out without a word");
    };
    assert_eq!(
        answer,
        internal("the suite does not have the import http://example.org/missing")
    );
}

/// `REPORT.md` (a) has 486 documents in RDF/XML; the library also asks for
/// the three imported ones.
#[tokio::test]
async fn our_readers_read_every_document() {
    let suite = W3c::open().expect("the suite is in the library");
    assert_eq!(
        grades(suite.reading_rdf_xml()).await,
        counts([(Grade::Passed, 489)])
    );
    assert_eq!(
        grades(suite.reading_functional_syntax()).await,
        counts([(Grade::Passed, 77), (AS_CORRECTED, 1)])
    );
}

/// `REPORT.md` (b) has two errata for Functional-Style Syntax and three for
/// RDF/XML. The sixth is the document of (a) that can't be read.
#[tokio::test]
async fn both_syntaxes_give_the_same_ontology() {
    let suite = W3c::open().expect("the suite is in the library");
    assert_eq!(
        grades(suite.same_in_both_syntaxes()).await,
        counts([
            (Grade::Passed, 51),
            (Grade::Erratum(ErratumAnswer::NoRightAnswer), 6)
        ])
    );
}

/// The errata are the ones of `REPORT.md` (d), and the answer is always the
/// corrected one.
#[tokio::test]
async fn the_validator_agrees_with_every_label() {
    let suite = W3c::open().expect("the suite is in the library");
    for (language, errata) in [
        (Language::Dl, 9),
        (Language::El, 13),
        (Language::Ql, 7),
        (Language::Rl, 8),
    ] {
        assert_eq!(
            grades(suite.membership(language)).await,
            counts([(Grade::Passed, 355 - errata), (AS_CORRECTED, errata)]),
            "{language:?}"
        );
    }
}
