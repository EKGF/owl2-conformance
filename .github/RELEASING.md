# Release policy

Cargo is the version authority. The active [CI workflow](workflows/ci.yml)
uses the shared tested-main release actions of `legra-ai/github-actions`.

The first publishable Cargo version is 0.0.1. The shared planner preserves the
current version when no release tag exists; it does not invent the initial
version. Later alpha releases plan and prepare patch bumps automatically,
including features and breaking changes. Keep accurate Conventional Commit
breaking markers. Minor and major releases require explicit owner approval of
the exact version and scope in the release-approval environment.

Preparation is read-only outside main. On main it writes the version commit
through GitHub's API with the token of the run, so GitHub signs that commit.
The same run then tests that revision, including the freshly extracted Cargo
package (`scripts/test_package.py`). Only after those checks pass may the
publisher tag that same revision and publish the same crate version. The GitHub
release remains a draft until registry publication succeeds. No manual tagging
or direct Cargo publishing replaces this workflow.

The [comparison](workflows/comparison.yml) with other crates runs beside it. The
published crate contains none of it, so a release does not wait for it. It still
has to be green before a pull request is merged. It also runs on main, after each
merge and every day, and opens an issue there when it fails.

## No stored secrets

crates.io trusts this repository (trusted publishing) and gives each publish job
a token for 30 minutes. The crate's settings on crates.io name:

| Field | Value |
| --- | --- |
| Repository owner | `EKGF` |
| Repository name | `owl2-conformance` |
| Workflow filename | `ci.yml` |
| Environment | `crates-io` |

The publish job has to upload within 25 minutes, before the token expires. If it
fails, run the failed jobs of that run again before anything else is merged: they
ask for a new token and finish the same version.

Whoever renames the workflow, the environment or the repository has to change
them there too. The environment `crates-io` admits only the branch main.

## One published crate

This repository publishes the library `owl2-conformance` and nothing else. Its
version is `workspace.package.version` in the `Cargo.toml` at the root. The
program in `program/` has the same version and `publish = false`.

Dependencies go in one direction: `conformance-profiles` and `conformance-core`,
then this library, then the program and the products that use the library. So
the library never depends on our codecs.
