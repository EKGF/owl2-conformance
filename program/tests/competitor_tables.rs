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

/// What a run says that generates [`PAGE`] with `new` for `old`, and whether
/// the page is stale then.
fn told_after(old: &str, new: &str) -> (bool, String) {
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
    (comparison.is_stale(), told)
}

fn stale_after(old: &str, new: &str) -> bool {
    told_after(old, new).0
}

#[test]
fn the_same_page_is_not_stale() {
    let comparison = Comparison::between(PAGE, PAGE);
    assert!(!comparison.is_stale());
    assert_eq!(comparison.remeasured().to_string(), "");
}

#[test]
fn only_another_version_is_not_stale_and_both_versions_are_named() {
    for (name, old, new) in [
        ("**owl-xml-codec** (ours)", "0.0.32", "0.0.36"),
        ("horned-owl", "7.1.0", "7.2.0"),
    ] {
        let (stale, told) = told_after(old, new);
        assert!(!stale, "{told}");
        let versions = format!("{name}: the table has version {old}, this run tested {new}\n");
        assert!(told.contains(&versions), "{told}");
    }
}

#[test]
fn another_version_with_another_result_is_stale_and_both_versions_are_named() {
    for (name, old, new, before, after) in [
        (
            "**owl-xml-codec** (ours)",
            "0.0.32",
            "0.0.36",
            "75 / 77",
            "74 / 77",
        ),
        ("horned-owl", "7.1.0", "7.2.0", "50 / 57", "49 / 57"),
        ("horned-owl", "7.1.0", "7.2.0", "50 / 57", "51 / 57"),
    ] {
        let (stale, told) = told_after(&format!("{old} | {before}"), &format!("{new} | {after}"));
        assert!(stale, "{told}");
        let versions = format!("{name}: the table has version {old}, this run tested {new}\n");
        assert!(told.contains(&versions), "{told}");
        assert!(told.contains(before) && told.contains(after), "{told}");
    }
}

#[test]
fn a_changed_result_is_stale() {
    assert!(stale_after("75 / 77", "74 / 77"));
    assert!(stale_after("75 / 77", "76 / 77"));
    assert!(stale_after("50 / 57", "51 / 57"));
}

#[test]
fn another_failed_case_is_stale() {
    let committed = "format\timplementation\tsuite\tcase\nowlxml\thorned-owl\tRound trip\tone\n";
    let generated = committed.replace("one", "two");
    assert!(Comparison::between(committed, &generated).is_stale());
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
    assert!(stale_after("horned-owl", "horned-pest"));
    assert!(stale_after("owl-xml-codec", "owl-functional-codec"));
    assert!(stale_after("0.0.32", "?"));
    assert!(stale_after("7.1.0", "?"));
}
