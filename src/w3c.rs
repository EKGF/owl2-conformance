//! The approved test cases of the W3C.

use crate::{Language, Semantics, embedded};
use conformance_core::index::CheckKind;
use conformance_core::profile::Profile;
use conformance_core::runner::Selection;
use conformance_core::suite::{Suite, SuiteError};

/// The approved test cases of OWL 2 of the W3C, with their known mistakes.
///
/// The methods select the checks that belong together. Each selection gets
/// its own table and report.
#[derive(Debug, Clone)]
pub struct W3c(Suite);

impl W3c {
    /// Opens the suite inside this crate.
    ///
    /// # Errors
    /// When its index is wrong, which the tests of this crate exclude.
    pub fn open() -> Result<Self, SuiteError> {
        Suite::open_embedded(embedded::w3c).map(Self)
    }

    /// The suite, for a selection of your own.
    #[must_use]
    pub const fn suite(&self) -> &Suite {
        &self.0
    }

    /// What follows from ontologies in OWL 2 RL, as RDF graphs. This is the
    /// selection for a product that applies the rules of OWL 2 RL.
    #[must_use]
    pub fn rl_with_rdf_based_semantics(&self) -> Selection {
        self.logic(Language::Rl, Semantics::RdfBased)
    }

    /// What follows from the ontologies in a language, and which of them have
    /// a contradiction.
    #[must_use]
    pub fn logic(&self, language: Language, semantics: Semantics) -> Selection {
        Selection::new(&self.0, language.into())
            .semantics(semantics.into())
            .kinds([
                CheckKind::Consistent,
                CheckKind::Inconsistent,
                CheckKind::Entails,
                CheckKind::NotEntails,
            ])
    }

    /// Which ontologies are in a language.
    #[must_use]
    pub fn membership(&self, language: Language) -> Selection {
        Selection::new(&self.0, language.into()).kinds([CheckKind::Member, CheckKind::NotMember])
    }

    /// Reading documents in RDF/XML.
    #[must_use]
    pub fn reading_rdf_xml(&self) -> Selection {
        self.reading(Profile::RDF11_XML)
    }

    /// Reading documents in the Functional-Style Syntax.
    #[must_use]
    pub fn reading_functional_syntax(&self) -> Selection {
        self.reading(Profile::OWL2_FUNCTIONAL)
    }

    fn reading(&self, syntax: Profile) -> Selection {
        Selection::new(&self.0, syntax.into()).kinds([CheckKind::Read, CheckKind::Refuse])
    }

    /// Whether documents in RDF/XML and in the Functional-Style Syntax state
    /// the same ontology.
    #[must_use]
    pub fn same_in_both_syntaxes(&self) -> Selection {
        Selection::new(&self.0, Profile::OWL2_FUNCTIONAL.into()).kinds([CheckKind::Same])
    }
}
