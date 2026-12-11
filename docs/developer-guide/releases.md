---
title: Releases
parent: devops
order: 2
permalink: /developer-guide/releases/
---
{% assign revision = site.source_revision | default: 'main' -%}
{% assign source = 'https://github.com/altosaurus/alto/blob/' | append: revision -%}
A maintainer starts the Release workflow on the versioned `main` commit to build a release candidate. GitHub Actions checks the changelog entry and the update signing key before starting the three native builds. Each runner then packages its own Python interpreter, Qt libraries, and executable for the operating system and processor that will run Alto.

:::{seealso}
- [Release workflow]({{ source }}/.github/workflows/release.yml)
:::

To trace which workflow builds each platform and how the tag selects the reviewed downloads, see [Package checks and release candidates]({{ '/developer-guide/ci-workflows/#package-checks-and-release-candidates' | relative_url }}).

## Release workflow

{% include release-workflow.html %}

## Preflight

When a maintainer starts a release on `main`, the `check` job in `release.yml` verifies that the version has release notes and that Alto can sign an update. Both checks must pass before the native builds start.

### Release notes from the changelog

`release.yml` calls `scripts/changelog_section.py` twice. The script reads `CHANGELOG.md` and prints the Markdown for one version. For example, both `0.0.4` and `v0.0.4` select the entry headed `## [0.0.4] - 2026-12-03`. The output starts below that heading, keeps subheadings such as `### Added` and their bullets, and stops at the next version heading or the changelog’s link definitions.

1. **Before the native builds**, the **Check release notes** step reads the version from `pyproject.toml` and runs `python3 scripts/changelog_section.py "$version" > /dev/null`. The workflow discards the text and uses the script’s exit status. If the entry is missing or empty, the script writes the reason to the job log and exits with status 1, stopping the build.
2. **After tag verification**, the **Prepare release notes** step runs `python3 scripts/changelog_section.py "${GITHUB_REF_NAME}" > notes.md`. Here the argument is the tag name, such as `v0.0.4`, and the output becomes the opening of the GitHub release notes. The workflow appends download instructions, then passes the notes to the publishing script.

:::{seealso}
- [Release workflow]({{ source }}/.github/workflows/release.yml)
- [Changelog extraction script]({{ source }}/scripts/changelog_section.py)
- [Alto changelog]({{ source }}/CHANGELOG.md)
:::

### Update signing key

Alto uses an Ed25519 key pair so an installed copy can verify a release before installing an update. GitHub Actions holds the **private key** in the repository secret `ALTO_SIGNING_KEY`. Each packaged copy of Alto carries the **public keys** it trusts in `UPDATE_PUBLIC_KEYS` in `alto/updates.py`.

During preflight, the workflow calls `scripts/sign_release.py` to sign a temporary file. The script checks the signature against the public keys in the checkout. A missing, invalid, or mismatched private key stops the workflow here. Later, the candidate job uses the same script to sign `SHA256SUMS`, the list of release file checksums. Alto’s updater verifies `SHA256SUMS.sig` with a public key it already trusts, then checks the downloaded package against its entry in the signed list.

For a planned key change, existing installations need a release that introduces the new public key before the workflow switches to the new private key.

1. Generate a replacement pair locally with `python scripts/make_signing_key.py`. It prints both keys. Keep the new private key in secure offline storage and add only the new public key to `UPDATE_PUBLIC_KEYS`, alongside the current one.
2. Publish a transition release with both public keys, using the **current private key**. Existing installations can verify this release and, once updated, trust the replacement key too.
3. After users have had time to install the transition release, replace `ALTO_SIGNING_KEY` under the repository’s **Settings → Secrets and variables → Actions**. The next release runs preflight with the new private key. Installations that skipped the transition need to install the transition release or a newer version manually. A later release can remove the retired public key.

:::{seealso}
- [Signing key generator]({{ source }}/scripts/make_signing_key.py)
- [Release signing script]({{ source }}/scripts/sign_release.py)
- [Trusted update keys]({{ source }}/alto/updates.py)
- [Update download verification]({{ source }}/alto/selfupdate.py)
:::

## Build packages

