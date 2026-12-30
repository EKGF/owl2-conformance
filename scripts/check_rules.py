"""Prove the expected results of the suite owl2-rl-rules with the rules of the specification, and nothing else.

    python3 scripts/check_rules.py

It reads the rules in sources/owl2-rl-rules/rules.txt, which are the tables of the specification, and applies all of them to each
premise until nothing is new. Standard library only. It shows that:

- every goal that must follow does follow, and every contradiction that must be there is there;
- it is not so without the rule that the case is about. The rules repeat each other in some places; those are
  in REPEATED, with the rules that say the same;
- it is so with only the datatypes that `datatypes` names in cases.toml, or none if that is missing, and not without one
  of them. OWL 2 RL always recognizes all, so this only says what a case needs. A literal of another datatype is then a name of which nothing is known. xsd:string is always recognized;
- nothing follows that must not. That says less: a rule finds only a part of what follows. So each negative
  case also gives a reason why its goal does not follow.
"""
from datetime import datetime
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import sys
import tomllib

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "sources/owl2-rl-rules/rules.txt"
CASES = ROOT / "sources/owl2-rl-rules/cases.toml"
SUITE = ROOT / "suites/owl2-rl-rules"
PREFIXES = {
    "http://www.w3.org/1999/02/22-rdf-syntax-ns#": "rdf:", "http://www.w3.org/2000/01/rdf-schema#": "rdfs:",
    "http://www.w3.org/2002/07/owl#": "owl:", "http://www.w3.org/2001/XMLSchema#": "xsd:", "http://example.org/": ":",
}
# These rules only say what others say together, so their cases hold without them too.
REPEATED = {
    "eq-sym": "eq-ref and eq-rep-s", "eq-trans": "eq-rep-s or eq-rep-o",
    "prp-eqp1": "scm-eqp1 and prp-spo1", "prp-eqp2": "scm-eqp1 and prp-spo1",
    "cax-eqc1": "scm-eqc1 and cax-sco", "cax-eqc2": "scm-eqc1 and cax-sco",
    "cls-int2": "scm-int and cax-sco", "cls-uni": "scm-uni and cax-sco",
}
WHOLE = {"xsd:integer", "xsd:nonNegativeInteger"}
ALWAYS = "xsd:string"
NUMBERS = WHOLE | {"xsd:decimal"}
TEXTS = {ALWAYS, "rdf:PlainLiteral"}
OTHERS = {"xsd:double", "xsd:dateTime"}
# A text with a language, which has no datatype that OWL 2 RL knows by name. Its values are in rdf:PlainLiteral.
WITH_LANGUAGE = "rdf:langString"
TERM = re.compile(r'<([^>]*)>|(_:\w+)|"((?:[^"\\]|\\.)*)"(?:\^\^<([^>]*)>|@([\w-]+))?')

type Fact = tuple[str, str, str]
type Meaning = dict[str, str]


def short(iri: str) -> str:
    for start, prefix in PREFIXES.items():
        if iri.startswith(start):
            return prefix + iri.removeprefix(start)
    return iri


def read(path: Path) -> set[Fact]:
    """The facts of a document in N-Triples, with short names."""
    facts = set()
    for line in path.read_text().splitlines():
        terms = []
        for iri, blank, text, datatype, language in TERM.findall(line):
            literal = f'"{text}@{language.lower()}"^^{WITH_LANGUAGE}' if language \
                else f'"{text}"^^{short(datatype) if datatype else ALWAYS}'
            terms.append(short(iri) if iri else blank or literal)
        facts.add(tuple(terms))
    return facts


class Literals:
    """Compares values, as identity in XML Schema 1.1 has it. It knows the datatypes of the cases, and no others."""

    def __init__(self, facts: set[Fact], datatypes: set[str] | None, in_rules: set[str]) -> None:
        self.datatypes = datatypes
        # A rule can name a value too, such as the 1 of cls-maxc2, and dt-eq holds for that one as well.
        literals = sorted({term for fact in facts for term in fact if term.startswith('"')} | in_rules)
        self.all = [literal for literal in literals if self.knows(literal.rsplit('"^^', 1)[1])]

    def knows(self, datatype: str) -> bool:
        """Whether the datatype is recognized. None recognizes all, as OWL 2 does."""
        return self.datatypes is None or datatype in (ALWAYS, WITH_LANGUAGE) or datatype in self.datatypes

    @staticmethod
    def value(literal: str) -> tuple[str, object]:
        """The primitive datatype of a value, whose value spaces have nothing in common, and which value it is."""
        text, datatype = literal[1:].rsplit('"^^', 1)
        if datatype in (ALWAYS, WITH_LANGUAGE):
            return datatype, text
        try:
            if datatype in NUMBERS:
                return "xsd:decimal", Decimal(text)
            if datatype == "xsd:double":
                # As text, because 0.0 and -0.0 are two values.
                return datatype, repr(float(text))
            if datatype == "xsd:dateTime":
                # The offset is a part of the value.
                moment = datetime.fromisoformat(text)
                return datatype, (moment.replace(tzinfo=None), moment.utcoffset())
        except (InvalidOperation, ValueError):
            raise ValueError(f"{literal} has no value") from None
        raise ValueError(f"no case may have a literal of {datatype}")

    def within(self, literal: str, datatype: str) -> bool | None:
        """Whether the value is in the datatype, or None if this program does not know the datatype."""
        if not self.knows(datatype) or literal not in self.all or datatype not in NUMBERS | TEXTS | OTHERS:
            return None
        space, value = self.value(literal)
        if datatype == "rdf:PlainLiteral":
            return space in (ALWAYS, WITH_LANGUAGE)
        if datatype not in NUMBERS or space != "xsd:decimal":
            return space == datatype
        return (datatype == "xsd:decimal" or value == value.to_integral_value()) \
            and (datatype != "xsd:nonNegativeInteger" or value >= 0)


