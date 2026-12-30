//! A case for each rule of OWL 2 RL.

use crate::{Semantics, embedded};
use conformance_core::profile::Profile;
use conformance_core::runner::Selection;
use conformance_core::suite::{Suite, SuiteError};

/// Small cases for the 78 rules of OWL 2 RL, made for this crate.
///
/// Every rule has a case where it finds something. Many have one more where
/// something looks alike and nothing follows, or where the last member of a
/// list matters.
#[derive(Debug, Clone)]
pub struct RlRules(Suite);

impl RlRules {
    /// Opens the suite inside this crate.
    ///
    /// # Errors
    /// When its index is wrong, which the tests of this crate exclude.
    pub fn open() -> Result<Self, SuiteError> {
        Suite::open_embedded(embedded::rl_rules).map(Self)
    }

    /// The suite, for a selection of your own.
    #[must_use]
    pub const fn suite(&self) -> &Suite {
        &self.0
    }

    /// All checks.
    #[must_use]
    pub fn all(&self) -> Selection {
        Selection::new(&self.0, Profile::OWL2_RL_RDF_RULES.into())
            .semantics(Semantics::RdfBased.into())
    }
}
