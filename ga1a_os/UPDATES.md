# GA1A release notifications and upgrades

On the GA1A repository page on GitHub, select **Watch → Custom → Releases** to receive [GitHub notifications](https://docs.github.com/en/subscriptions-and-notifications/get-started/configuring-notifications) when a release is published. This works even if your copy predates these commands. Downloading a ZIP or cloning the repository leaves notifications off.

## Check in the terminal

| During chat | At the shell on an installed Jetson | Effect |
| --- | --- | --- |
| `/update` | `ga1a update` | Ask GitHub once for the latest stable release. |
| `/update on` | `ga1a update on` | Enable a background check on subsequent terminal starts, at most once per 24 hours. |
| `/update off` | `ga1a update off` | Remove the preference and cached result. |
| `/changelog` | `ga1a changelog` | Ask GitHub for the repository name and print the release notes link. |

From a Mac or Linux source folder, use `python3 -B -m ga1a_os.local update` or `./ga1a update` with the same options. The shell commands work with the model offline. An SSH session runs these checks on the Jetson.

Checks are **off by default**. A check makes a direct HTTPS request to GitHub's [latest release endpoint](https://docs.github.com/en/rest/releases/releases#get-the-latest-release). GitHub sees the connection address and the GA1A client name. The request contains no installed version, identifier, chat text, draft, model name, project data or API key. The account's private `~/.config/ga1a/updates` file holds consent, a timestamp and a version when available. A check already in progress can finish after you opt out.

Newer versions appear between turns or at the next launch. An offline or failed background check stays quiet. Manual checks work even with daily checks off. The comparison uses the installer version in a source folder or the selected package version on a Jetson. It cannot detect individual commits within a version. A check never downloads or runs an installer. Only an explicit shell command can install an update.

## Install a signed update

GA1A 1.11.0 introduces signed downloads. The shell commands below require Python 3.10+, `/usr/bin/openssl`, and a published stable GitHub Release with a matching package and signature. Until the first release, a download reports that no stable release was found. A push to `main` alone never triggers an installation.

### Mac or Linux text chat

From a trusted source folder containing this updater, run

```sh
python3 -B -m ga1a_os.local update --install
```

This installs a separate local chat copy. Your checkout, downloaded folder, model and provider settings stay in place. Launch the installed copy with `sh ~/.local/share/ga1a-local/current/ga1a`. Append `update --install` to that command for future updates. The original source folder continues to launch its own version. For pre-1.11 source downloads, first extract a trusted newer ZIP into a separate folder.

### Installed Jetson

Close clients and workers. Check the [gateway and model](AUTOSTART.md) and arrange an idle maintenance window. Stop only the idle gateway. Leave the model and boot settings alone. Run as the owner on the Jetson.

```sh
ga1a update --install
```

The updater uses the default gateway lock and refuses an existing session, a changed engine or a different runtime inventory. It cannot detect custom gateways or independent jobs. Restore the previous gateway state and check access afterwards. No service is started or stopped by the updater.

### Verification and rollback

The updater requests the latest stable tag from GitHub and downloads the matching `ga1a-X.Y.Z.pyz` and `.pyz.sig` assets. It accepts one HTTPS redirect to GitHub release storage. It verifies the entire archive with the installed RSA-3072 public key and SHA-256 before opening it. It checks the version, file hashes and signing key before switching `current`. Running the same command again retries an interrupted installation. Inspect conflicts instead of deleting modified files.

The first installation establishes trust. Verify the initial source and public key independently. The SHA-256 of the 1.11.0 [public key file](release.pub) is `b033bb1e5ddb9b7b937fa3c6758f8eb0358ea2604c8a4eac695dfb29345997d8`. A key change requires a separately trusted manual upgrade. A signature authenticates the package. It cannot prove that GitHub has shown you the newest release.

A successful download retains its signed pair under `archives/<version>` in the installation root. To return to a previously downloaded, still installed version, repeat the idle checks and run `ga1a rollback --to X.Y.Z` on the Jetson or `sh ~/.local/share/ga1a-local/current/ga1a rollback --to X.Y.Z` locally. Substitute the actual older version. This works offline and verifies the signature and installed files again. For versions installed before signed downloads, keep the original archive and trusted digest.

### Switch installed Jetson tools from local archives

Use this route to move from 1.10.1 to the first signed updater or to recover offline. Follow the same idle procedure. Earlier versions without the archive command can use the [package procedure](PACKAGE.md#upgrade-recover-and-uninstall). The fresh installer refuses existing installations. A source ZIP cannot replace a zipapp.

Run from the owner account on the Jetson. Supply absolute archive paths and the trusted SHA-256 values from the original builds. Keep the archives outside the installed releases.

```sh
ga1a update --archive "$NEW_ARCHIVE" --sha256 "$NEW_SHA256"
```

The command checks the entire archive before reading the package, takes the default gateway lock, verifies the engine files and stages the new tools before switching `current`. It leaves services, models, settings, queues and previous releases in place. It cannot detect custom gateways or independent jobs. Restore the previous gateway state and check access after the switch.

To return to an older installed version, repeat the idle checks and use its matching archive.

```sh
ga1a rollback --archive "$OLD_ARCHIVE" --sha256 "$OLD_SHA256"
```

If the selected terminal cannot start, use the [verified archive recovery procedure](PACKAGE.md#upgrade-recover-and-uninstall). A digest from an untrusted download cannot establish its origin.

## Prepare a stable release

1. Review the exact commit on a clean local `main`. Match the numeric `install-ga1a` version to a fresh `vX.Y.Z` tag. Check remote tags and releases too. Never reuse a published version for changed files.
2. Run the [local suites](../AGENTS.md#test-locally-first) including the [signed release tests](test_release.py), follow the [privacy checks](../PRIVACY.md#before-sharing) and confirm distribution rights. Keep the dedicated signing key outside Git in `~/.config/ga1a-release/signing.key` with owner-only permissions. Back it up securely offline. Never include the key in a package, log or attachment.
3. On the signing Mac, run `python3 -IB tools/prepare_release.py /absolute/path/to/new-output-directory` from the root. The [builder](../tools/prepare_release.py) checks history, builds from the committed source archive and verifies the signature against the pinned public key. It creates a source ZIP, a zipapp, a detached signature and SHA256SUMS locally. Inspect and rehearse the exact output in disposable homes. Keep unrelated archives private.
4. After approval to publish, draft a GitHub Release on that commit. Attach the matching zipapp, signature and checksums with their original names. Include platform support, changes, limitations, bootstrap and rollback instructions. Verify the downloads and notification using an older client after publication, then check that the released client offers no duplicate update.