class Graph:
    def __init__(self, facts: set[Fact]) -> None:
        self.facts: set[Fact] = set()
        self.by_property: dict[str, set[Fact]] = {}
        self.add(facts)

    def add(self, facts: set[Fact]) -> None:
        self.facts |= facts
        for fact in facts:
            self.by_property.setdefault(fact[1], set()).add(fact)

    def match(self, pattern: Fact, known: Meaning):
        wanted = tuple(known.get(term, term) for term in pattern)
        facts = self.facts if wanted[1].startswith("?") else self.by_property.get(wanted[1], ())
        for fact in facts:
            meaning = dict(known)
            if all((meaning.setdefault(w, f) if w.startswith("?") else w) == f for w, f in zip(wanted, fact)):
                yield meaning

    def lists(self, node: str, before: tuple[str, ...] = ()):
        """The members of each list that starts at the node. LIST in the specification is short for some facts, so a node with
        two values for rdf:first is the start of two lists, and one without an end is the start of none."""
        if node == "rdf:nil":
            yield []
            return
        if node in before:
            raise ValueError(f"{node}: no case may have a list that comes back to itself")
        rests = sorted(self.linked(node, "rdf:rest"))
        for _, first in sorted(self.linked(node, "rdf:first")):
            for _, rest in rests:
                yield from ([first, *others] for others in self.lists(rest, (*before, node)))

    def linked(self, start: str | None, by: str) -> set[tuple[str, str]]:
        return {(s, o) for s, _, o in self.by_property.get(by, ()) if start in (None, s)}


class Rule:
    """A line of rules.txt."""

    def __init__(self, line: str) -> None:
        self.name, text = line.split(": ", 1)
        body, head = text.split("=>")
        self.body = [part.split() for part in body.split(" . ") if part.strip()]
        self.head = None if head.strip() == "false" else [self.atom(part.split()) for part in head.split(" . ")]

    def meant(self, literals: Literals) -> bool:
        """Whether the literals in the rule itself have a meaning."""
        return all(literals.knows(word.rsplit('"^^', 1)[1]) for words in self.body for word in words if word.startswith('"'))

    def heads(self, literals: Literals) -> list[Fact]:
        """What the rule gives. It says that a name is a datatype only of those that are recognized."""
        named = (atom for atom in self.head if atom[0].startswith(("xsd:", "rdf:")) and atom[2] == "rdfs:Datatype")
        unknown = {atom for atom in named if not literals.knows(atom[0])}
        return [atom for atom in self.head if atom not in unknown]

    @staticmethod
    def atom(words: list[str]) -> Fact:
        subject, predicate, value = words
        return subject, "rdf:type" if predicate == "a" else predicate, value

    def meanings(self, graph: Graph, literals: Literals, body: list[list[str]], known: Meaning):
        if not body:
            yield known
            return
        first, *others = body
        for meaning in self.condition(graph, literals, first, known):
            yield from self.meanings(graph, literals, others, meaning)

    def condition(self, graph: Graph, literals: Literals, words: list[str], known: Meaning):
        """The ways in which one condition of the rule can hold."""
        if words[0].startswith(("?", "owl:", "rdf:")):
            yield from graph.match(self.atom(words), known)
            return
        what, *names = words
        if what in ("type", "same", "other", "outside"):
            yield from self.compare(literals, what, names, known)
            return
        for members in graph.lists(known[names[0]]):
            yield from self.of_list(graph, what, members, names, known)

    def of_list(self, graph: Graph, what: str, members: list[str], names: list[str], known: Meaning):
        match what:
            case "some":
                yield from (known | {names[1]: member} for member in members)
            case "two":
                pairs = ((a, b) for i, a in enumerate(members) for b in members[i + 1:])
                yield from (known | dict(zip(names[1:], pair)) for pair in pairs)
            case "all":
                if members and all((known[names[1]], "rdf:type", member) in graph.facts for member in members):
                    yield known
            case "key":
                x, y = (known[name] for name in names[1:])
                shared = [{o for _, o in graph.linked(x, p)} & {o for _, o in graph.linked(y, p)} for p in members]
                if members and all(shared):
                    yield known
            case "chain":
                ends = graph.linked(None, members[0]) if members else set()
                for member in members[1:]:
                    ends = {(a, c) for a, b in ends for _, c in graph.linked(b, member)}
                yield from (known | dict(zip(names[1:], pair)) for pair in ends)
            case _:
                raise ValueError(f"{self.name}: {what} is unknown")

    @staticmethod
    def compare(literals: Literals, what: str, names: list[str], known: Meaning):
        if what == "outside":
            literal, datatype = (known[name] for name in names)
            if literal.startswith('"') and literals.within(literal, datatype) is False:
                yield known
            return
        for left in literals.all:
            rights = sorted(filter(literals.knows, NUMBERS | TEXTS | OTHERS)) if what == "type" else literals.all
            for right in rights:
                holds = literals.within(left, right) if what == "type" \
                    else (literals.value(left) == literals.value(right)) == (what == "same")
                if holds:
                    yield known | dict(zip(names, (left, right)))


