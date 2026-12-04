---
title: CI workflows
parent: devops
order: 1
permalink: /developer-guide/ci-workflows/
---
{% assign revision = site.source_revision | default: 'main' -%}
{% assign workflows = 'https://github.com/altosaurus/alto/blob/' | append: revision | append: '/.github/workflows' -%}
Alto uses GitHub Actions for continuous integration (CI). To investigate a pull request, open its **Checks** tab and select the failing job. To find a coverage report, preview, or test installer, open the workflow run’s summary and look under **Artifacts**. Scheduled and manually started runs also appear in the repository’s [Actions tab](https://github.com/altosaurus/alto/actions).

## Pull request checks

| Workflow | When it runs | What to look for |
| --- | --- | --- |
| Tests | On pull requests and pushes to `main` | The `scope` job reports which tests apply. Code changes run pytest on the oldest and newest supported Python versions. Documentation-only changes run the docs tests on one version. Housekeeping-only changes skip pytest. Pushes to `main` use the full Python matrix. [Tests workflow]({{ workflows }}/tests.yml) |
| Codecov | Called by Tests for code runs | The oldest Python job enforces patch coverage and attaches `coverage.xml` as `pytest-coverage`. Codecov uploads that same report. For a missed line, start with the pytest job. [Codecov workflow]({{ workflows }}/codecov.yml) |
| Ruff and Pyright | On pull requests touching each tool’s inputs and on every push to `main` | Ruff checks formatting and lint rules. Pyright checks types against the installed dependencies. Each has its own job log. [Ruff workflow]({{ workflows }}/ruff.yml) · [Pyright workflow]({{ workflows }}/pyright.yml) |

For the file-selection rules and the commands to reproduce the checks locally, see [Which checks run for which change]({{ '/development/#which-checks-run-for-which-change' | relative_url }}).

## Documentation previews and publication

- **Docs check** builds the proposed merge for every pull request targeting `main`. It imports the plugin tutorials, builds the Sphinx site, tests the rendered pages, and uploads the `docs-preview` artifact.

  :::{seealso}
  - [Docs check workflow]({{ workflows }}/docs-check.yml)
  :::

- **Publish docs preview** publishes a successful Docs check build and posts the preview link on the PR. When the PR merges into `main`, the workflow removes its preview. If an open PR’s preview is missing, check the build first and then the publisher.

  :::{seealso}
  - [Preview workflow]({{ workflows }}/docs-preview.yml)
  :::

- **Docs** publishes the versioned site to `gh-pages`. Relevant pushes to `main` refresh the development docs. A version tag builds that release’s documentation, and a maintainer can start the workflow manually to fill in a missing version.

  :::{seealso}
  - [Docs workflow]({{ workflows }}/docs.yml)
  :::

## Package checks and release candidates

1. **Test builds.** On pull requests that change packaging inputs, **Package** calls **Build packages** for Linux and Windows and runs its own Apple Silicon macOS job. Download the `linux`, `windows`, or `alto-macos-arm64-test` artifact to try the result. Maintainers can also run Package manually.

   :::{seealso}
   - [Package workflow]({{ workflows }}/package.yml)
   - [Build packages workflow]({{ workflows }}/build-packages.yml)
   :::

2. **Candidate build.** A maintainer starts **Release** on the versioned `main` commit. It calls the same Linux and Windows builds, signs the Windows installer, and calls Package with macOS notarization enabled. It assembles the verified files into the `release-candidate` artifact. The run summary records the artifact ID and ZIP digest for review.

   :::{seealso}
   - [Release workflow]({{ workflows }}/release.yml)
   :::

3. **Publication.** After review, a maintainer pushes an annotated version tag identifying that candidate. The tag starts a separate Release run that verifies the referenced artifact and publishes those exact downloads. For how PyInstaller produces each binary, see [Shared PyInstaller build]({{ '/developer-guide/releases/#shared-pyinstaller-build' | relative_url }}). For the files distributed with it, see [Published release]({{ '/developer-guide/releases/#published-release' | relative_url }}).

## Performance and plugin registration

| Workflow | Trigger and result |
| --- | --- |
| Budgets | Relevant pushes to `main` or a manual run time operations against fixed limits. A missed budget opens or updates a performance issue with the failing measurements. [Budgets workflow]({{ workflows }}/budgets.yml) |
| Performance | A daily run benchmarks `main`. A manual run can measure a specific tag or commit. Results accumulate on `asv-results`, and the run attaches `speed-graphs`. A slowdown over 30% triggers an issue only after a repeat comparison on the same runner confirms it. [Performance workflow]({{ workflows }}/performance.yml) |
| Register plugin | Applying `plugin-approved` to an open issue validates the registration form and prepares a registry change on a branch for review. [Register plugin workflow]({{ workflows }}/register-plugin.yml) |
