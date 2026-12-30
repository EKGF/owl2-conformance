//! When the committed tables of the comparison are stale, and when they are not.

#[path = "competitors/committed.rs"]
mod committed;

use committed::Comparison;

const PAGE: &str = "\
<!-- compliance:owlxml -->
| Implementation | Version | Same as reference | Round trip |
| --- | --- | --- | --- |
| **owl-xml-codec** (ours) | 0.0.32 | 75 / 77 | 349 / 349 |
| horned-owl | 7.1.0 | 50 / 57 | 485 / 485 |
<!-- /compliance:owlxml -->
";

/// Whether [`PAGE`] is stale when a run generates it with `new` for `old`.
fn stale_after(old: &str, new: &str) -> bool {
    assert_eq!(PAGE.matches(old).count(), 1, "{old}");
    let generated = PAGE.replace(old, new);
    let comparison = Comparison::between(PAGE, &generated);
    // The message names what changed, on whichever side it belongs.
    let told = if comparison.is_stale() {
        comparison.different().to_string()
    } else {
        comparison.remeasured().to_string()
    };
    assert!(told.contains("generated: "), "{told}");
    comparison.is_stale()
}

#[test]
fn the_same_page_is_not_stale() {
    let comparison = Comparison::between(PAGE, PAGE);
    assert!(!comparison.is_stale());
    assert_eq!(comparison.remeasured().to_string(), "");
}

#[test]
fn a_new_version_of_our_crate_with_the_same_results_is_not_stale() {
    assert!(!stale_after("0.0.32", "0.0.36"));
}

#[test]
fn a_changed_result_is_stale_with_and_without_a_new_version() {
    assert!(stale_after("75 / 77", "74 / 77"));
    assert!(stale_after("75 / 77", "76 / 77"));
    assert!(stale_after("0.0.32 | 75 / 77", "0.0.36 | 74 / 77"));
    assert!(stale_after("50 / 57", "51 / 57"));
}

#[test]
fn a_test_or_a_tool_that_comes_or_goes_is_stale() {
    assert!(stale_after("75 / 77", "75 / 78"));
    assert!(stale_after("0.0.32 | 75 / 77 |", "0.0.36 |"));
    assert!(stale_after("| 349 / 349 |", "| 349 / 349 | 1 / 1 |"));
    assert!(stale_after("| Round trip |", "| Writer |"));
    let horned = "| horned-owl | 7.1.0 | 50 / 57 | 485 / 485 |\n";
    assert!(stale_after(horned, ""));
    assert!(stale_after(horned, &horned.repeat(2)));
    let ours = "| **owl-xml-codec** (ours) | 0.0.32 | 75 / 77 | 349 / 349 |\n";
    assert!(stale_after(ours, ""));
}

#[test]
fn another_tool_or_a_missing_version_is_stale() {
    assert!(stale_after("7.1.0", "7.2.0"));
    assert!(stale_after("owl-xml-codec", "owl-functional-codec"));
    assert!(stale_after("0.0.32", "?"));
}
