//! The suites in the crate are whole, and the selections have the right checks.

use owl2_conformance::conformance_core::Arguments;
use owl2_conformance::conformance_core::index::CheckKind::{
    self, Consistent, Entails, Inconsistent, Member, NotEntails, NotMember, Read, Same,
};
use owl2_conformance::conformance_core::index::{CheckQuestion, Index, MediaType};
use owl2_conformance::conformance_core::judge::Answer;
use owl2_conformance::conformance_core::judge::{ErratumAnswer, Failure, Grade};
use owl2_conformance::conformance_core::product::{
    Asked, FactSink, Product, ProductIdentity, Question, Reply,
};
use owl2_conformance::conformance_core::runner::{Runner, Selection};
use owl2_conformance::conformance_core::suite::Suite;
use owl2_conformance::{Language, RlRules, Semantics, W3c};
use std::collections::{BTreeMap, BTreeSet};
use std::path::Path;

/// Reads everything and finds nothing.
struct Nothing;

impl Product for Nothing {
    fn identity(&self) -> Option<ProductIdentity> {
        None
    }

    fn reads(&self, _: &MediaType) -> bool {
        true
    }

    async fn answer(&self, question: &Question, _: &mut FactSink) -> Reply {
        match question.asked {
            Asked::Consistency { .. } | Asked::Entailment { .. } => Reply::Facts {
                contradiction: false,
            },
            _ => Answer::Unsupported("it only looks for facts".into()).into(),
        }
    }
}

type Numbers = BTreeMap<CheckKind, usize>;

/// The results of a product that finds nothing, by kind of check.
async fn results(selection: Selection) -> BTreeMap<(CheckKind, String), usize> {
    // The runner always says what it does; here nobody has to read it.
    let log = selection.to_string().replace("::", "-");
    let log = Path::new(env!("CARGO_TARGET_TMPDIR"))
        .join(log)
        .with_extension("log");
    let arguments = Arguments {
        quiet: true,
        logfile: Some(log.to_string_lossy().into_owned()),
        ..Arguments::default()
    };
    let outcome = Runner::new(Nothing)
        .select(selection)
        .run(&arguments)
        .await
        .unwrap();
    let [result] = outcome.results() else {
        panic!("one selection has one result");
    };
    assert!(result.is_complete());
    let mut numbers = BTreeMap::new();
    for record in &result.records {
        let grade = record
            .result
            .grade()
            .expect("the suite is not damaged")
            .to_string();
        *numbers.entry((record.kind, grade)).or_default() += 1;
    }
    numbers
}

/// The number of checks of a selection, by kind.
async fn numbers(selection: Selection) -> Numbers {
    let mut numbers = Numbers::new();
    for ((kind, _), count) in results(selection).await {
        *numbers.entry(kind).or_default() += count;
    }
    numbers
}

async fn is_whole(suite: &Suite, folder: &str) {
    suite.verify().await.unwrap();
    let folder = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("suites")
        .join(folder);
    let index = std::fs::read(folder.join(Index::FILE_NAME)).unwrap();
    assert_eq!(suite.index().to_json().unwrap().as_bytes(), index);
    // No document is left over.
    let documents = suite.index().cases.iter().flat_map(|case| &case.documents);
    let named: BTreeSet<_> = documents
        .map(|document| folder.join(document.path.as_str()))
        .collect();
    let cases = std::fs::read_dir(folder.join("cases")).unwrap();
    let files = cases.flat_map(|case| std::fs::read_dir(case.unwrap().path()).unwrap());
    let found: BTreeSet<_> = files.map(|file| file.unwrap().path()).collect();
    assert_eq!(found, named);
    let unlisted: Vec<_> = suite.index().unlisted_profiles().into_iter().collect();
    assert!(unlisted.is_empty(), "{unlisted:?}");
}

#[tokio::test]
async fn the_suites_are_whole() {
    let (w3c, rules) = (W3c::open().unwrap(), RlRules::open().unwrap());
    is_whole(w3c.suite(), "w3c-owl2").await;
    is_whole(rules.suite(), "owl2-rl-rules").await;
    assert_eq!(w3c.suite().index().cases.len(), 355);
    assert_eq!(rules.suite().index().cases.len(), 163);
}

#[tokio::test]
async fn owl_2_rl_has_98_checks_and_7_of_them_are_wrong() {
    let selection = W3c::open().unwrap().rl_with_rdf_based_semantics();
    let nothing_found = Grade::PassedNothingFound.to_string();
    let failed = Grade::Failed(Failure::NothingFound).to_string();
    let as_corrected = Grade::Erratum(ErratumAnswer::AsCorrected).to_string();
    assert_eq!(
        results(selection).await,
        [
            ((Consistent, nothing_found.clone()), 54),
            ((Inconsistent, failed.clone()), 14),
            ((Entails, failed), 19),
            ((Entails, as_corrected), 7),
            ((NotEntails, nothing_found), 4),
        ]
        .into()
    );
}

/// Without a version in N-Triples a product that gives facts would get
/// "unsupported".
#[tokio::test]
async fn goals_can_be_compared_with_facts() {
    let suite = W3c::open().unwrap();
    let mut without = BTreeSet::new();
    for case in &suite.suite().index().cases {
        for check in &case.checks {
            if let CheckQuestion::Entails { goal, .. } | CheckQuestion::NotEntails { goal, .. } =
                &check.question
                && case.as_facts(&goal.normative).is_none()
            {
                without.insert(case.id.as_str());
            }
        }
    }
    assert!(without.is_empty(), "{without:?}");
}

#[tokio::test]
async fn the_rules_have_a_case_each() {
    let selection = RlRules::open().unwrap().all();
    let numbers = numbers(selection).await;
    assert_eq!(
        numbers,
        [
            (Consistent, 132),
            (Inconsistent, 31),
            (Entails, 79),
            (NotEntails, 37)
        ]
        .into()
    );
}

#[tokio::test]
async fn each_selection_has_only_its_own_kinds() {
    let suite = W3c::open().unwrap();
    for language in Language::ALL {
        let membership = numbers(suite.membership(language)).await;
        assert_eq!(membership.values().sum::<usize>(), 355, "{language:?}");
        assert!(
            membership
                .keys()
                .all(|kind| [Member, NotMember].contains(kind))
        );
        for semantics in Semantics::ALL {
            let logic = numbers(suite.logic(language, semantics)).await;
            let kinds = [Consistent, Inconsistent, Entails, NotEntails];
            assert!(
                logic.keys().all(|kind| kinds.contains(kind)),
                "{language:?} {semantics:?}"
            );
        }
    }
    assert_eq!(numbers(suite.reading_rdf_xml()).await, [(Read, 489)].into());
    assert_eq!(
        numbers(suite.reading_functional_syntax()).await,
        [(Read, 78)].into()
    );
    assert_eq!(
        numbers(suite.same_in_both_syntaxes()).await,
        [(Same, 57)].into()
    );
}