After preflight passes, the `build` job in `release.yml` calls `.github/workflows/build-packages.yml`. Its `linux` and `windows` jobs run in parallel, each building and testing a package on its own operating system. Each job uploads its results as GitHub Actions artifacts for later jobs in the same release run. A separate `macos` job in `release.yml` calls `package.yml` to build the [macOS disk image](#macos-disk-image) alongside them.

:::{seealso}
- [Build packages workflow]({{ source }}/.github/workflows/build-packages.yml)
- [Calling release workflow]({{ source }}/.github/workflows/release.yml)
:::

### Shared PyInstaller build

Both runners use the CPython version pinned in `packaging/python-version`. Each build script calls `scripts/build_environment.py`, which uses uv and the committed lockfile to install the runtime libraries and packaging tools, builds Alto with the locked setuptools backend, and records the installed versions. Each script then runs PyInstaller with the same recipe, `packaging/alto.spec`. The recipe starts at `packaging/launcher.py`, which calls `alto.__main__.main()`, the same function that starts the app when you run `python -m alto`.

:::{seealso}
- [Build environment script]({{ source }}/scripts/build_environment.py)
- [Launcher]({{ source }}/packaging/launcher.py)
- [PyInstaller recipe]({{ source }}/packaging/alto.spec)
:::

PyInstaller follows the launcher’s imports and bundles Alto’s Python bytecode into a native executable that starts the bundled interpreter. The recipe collects the libraries and data the program loads at runtime, including PySide6, Qt plugins, notation fonts, and sound recordings. A learner can run the resulting bundle without installing Python or Qt. The last packaging step determines how that bundle reaches the learner.

### Linux archive

On Ubuntu 22.04, `build-linux.sh` produces an x86-64 folder with the `alto` executable beside an `_internal/` directory containing its runtime. Building on this Ubuntu version sets the minimum glibc version the executable needs. The script launches the frozen app offscreen and checks that Qt’s X11 plugin can find its shared libraries.

:::{seealso}
- [Linux build script]({{ source }}/scripts/build-linux.sh)
:::

The script packs the folder, icons, notices, and `install.sh` into **`alto-<version>-linux-x86_64.tar.gz`**. After extraction, `sh install.sh install` copies the app to `~/.local/opt/alto` and creates a symbolic link at `~/.local/bin/alto` by default.

To add Alto to the current user’s application menu, the installer writes a desktop entry named `alto.desktop` in `~/.local/share/applications/` (or `$XDG_DATA_HOME/applications/` if configured). The desktop environment reads `Name=Alto` as the menu label and `Icon=alto` to find the icon the installer copies into the user’s `hicolor` icon theme. When the user selects **Alto**, the desktop environment runs the installed executable specified in the entry’s `Exec` field.

:::{seealso}
- [Linux install script]({{ source }}/packaging/linux/install.sh)
:::

The build script unpacks the archive, installs it in a temporary directory, and runs the installed app’s self-test. The workflow then opens a learner profile from a previous release with that installed copy. It uploads the tested archive as the `linux` artifact, along with separate artifacts for the Python package inventory, Qt sources, and Linux system library sources. The candidate job collects all four.

:::{seealso}
- [Learner profile upgrade check]({{ source }}/packaging/linux/check_profile_upgrade.py)
:::

{% include package-icons.html %}

{% include linux-archive.html %}

### Windows installer

On Windows, `build-windows.ps1` freezes the app into a folder containing `alto.exe` and its runtime. Inno Setup reads `packaging/windows/alto.iss` and compresses that folder into **`alto-<version>-windows-x64-setup.exe`**. Running the installer places the app under `%LOCALAPPDATA%\Programs\Alto` by default and creates a Start menu shortcut to `alto.exe`. If the required Visual C++ runtime is missing or too old, the installer downloads Microsoft’s redistributable and verifies its signature before running it.

:::{seealso}
- [Windows build script]({{ source }}/scripts/build-windows.ps1)
- [Inno Setup recipe]({{ source }}/packaging/windows/alto.iss)
:::

The build script tests installation, launch, an in-place update, and removal both with and without the learner’s data. The workflow uploads the tested installer as the `windows` artifact, alongside separate artifacts for the Python package inventory and Qt sources. The `sign-windows` job in `release.yml` takes that installer, signs it with Microsoft Artifact Signing, verifies its timestamped Authenticode signature, and uploads it as `windows-signed` for the candidate.

{% include package-walkthrough.html platform="windows" name="Windows" %}

{% include windows-package-files.html %}

## macOS disk image

On an Apple Silicon Mac, PyInstaller assembles `Alto.app`, an application bundle with the launcher in `Contents/MacOS/alto`, its frameworks, and its resources. The release build uses a Developer ID Application certificate to sign the app. The build script checks its arm64 architecture and signature, runs its self-test, and opens the app before packaging it.

:::{seealso}
- [macOS build script]({{ source }}/scripts/build-macos.sh)
:::

The script uses `hdiutil` to create **`alto-<version>-macos-arm64.dmg`** containing `Alto.app` and a shortcut to Applications, then signs the disk image. The workflow submits the image to Apple for notarization, attaches the returned ticket, and checks that Gatekeeper accepts both the image and the app inside it. The learner opens the image and drags Alto into Applications.

:::{seealso}
- [macOS packaging workflow]({{ source }}/.github/workflows/package.yml)
:::

{% include package-walkthrough.html platform="macos" name="macOS" %}

{% include macos-package-files.html %}

## Published release

The candidate contains all three verified downloads, the corresponding Qt, PySide/Shiboken, and Linux source archives, the source commit, and each platform’s installed Python package versions. After review, a maintainer pushes an annotated version tag naming the candidate artifact ID and ZIP checksum. The publisher checks the tag, commit, and hashes, stages the downloads in a GitHub draft, and verifies their hashes before publishing. The release includes `SHA256SUMS` and its Ed25519 signature, `SHA256SUMS.sig`. Alto’s updater verifies the signature first, then uses the authenticated checksum to verify the download for the learner’s platform.

The release notes link directly to the Qt and PySide/Shiboken sources. For each archive, the publisher reuses the earliest published release asset with the same filename and SHA-256 digest. For example, releases using the original 6.12.0 archives link to v0.0.3. A new or changed archive is attached to the release that introduces it. Both source checksums remain in each release’s signed inventory. Keep these assets available for older installers.

:::{seealso}
- [Release downloads](https://github.com/altosaurus/alto/releases)
- [Maintainer checklist]({{ '/development/#pre-release-checklist' | relative_url }})
:::
