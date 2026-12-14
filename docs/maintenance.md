# Maintaining WheelWitness

## Triage a report

1. Check the [security policy](../SECURITY.md) before requesting files. Move suspected security defects to private reporting. Ask for synthetic inputs if filenames or package details could be sensitive.
2. Record the checker revision, Python or browser version, release pair, wheel tags, selection filter, required files and observed decision. An invalid input is exit 2. A valid comparison with a policy violation is exit 1.
3. For a real regression, identify a consumer impact and a control case. For a false alarm, build a minimal unchanged pair that reproduces it. Use a separate baseline for a newly added platform. A missing release file and a missing installed path have different causes.
4. Turn a confirmed case into a test. Link the fix, document behavior changes and credit the reporter with their agreement. A setup question may need only an example or a clearer diagnostic.

The [release trial form](https://github.com/miriyaladhanwinn/wheelwitness/issues/new?template=release_trial.md) accepts one-time checks, false alarms and repeat use. When documenting a deployment, link to the project's public workflow or the maintainer’s own account of it with their permission. Keep historical replays, experiments and ongoing integrations distinct.

## Review changes

- Confirm the affected and control cases. Keep arbitrary inputs out of Python’s import path. Keep the CLI and unit tests offline. Network access in the optional helpers should be explicit, bounded and tied to documented sources.
- For rule changes, review the exit code, JSON, Markdown, quiet mode, waivers and representative platform combinations. Confirm the report-only Action still exposes failures and rejects invalid input.
- Look at the diff of every updated Action, runtime archive or lockfile. Check release tags and full commit IDs. Review [Dependabot alerts](https://github.com/miriyaladhanwinn/wheelwitness/security/dependabot) and rerun relevant tests before accepting changes. A release hash covers one artifact. Replacing an artifact also requires updating its digest and verifying the new source.
- Review the [offline suite](../CONTRIBUTING.md#run-the-offline-suite), [public replays](../demo/README.md) and [browser checks](../web/README.md#verify-changes) for changes affecting each surface. Keep GitHub job logs and the changelog specific enough for someone else to reproduce the decision.
- A contributor can use development tools of their choice. The author should understand the diff, check licensing and generated code, and report which tests actually ran. Keep private data and credentials out of tools, fixtures and issue threads.

## Verify a release

The [PyPI upload for 0.1.5](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/49278607004) reused the attested GitHub files. Both [PyPI downloads](https://pypi.org/project/wheelwitness/0.1.5/#files) were checked against the release manifest. To verify your copy, keep it in a separate folder and run `sha256sum --check /path/to/SHA256SUMS` there after verifying the GitHub manifest below.

The [v0.1.5 release](https://github.com/miriyaladhanwinn/wheelwitness/releases/tag/v0.1.5) was built on [this workflow run](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/49277782879) from [the tagged source](https://github.com/miriyaladhanwinn/wheelwitness/tree/v0.1.5). In a new empty directory with the GitHub CLI authenticated, verify all three attached artifacts against the expected source commit. Use the packaged source distribution for these checks. The source snapshots generated automatically by GitHub are different archives.

```sh
gh release download v0.1.5 --repo miriyaladhanwinn/wheelwitness
for file in SHA256SUMS wheelwitness-0.1.5-py3-none-any.whl wheelwitness-0.1.5.tar.gz; do
  gh attestation verify "$file" --repo miriyaladhanwinn/wheelwitness \
    --source-digest 68ca2ff9211f536dc1891ea559a1c7f4e6e9b1c9 --deny-self-hosted-runners || exit 1
done
sha256sum --check SHA256SUMS
```

For a future release, update the package version and changelog together. Review the baseline tag in the [build workflow](../.github/workflows/check.yml). Dispatch it from the reviewed main commit with attestation enabled. Confirm the installed wheel, source-distribution tests, composite Action and public replays pass. Verify the manifest and provenance before attaching the exact tested files to a release at that commit. Recheck the public download from a clean environment. The [browser update](../web/README.md#refresh-case-studies) has separate pinned inputs.

## Preview files for PyPI

The [release artifact workflow](../.github/workflows/release-artifacts.yml) has a manual preview. Enter the exact version in `pyproject.toml` and leave **publish** unchecked. For example, use `0.1.5` without a leading `v`. Open the summary and compare the two SHA-256 values with the GitHub release. The run retains `wheelwitness-distributions` for 14 days. A push or a preview without a version builds the checkout.

- If a matching `v<version>` release exists, the [selector](../ci/release_files.py) downloads the three attached files. It verifies all three attestations against the tag commit, main branch, signing workflow and GitHub-hosted builder. It checks the exact content of the checksum list before staging files. Changes to the README after release cannot silently create a different wheel for the same version.
- A failed lookup, missing asset, provenance error or digest mismatch stops the manual run. Check the tag, workflow run and attached files. Never replace an existing public release just to change metadata. Prepare a new version for a correction.
- If a successful lookup finds no release for that version, the workflow builds from the checkout. A future build may have different timestamps or inputs. To keep GitHub and PyPI bytes identical, publish the verified GitHub release first and preview it again.

The production job remains separate. It requires an explicit publish request on the upstream main branch, the `pypi` environment and a configured [PyPI Trusted Publisher](https://docs.pypi.org/trusted-publishers/using-a-publisher/). A successful preview verifies the inputs only. It does not test PyPI permissions or upload packages.

Run `python -m unittest discover -s ci` with Python 3.11+ for the offline release-selection and documentation tests. The public CLI continues to support Python 3.10.
