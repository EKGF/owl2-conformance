"""Shows that the cases about values, lists and names find the mistakes they are for.

    python3 scripts/test_mistakes.py

Each mistake is one that a product can make. It is built into the program that proves the results, and the cases that belong to it
must then have another result. Standard library only.
"""
from collections.abc import Callable
from contextlib import AbstractContextManager
import json
import sys
from unittest.mock import patch

import check_rules
from check_rules import SUITE, Graph, Literals, Rule, Rules, holds, read

value, within, lists, of_list, meanings = Literals.value, Literals.within, Graph.lists, Rule.of_list, Rule.meanings
compare = Rule.compare
FIXED = ("owl:", "rdf:", "xsd:")


def compare_texts(literals: Literals, what: str, names: list[str], known: dict):
    if what in ("same", "other"):
        yield from (known | dict(zip(names, (left, right))) for left in literals.all for right in literals.all
                    if (left == right) == (what == "same"))
    else:
        yield from compare(literals, what, names, known)


def one_space_for_numbers(literal: str) -> tuple[str, object]:
    space, found = value(literal)
    return ("xsd:decimal", check_rules.Decimal(found)) if space == "xsd:double" else (space, found)


def moment_without_offset(literal: str) -> tuple[str, object]:
    space, found = value(literal)
    return (space, found[0] - found[1]) if space == "xsd:dateTime" else (space, found)


def plain_text_is(spaces: set[str] | None) -> Callable:
    def wrong(self: Literals, literal: str, datatype: str) -> bool | None:
        if datatype != "rdf:PlainLiteral" or not self.knows(datatype):
            return within(self, literal, datatype)
        return None if spaces is None else self.value(literal)[0] in spaces
    return wrong


def short_lists(self: Graph, node: str, before: tuple[str, ...] = ()):
    return (members for members in lists(self, node, before) if len(members) <= 32)


def lists_with_one_reading(self: Graph, node: str, before: tuple[str, ...] = ()):
    found = list(lists(self, node, before))
    return found if len(found) == 1 else []


def key(shares: Callable[[set, set], bool]) -> Callable:
    def wrong(self: Rule, graph: Graph, what: str, members: list[str], names: list[str], known: dict):
        if what != "key":
            yield from of_list(self, graph, what, members, names, known)
        elif all(shares(*({o for _, o in graph.linked(known[name], p)} for name in names[1:])) for p in members):
            yield known
    return wrong


def without(*rules: str, about: tuple[str, ...] = ("",)) -> Callable:
    """These rules do nothing if one of the two names, which come first in the rule, starts like this."""
    def wrong(self: Rule, graph: Graph, literals: Literals, body: list, known: dict):
        for meaning in meanings(self, graph, literals, body, known):
            if self.name not in rules or not any(meaning.get(self.body[0][place], "").startswith(about) for place in (0, 2)):
                yield meaning
    return wrong


def mistake(owner: type, name: str, wrong: Callable) -> AbstractContextManager:
    return patch.object(owner, name, staticmethod(wrong) if name in ("value", "compare") else wrong)


RENAME = ("eq-rep-s", "eq-rep-p", "eq-rep-o")
MISTAKES: dict[str, tuple[AbstractContextManager, set[str]]] = {
    "it compares the texts of literals": (mistake(Rule, "compare", compare_texts), {
        "prp-key-other-spelling", "cls-hv2-other-spelling", "prp-pdw-other-spelling", "prp-npa2-other-spelling",
        "cls-oo-other-spelling", "cls-maxc2-other-datatype"}),
    "a double can be an integer": (mistake(Literals, "value", one_space_for_numbers), {"prp-fp-integer-and-double"}),
    "it forgets the offset of a moment": (mistake(Literals, "value", moment_without_offset), {"dt-diff-time-zones"}),
    "it does not know rdf:PlainLiteral": (mistake(Literals, "within", plain_text_is(None)), {"dt-not-type-in-plain-text"}),
    "plain text has no language": (mistake(Literals, "within", plain_text_is({"xsd:string"})), {"dt-not-type-plain-text-not"}),
    "it reads lists of at most 32 members": (mistake(Graph, "lists", short_lists), {
        "prp-spo2-long", "prp-key-long", "cls-int1-long"}),
    "it reads no list with two values in one place": (mistake(Graph, "lists", lists_with_one_reading), {
        "cls-uni-two-in-one-place", "cls-oo-two-names-in-one-place"}),
    "a key needs all values to be the same": (mistake(Rule, "of_list", key(lambda a, b: bool(a) and a == b)), {
        "prp-key-one-shared-value"}),
    "a key may miss a value": (mistake(Rule, "of_list", key(lambda a, b: not (a and b) or bool(a & b))), {"prp-key-missing-not"}),
    "names of the standards have no other names": (mistake(Rule, "meanings", without(*RENAME, about=FIXED)), {
        "eq-rep-p-name-of-same", "eq-rep-p-name-of-type", "dt-not-type-two-names"}),
    "it only sees that things are the same if a fact says so": (
        mistake(Rule, "meanings", without("eq-trans", *RENAME)), {"eq-diff2-by-a-third-name"}),
}


def is_right(rules: Rules, case: dict) -> bool:
    documents = {document["name"]: read(SUITE / document["path"]) for document in case["documents"]}
    closure = rules.closure(documents["premise"])
    return all(holds(check["kind"], documents.get(check.get("goal"), set()), closure) == (check["kind"] in ("entails", "inconsistent"))
               for check in case["checks"])


def main() -> int:
    cases = {case["id"]: case for case in json.loads((SUITE / "index.json").read_text())["cases"]}
    wrong = []
    for name, (change, expected) in MISTAKES.items():
        rules = Rules(check_rules.RULES)
        with change:
            missed = {case for case in expected if is_right(rules, cases[case])}
        wrong += [f"{case} does not find this mistake: {name}" for case in sorted(missed)]
    print("\n".join(wrong) or f"{len(MISTAKES)} mistakes are found by the {len(set().union(*(found for _, found in MISTAKES.values())))} cases for them")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