class Rules:
    def __init__(self, path: Path) -> None:
        lines = path.read_text().splitlines()
        self.all = [Rule(line) for line in lines if line and not line.startswith("#")]
        if len(self.all) != 78 or len({rule.name for rule in self.all}) != 78:
            raise ValueError(f"{path} must have each of the 78 rules once")
        self.literals = {word for rule in self.all for words in rule.body for word in words if word.startswith('"')}

    def closure(self, premise: set[Fact], without: str | None = None,
                datatypes: set[str] | None = None) -> tuple[Graph, bool]:
        """Everything that the rules give, and whether that has a contradiction."""
        graph, literals = Graph(premise), Literals(premise, datatypes, self.literals)
        contradiction = False
        while True:
            new: set[Fact] = set()
            for rule in self.all:
                if rule.name == without or not rule.meant(literals):
                    continue
                for meaning in rule.meanings(graph, literals, rule.body, {}):
                    if rule.head is None:
                        contradiction = True
                    else:
                        new |= {tuple(meaning.get(term, term) for term in atom) for atom in rule.heads(literals)}
            new -= graph.facts
            if not new:
                return graph, contradiction
            graph.add(new)


def holds(kind: str, goal: set[Fact], closure: tuple[Graph, bool]) -> bool:
    """Whether the rules find what the check asks for."""
    graph, contradiction = closure
    if kind in ("consistent", "inconsistent"):
        return contradiction
    return contradiction or goal <= graph.facts


def main() -> int:
    rules = Rules(RULES)
    names = {rule.name for rule in rules.all}
    needed = {case["id"]: set(case.get("datatypes", [])) for case in tomllib.loads(CASES.read_text())["case"]}
    index = json.loads((SUITE / "index.json").read_text())
    wrong, repeated, tested, checks = [], set(), set(), 0
    for case in index["cases"]:
        documents = {document["name"]: SUITE / document["path"] for document in case["documents"]}
        premise = read(documents["premise"])
        rule = next(name for name in names if re.fullmatch(rf"{name}(-[a-z].*)?", case["id"]))
        closure, less = rules.closure(premise), rules.closure(premise, without=rule)
        for check in case["checks"]:
            checks += 1
            kind = check["kind"]
            goal = read(documents[check["goal"]]) if "goal" in check else set()
            if any("_:" in term for fact in goal for term in fact):
                wrong.append(f"{check['id']}: a goal of this suite has no blank nodes")
            expected = kind in ("entails", "inconsistent")
            if holds(kind, goal, closure) != expected:
                wrong.append(f"{check['id']}: the rules say otherwise")
            if expected:
                named = needed[case["id"]]
                if not holds(kind, goal, rules.closure(premise, datatypes=named)):
                    wrong.append(f"{check['id']}: it needs more than the datatypes {sorted(named)}")
                for datatype in sorted(named):
                    if holds(kind, goal, rules.closure(premise, datatypes=named - {datatype})):
                        wrong.append(f"{check['id']}: it does not need {datatype}")
                tested.add(rule)
                if holds(kind, goal, less):
                    repeated.add(rule)
    if tested != names:
        wrong.append(f"no case for {sorted(names - tested)}")
    if repeated != REPEATED.keys():
        wrong.append(f"other rules say the same as {sorted(repeated)}, and REPEATED has {sorted(REPEATED)}")
    print("\n".join(wrong) or f"{checks} checks of {len(index['cases'])} cases agree with the 78 rules")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
