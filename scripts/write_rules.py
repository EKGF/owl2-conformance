# /// script
# requires-python = ">=3.12"
# dependencies = ["rdflib==7.6.0"]
# ///
"""Write the suite owl2-rl-rules from sources/owl2-rl-rules/cases.toml.

    uv run scripts/write_rules.py           write suites/owl2-rl-rules
    uv run scripts/write_rules.py --check   only compare, and fail if something differs
"""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tomllib

import ntriples

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "sources/owl2-rl-rules/cases.toml"
FOLDER = ROOT / "suites/owl2-rl-rules"
PREFIXES = """@prefix : <http://example.org/> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""
PROFILES = ["owl2-rl-rdf-rules"]
SEMANTICS = ["owl2-rdf-based-semantics"]
SUITE = {
    "id": "owl2-rl-rules", "title": "A small case for each rule of OWL 2 RL",
    "source": "https://www.w3.org/TR/2012/REC-owl2-profiles-20121211/", "retrieved": None,
    "licence": "https://www.apache.org/licenses/LICENSE-2.0", "archive": None,
}


class Case:
    def __init__(self, entry: dict) -> None:
        self.id, self.title, self.kind = entry.pop("id"), entry.pop("title"), entry.pop("kind")
        # Only for people and for check_rules.py. In the index it would say that a product may recognize fewer datatypes.
        needs_datatypes = "datatypes" in entry
        entry.pop("datatypes", None)
        self.files = {"premise": self.facts(entry.pop("premise"))}
        if "goal" in entry:
            self.files["goal"] = self.facts(entry.pop("goal") + " .")
        if entry or ("goal" in self.files) != self.kind.endswith("entails"):
            raise ValueError(f"{self.id}: the fields do not fit the kind")
        if needs_datatypes and self.kind not in ("entails", "inconsistent"):
            raise ValueError(f"{self.id}: what does not follow, follows even less when fewer datatypes are recognized")

    @staticmethod
    def facts(turtle: str) -> bytes:
        return ntriples.convert(PREFIXES + turtle, "turtle").encode()

    def path(self, name: str) -> str:
        return f"cases/{self.id}/{name}.nt"

    def check(self, kind: str) -> dict:
        goal = {"goal": "goal", "goal_alternatives": []} if kind.endswith("entails") else {}
        return {"id": f"{self.id}/{kind}", "kind": kind, "premise": "premise", "premise_alternatives": [], **goal,
                "profiles": PROFILES, "semantics": SEMANTICS,
                "recognized_datatypes": None, "errata": [], "corrected": None}

    def record(self) -> dict:
        # From a contradiction follows everything, so a case with a goal also asks whether its premise is free of one.
        kinds = ["consistent", self.kind] if "goal" in self.files else [self.kind]
        return {
            "id": self.id, "name": self.id, "iri": None, "title": self.title, "origin": "own",
            "documents": [{
                "name": name, "path": self.path(name), "media_type": "application/n-triples", "base": None,
                "declared_encoding": None, "sha256": hashlib.sha256(content).hexdigest(), "derived_from": None,
            } for name, content in self.files.items()],
            "imports": [], "checks": [self.check(kind) for kind in kinds],
        }


def suite() -> dict[Path, bytes]:
    cases = sorted((Case(entry) for entry in tomllib.loads(SOURCE.read_text())["case"]), key=lambda case: case.id)
    if len({case.id for case in cases}) != len(cases):
        raise ValueError("two cases have the same id")
    index = {"format": 1, "suite": SUITE, "cases": [case.record() for case in cases], "errata": []}
    files = {Path(case.path(name)): content for case in cases for name, content in case.files.items()}
    return files | {Path("index.json"): (json.dumps(index, ensure_ascii=False, indent=2) + "\n").encode()}


def main() -> int:
    files = suite()
    if "--check" in sys.argv[1:]:
        found = {path.relative_to(FOLDER): path.read_bytes() for path in FOLDER.rglob("*") if path.is_file()}
        wrong = sorted(str(path) for path in files.keys() | found.keys() if files.get(path) != found.get(path))
        print("\n".join(f"differs: {path}" for path in wrong) or f"the same: {len(files)} files")
        return 1 if wrong else 0
    shutil.rmtree(FOLDER, ignore_errors=True)
    for path, content in files.items():
        (FOLDER / path).parent.mkdir(parents=True, exist_ok=True)
        (FOLDER / path).write_bytes(content)
    print(f"wrote {len(files)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
