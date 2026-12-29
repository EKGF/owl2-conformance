//! Compares a committed page with the page that a run generates.
//!
//! The Version column of one of our own rows says with which version its
//! results were measured. That stays true when a newer version gives the same
//! results, so such a row needs no new table. Every other difference counts:
//! a result, a row, a column, a failed case, or the version of another tool.

use std::fmt;

/// What follows the name of our own crate in the first cell of its row.
const OURS: &str = "** (ours)";

/// How many lines one message shows.
const SHOWN: usize = 20;

/// One line of a page and the line that a run generates in its place.
struct Difference<'a> {
    /// Counted from 1.
    line: usize,
    committed: Option<&'a str>,
    generated: Option<&'a str>,
}

/// How a committed page differs from what a run generates.
pub struct Comparison<'a> {
    different: Vec<Difference<'a>>,
    /// Our own rows with the same results, measured with another version.
    remeasured: Vec<Difference<'a>>,
}

impl<'a> Comparison<'a> {
    pub fn between(committed: &'a str, generated: &'a str) -> Self {
        let (mut old, mut new) = (committed.lines(), generated.lines());
        let mut comparison = Self {
            different: Vec::new(),
            remeasured: Vec::new(),
        };
        for line in 1.. {
            let difference = Difference {
                line,
                committed: old.next(),
                generated: new.next(),
            };
            match (difference.committed, difference.generated) {
                (None, None) => break,
                (committed, generated) if committed == generated => {}
                (Some(committed), Some(generated)) if Self::same_results(committed, generated) => {
                    comparison.remeasured.push(difference);
                }
                _ => comparison.different.push(difference),
            }
        }
        comparison
    }

    /// Whether the page has to be written again.
    pub fn is_stale(&self) -> bool {
        !self.different.is_empty()
    }

    /// Our own rows whose results are the same with another version.
    pub fn remeasured(&self) -> impl fmt::Display {
        Lines(&self.remeasured)
    }

    /// The lines that make the page stale.
    pub fn different(&self) -> impl fmt::Display {
        Lines(&self.different)
    }

    /// Whether both lines are the same row of ours, apart from its version.
    fn same_results(committed: &str, generated: &str) -> bool {
        OwnRow::parse(committed).is_some_and(|row| OwnRow::parse(generated) == Some(row))
    }
}

/// A row of one of our own crates, without its version.
#[derive(PartialEq, Eq)]
struct OwnRow<'a> {
    name: &'a str,
    results: &'a str,
}

impl<'a> OwnRow<'a> {
    fn parse(line: &'a str) -> Option<Self> {
        let (name, rest) = line.strip_prefix("| **")?.split_once(" | ")?;
        let (version, results) = rest.split_once(" | ")?;
        (name.ends_with(OURS) && Self::is_version(version)).then_some(Self { name, results })
    }

    /// An unknown version is `?` in the table, and that must be seen.
    fn is_version(text: &str) -> bool {
        text.split('.').count() == 3 && text.split('.').all(|part| part.parse::<u64>().is_ok())
    }
}

struct Lines<'d, 'a>(&'d [Difference<'a>]);

impl fmt::Display for Lines<'_, '_> {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        for difference in self.0.iter().take(SHOWN) {
            writeln!(
                formatter,
                "line {}\n  committed: {}\n  generated: {}",
                difference.line,
                difference.committed.unwrap_or("<missing>"),
                difference.generated.unwrap_or("<missing>")
            )?;
        }
        match self.0.len().saturating_sub(SHOWN) {
            0 => Ok(()),
            more => writeln!(formatter, "and {more} more lines"),
        }
    }
}
