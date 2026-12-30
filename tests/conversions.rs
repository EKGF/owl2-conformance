//! The versions in N-Triples have the facts of the originals in RDF/XML. Another
//! program made them, so the same mistake in both is not likely.

use owl2_conformance::W3c;
use owl2_conformance::conformance_core::index::Document;
use owl2_conformance::conformance_core::rdf::{
    Comparison, ComparisonLimit, FactReader, FactSet, FactSyntax,
};
use oxrdfxml::RdfXmlParser;
use std::fmt::Write as _;
use tokio::io::{AsyncRead, AsyncReadExt};

/// Literals of XML. The suite writes them in the canonical form that RDF/XML
/// asks for. The reader of this test keeps all namespaces, so its text differs.
const WITH_XML_LITERALS: [&str; 3] = [
    "WebOnt-miscellaneous-202",
    "WebOnt-miscellaneous-203",
    "WebOnt-miscellaneous-204",
];

async fn facts(source: impl AsyncRead + Unpin) -> FactSet {
    let mut reader = FactReader::new(source, FactSyntax::NTriples);
    let mut facts = FactSet::new(ComparisonLimit::default());
    while let Some(fact) = reader.next().await.unwrap() {
        facts.insert(fact).unwrap();
    }
    facts
}

fn read_again(document: &Document, text: &[u8]) -> String {
    let base = document
        .base
        .as_ref()
        .expect("every original has an address");
    let parser = RdfXmlParser::new().with_base_iri(base.as_str()).unwrap();
    let mut lines = String::new();
    for triple in parser.for_slice(text) {
        writeln!(lines, "{} .", triple.unwrap()).unwrap();
    }
    lines
}

#[tokio::test]
async fn every_conversion_has_the_facts_of_its_original() {
    let w3c = W3c::open().unwrap();
    let suite = w3c.suite();
    let (mut count, mut wrong) = (0, Vec::new());
    for case in &suite.index().cases {
        for document in case
            .documents
            .iter()
            .filter(|d| d.media_type.is_line_based_rdf())
        {
            let from = &document
                .derived_from
                .as_ref()
                .expect("the W3C has no N-Triples")
                .document;
            let original = case.document(from).unwrap();
            if original.media_type.as_str() != "application/rdf+xml" {
                continue;
            }
            let mut text = Vec::new();
            suite
                .open(original)
                .await
                .unwrap()
                .read_to_end(&mut text)
                .await
                .unwrap();
            let expected = facts(read_again(original, &text).as_bytes()).await;
            let ours = facts(suite.open(document).await.unwrap()).await;
            let result = expected.compare(&ours).unwrap();
            if WITH_XML_LITERALS.contains(&case.id.as_str()) {
                assert_ne!(
                    result,
                    Comparison::Same,
                    "{} is no exception any more",
                    case.id
                );
            } else if result != Comparison::Same {
                wrong.push(format!("{}: {result:?}", document.path));
            }
            count += 1;
        }
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
    assert_eq!(count, 489);
}
