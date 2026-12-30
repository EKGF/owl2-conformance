//! The languages of OWL 2 and its two semantics.

use conformance_core::profile::{Profile, ProfileToken};

/// A language of OWL 2: which ontologies it allows.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Language {
    /// OWL 2 Full: every RDF graph.
    Full,
    /// OWL 2 DL.
    Dl,
    /// OWL 2 EL.
    El,
    /// OWL 2 QL.
    Ql,
    /// OWL 2 RL.
    Rl,
}

impl Language {
    /// All languages.
    pub const ALL: [Self; 5] = [Self::Full, Self::Dl, Self::El, Self::Ql, Self::Rl];

    /// The profile in the list of profiles.
    #[must_use]
    pub const fn profile(self) -> Profile {
        match self {
            Self::Full => Profile::OWL2_FULL,
            Self::Dl => Profile::OWL2_DL,
            Self::El => Profile::OWL2_EL,
            Self::Ql => Profile::OWL2_QL,
            Self::Rl => Profile::OWL2_RL,
        }
    }
}

impl From<Language> for ProfileToken {
    fn from(language: Language) -> Self {
        language.profile().into()
    }
}

/// What the statements of an ontology mean.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Semantics {
    /// The Direct Semantics. It is for ontologies in OWL 2 DL.
    Direct,
    /// The RDF-Based Semantics. It is for every RDF graph.
    RdfBased,
}

impl Semantics {
    /// Both.
    pub const ALL: [Self; 2] = [Self::Direct, Self::RdfBased];

    /// The profile in the list of profiles.
    #[must_use]
    pub const fn profile(self) -> Profile {
        match self {
            Self::Direct => Profile::OWL2_DIRECT_SEMANTICS,
            Self::RdfBased => Profile::OWL2_RDF_BASED_SEMANTICS,
        }
    }
}

impl From<Semantics> for ProfileToken {
    fn from(semantics: Semantics) -> Self {
        semantics.profile().into()
    }
}
