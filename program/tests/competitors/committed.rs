//! Compares a committed page with the page that a run generates.
//!
//! The Version column says with which version the results of a row were
//! measured. That stays true when another version gives the same results, so
//! such a row needs no new table. Every other difference counts: a result, a
//! row, a column or a failed case.

use std::fmt;

/// How many lines one message shows.
const SHOWN: usize = 20;

/// One line of a page and the line that a run generates in its place.
struct Difference<'a> {
    /// Counted from 1.
    line: usize,
    committed: Option<&'a str>,
    generated: Option<&'a str>,
}

impl<'a> Difference<'a> {
    /// The row of the table and the row of the run, if both are of one tool.
    fn rows(&self) -> Option<(ToolRow<'a>, ToolRow<'a>)> {
        let committed = ToolRow::parse(self.committed?)?;
        let generated = ToolRow::parse(self.generated?)?;
        (committed.name == generated.name).then_some((committed, generated))
    }

    /// Whether only the version of the tool differs.
    fn has_same_results(&self) -> bool {
        self.rows()
            .is_some_and(|(committed, generated)| committed.results == generated.results)
    }
}

/// How a committed page differs from what a run generates.
pub struct Comparison<'a> {
    different: Vec<Difference<'a>>,
    /// Rows with the same results, measured with another version.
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
                _ if difference.has_same_results() => comparison.remeasured.push(difference),
                _ => comparison.different.push(difference),
            }
        }
        comparison
    }

    /// Whether the page has to be written again.
    pub fn is_stale(&self) -> bool {
        !self.different.is_empty()
    }

    /// The rows whose results are the same with another version.
    pub fn remeasured(&self) -> impl fmt::Display {
        Lines(&self.remeasured)
    }

    /// The lines that make the page stale.
    pub fn different(&self) -> impl fmt::Display {
        Lines(&self.different)
    }
}

/// The row of one tool in a table of results.
struct ToolRow<'a> {
    name: &'a str,
    version: &'a str,
    results: &'a str,
}

impl<'a> ToolRow<'a> {
    fn parse(line: &'a str) -> Option<Self> {
        let (name, rest) = line.strip_prefix("| ")?.split_once(" | ")?;
        let (version, results) = rest.split_once(" | ")?;
        Self::is_version(version).then_some(Self {
            name,
            version,
            results,
        })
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
            write!(formatter, "line {}", difference.line)?;
            if let Some((table, run)) = difference.rows()
                && table.version != run.version
            {
                write!(
                    formatter,
                    ", {}: the table has version {}, this run tested {}",
                    table.name, table.version, run.version
                )?;
            }
            writeln!(
                formatter,
                "\n  committed: {}\n  generated: {}",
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
