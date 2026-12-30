"""Pack the library as Cargo publishes it, and test exactly that archive.

It must build and pass its tests on its own, without this repository around it.
The program in program/ is not in it.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parent.parent
CRATE = "owl2-conformance"
NOTES = "${{ runner.temp }}/CHANGELOG_RELEASE.md"
CORPUS = "corpus/owl2-testcases-all.rdf"
# Every file in Git below these has to be in the package.
PACKED = ("src", "suites", "tests", "build.rs", "LICENSE", "README.md", "Cargo.toml", "Cargo.lock")
FOLDERS = {"src", "suites", "tests"}
# crates.io refuses a package of more than 10 MB.
WARN_BYTES = 5_000_000
MAX_BYTES = 9_000_000


def output(*command: str) -> str:
    return subprocess.check_output(command, cwd=ROOT, text=True)


def check_release_policy(packages: list[dict]) -> dict:
    """The published package, after a look at what the release relies on."""
    published = [package for package in packages if package["publish"] != []]
    if [package["name"] for package in published] != [CRATE]:
        raise RuntimeError(f"only {CRATE} may be published")
    if len({package["version"] for package in packages}) != 1:
        raise RuntimeError("the program must have the version of the library")
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    # Generated release notes must live outside the checkout that Cargo packages.
    for field in ("output-file", "body_path"):
        if f"{field}: {NOTES}" not in workflow:
            raise RuntimeError(f"release notes {field} must point outside the Cargo package")
    if f"crate: {CRATE}\n" not in workflow:
        raise RuntimeError("the publisher must publish this crate")
    pin = hashlib.sha256((ROOT / CORPUS).read_bytes()).hexdigest()
    for page in (".github/workflows/ci.yml", "SOURCE.md"):
        if pin not in (ROOT / page).read_text():
            raise RuntimeError(f"{page} does not state the SHA-256 of {CORPUS}")
    library, = published
    for dependency in library["dependencies"]:
        if dependency.get("path") or not str(dependency.get("source", "")).startswith("registry+"):
            raise RuntimeError(f"{dependency['name']} is not a crates.io dependency")
    return library


def main() -> int:
    metadata = json.loads(output("cargo", "metadata", "--locked", "--no-deps", "--format-version", "1"))
    library = check_release_policy(metadata["packages"])
    name = f"{CRATE}-{library['version']}"
    tracked = output("git", "ls-files", "-z", *PACKED).split("\0")[:-1]
    env = os.environ.copy()
    env["RUSTUP_TOOLCHAIN"] = tomllib.loads(
        (ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    with tempfile.TemporaryDirectory(prefix="crate-package-") as temporary:
        directory = Path(temporary)
        subprocess.run(["cargo", "package", "--locked", "--no-verify", "--allow-dirty", "-p", CRATE,
                        "--target-dir", str(directory / "pkg")], cwd=ROOT, env=env, check=True)
        crate = directory / "pkg" / "package" / f"{name}.crate"
        size = crate.stat().st_size
        if size > MAX_BYTES:
            raise RuntimeError(f"the package has {size} bytes, more than {MAX_BYTES}")
        if size > WARN_BYTES:
            print(f"::warning::the package has {size} bytes, more than {WARN_BYTES}")
        with tarfile.open(crate) as bundle:
            names = {entry.removeprefix(f"{name}/") for entry in bundle.getnames()}
            missing = sorted(set(tracked) - names)
            if missing:
                raise RuntimeError(f"the package omits {missing[:5]}")
            unwanted = sorted(entry for entry in names if "/" in entry and entry.split("/")[0] not in FOLDERS)
            if unwanted:
                raise RuntimeError(f"the package has more than the library: {unwanted[:3]}")
            bundle.extractall(directory, filter="data")
        env["CARGO_TARGET_DIR"] = str(directory / "target")
        subprocess.run(["cargo", "test", "--locked"], cwd=directory / name, env=env, check=True)
        print(f"{name}.crate: {size} bytes, {len(names)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
