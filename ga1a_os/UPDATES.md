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

Newer versions appear between turns or at the next launch. An offline or failed background check stays quiet. Manual checks work even with daily checks off. The comparison uses the installer version in a source folder or the selected package version on a Jetson. It cannot detect individual commits within a version. No check downloads or runs an installer.

## Get a newer version

**Older copies need one manual upgrade** to gain the commands. Read the release notes for compatibility and migration steps before changing anything.

- **Source ZIP** · Extract the new release into a separate folder. Keep the old one for rollback and launch the new terminal from the new folder.
- **Git checkout** · Preserve local edits first. For a stable release, use the published tag in a separate checkout. Pulling `main` can include unreleased changes.
- **Installed Jetson** · Use the [existing package procedure](PACKAGE.md#upgrade-recover-and-uninstall) for older versions. Keep both trusted archives and their independently recorded SHA-256 digests. The fresh installer refuses existing installations.

### Switch installed Jetson tools

This command is for a private owner installation with the default gateway state directory and an unchanged engine. It requires a local trusted zipapp. GitHub's source ZIP is a different format. Close all clients and workers. Check the [gateway and model](AUTOSTART.md) and arrange an idle maintenance window. Stop only the idle gateway. Do not stop the model or change boot settings for this operation.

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

1. Finish the current update and review the intended commit on `main`. Match the numeric `install-ga1a` version to a new `vX.Y.Z` tag. Never reuse a version for changed files.
2. Run the [local suites](../AGENTS.md#test-locally-first), including [update tests](test_updates.py). Rehearse upgrade and rollback with disposable installations. Follow the [release audit](../PRIVACY.md#before-sharing) on the exact commit and its history. Keep private archives and device data out of the public release.
3. After approval to publish, draft a GitHub Release for the reviewed commit. Describe changes, affected platforms, measured improvements, limitations, upgrade steps and rollback. Link this guide for users of older copies. Review the source archive before publishing. Leave the owner zipapp private until its distribution checks and trust mechanism are complete.
4. After publication, check the tag and download on GitHub, then run a manual check from both the previous and released versions. A push alone does not publish a release.
