#![doc = include_str!("../README.md")]

mod embedded;
mod language;
mod rl_rules;
mod w3c;

/// The runner, and what a product implements.
pub use conformance_core;
pub use language::{Language, Semantics};
pub use rl_rules::RlRules;
pub use w3c::W3c;
