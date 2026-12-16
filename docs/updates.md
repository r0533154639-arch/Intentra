# Signed desktop updates

The backend serves signed release envelopes from MongoDB's `updates`
collection. A response contains `{"manifest": ..., "signature": ...}`. The
manifest schema is version 1 and includes `application_id` (the existing Inno
Setup AppId), `version`, `channel`, `platform`, `package_filename`,
`download_url`, `sha256`, `size`, `minimum_supported_version`, `release_notes`,
and `published_at`.

Canonical bytes are UTF-8 JSON with sorted keys, no insignificant whitespace,
non-ASCII characters preserved, and non-finite numbers forbidden. Ed25519
signs the complete canonical manifest. The desktop validates the signature
before validating or using its fields, then checks the downloaded package's
exact size and SHA-256. It rejects redirects, unsafe filenames, wrong
application/channel/platform, invalid versions, and downgrades.
Use the version in `desktop/src/services/version.py` for the desktop build and
the Inno Setup metadata (the build script derives both), then publish a strictly
higher release version with `server/scripts/publish_release.py`.

## Desktop update workflow

The desktop starts its update check in a background thread five seconds after
the main window is created, then checks again every six hours. Update-server
errors are shown in the update status without blocking startup; users can also
check manually. An available release is shown with a prompt to download it.
The installer is downloaded into a uniquely named user temporary directory.
Only after the complete manifest signature, package size, and SHA-256 pass
does the desktop offer to launch the installer. It never replaces files in
the running PyInstaller directory itself.

The installer uses the existing Inno Setup installation strategy. For
installations in Program Files, Windows may request administrator approval.
Declining either prompt leaves the installed application unchanged. User
settings, device identity, and pairing state stay in the per-user data
directory; the installer does not remove that directory.

## Rollback and recovery

The installer places each onedir build in
`{installation directory}\versions\<major.minor.patch>` and keeps the stable
`IntentraLauncher.exe` beside the version directories. The previous flat
installation is left in place as a legacy fallback; it is not moved, cleaned,
or overwritten by the first versioned install. If the launcher finds both a
versioned app and this legacy executable before recovery state exists, it
treats the first versioned launch as pending and health-checks it against the
legacy fallback.

Before launching the signed installer, the running desktop atomically records
the current and pending versions in
`%LOCALAPPDATA%\Intentra\updates\rollback-state.json`. The launcher validates
that candidate executables are direct children of the managed versions
directory (or the explicitly recorded legacy executable in the installation
root). It launches a pending build only after setup has created its executable.
The new app reports healthy after its startup path has initialized and the
event loop is about to run. The launcher waits up to 90 seconds for that
health marker. If setup is interrupted, the new executable is missing, the
process exits before reporting healthy, or health times out, it records the
failed version and launches the previous known-good version. The post-install
launch runs as the user who started Setup, preserving that user's data
directory even if Windows requested credentials for a separate administrator
account. A launcher restart with an unfinished `launching` state is treated as
an interrupted launch and
rolls back rather than retrying the same release. A failed immutable release
is not automatically retried.

Only version directories directly under the installer-owned `versions`
directory are eligible for cleanup. Setup retains the new version and the
previous known-good version, removing other version folders after setup. Thus
at most two versioned builds are kept; the untouched legacy flat install may
remain as one additional fallback. The cleanup policy does not traverse outside
`versions` and does not access `%LOCALAPPDATA%\Intentra` files other than the
rollback state. User databases, device identity, pairing credentials, and
settings are never rollback targets.

Rollback changes the launch target; it does not overwrite the old version with
a file copy. If the previous version directory itself is missing or damaged,
automatic recovery cannot reconstruct it. An installer interruption before the
new launcher replaces an old shortcut leaves the old flat installation
available, but that legacy build may not understand the new recovery-state
format. The Windows installer and health-timeout behavior still require
validation in a clean Windows environment.

## Separate signing keys and channels

Production releases use the `stable` channel, the encrypted private key named
`intentra-stable.private.pem`, and the password environment variable
`INTENTRA_UPDATE_SIGNING_PASSWORD`. Test releases use the `test` channel, a
different encrypted private key named `intentra-test.private.pem`, and
`INTENTRA_TEST_UPDATE_SIGNING_PASSWORD`. Never reuse a key or password between
channels. The desktop labels the existing `test` channel as Development; it
continues to use the separate `test` manifest channel and key, so it cannot
receive stable releases.

Generate each pair separately. Set the applicable password in the release
environment using the organization's secret manager, then run, for example:

```powershell
python server\scripts\generate_update_keys.py `
  --channel stable `
  --private-key "$env:LOCALAPPDATA\IntentraSigning\intentra-stable.private.pem" `
  --password-env-var INTENTRA_UPDATE_SIGNING_PASSWORD
```

For the test pair, run the same command with `--channel test`,
`intentra-test.private.pem`, and
`INTENTRA_TEST_UPDATE_SIGNING_PASSWORD`. The key-generation script requires
the channel-matched password variable and filename, refuses paths inside the
repository, refuses to overwrite an existing key, encrypts the PEM using the
password, and prints only the channel-specific public key (never the private
key, its path, or the password). Do not run key generation during application
builds or tests.

The build script requires a channel-specific public key and validates that it
is canonical base64 for a 32-byte Ed25519 key. Build stable releases with
`-ReleaseChannel stable` and `INTENTRA_UPDATE_PUBLIC_KEY`; build test releases
with `-ReleaseChannel test` and `INTENTRA_TEST_UPDATE_PUBLIC_KEY`. Only the
selected **public** key and channel are written into the desktop's bundled
`intentra.env`. The private key and signing password are not build inputs.
The desktop fails update checks explicitly if its configured public key is
missing or malformed; it does not skip signature verification.

Publish with an explicit channel. The publisher selects the matching
password variable and stores only the signed manifest envelope and release
lookup metadata. The private key is never included in the manifest, API
response, frontend build, desktop build, installer, or publisher logs. The
web build only receives its API URL; do not expose signing values through
`VITE_*` variables.

## Storage, backup, and rotation

- Keep encrypted private-key files outside the repository in a directory
  accessible only to the release operator. Use the `.private.pem` naming
  convention; the generator enforces it and `.gitignore` excludes these files.
- Keep each key's password in a separate secret manager. Do not put passwords
  in shell history, source files, CI logs, tickets, or chat.
- Make at least two encrypted offline backups in separate controlled
  locations. Restrict access, record the key/channel and creation date without
  recording the password, and periodically verify that a backup can be
  decrypted in a controlled environment. Never upload keys to source control
  or build artifacts.
- For planned rotation, generate the replacement pair while retaining the
  old pair. Build a transition release embedding the new public key and sign
  that installer with the old private key. After clients install the
  transition release, publish with the new private key. This updater supports
  one trusted public key per build; clients that miss the transition will not
  accept releases signed only by the new key and must receive a trusted
  installer separately.
- For suspected private-key compromise, stop signing with that key. Do not
  rely on updates authenticated by the compromised key; distribute a
  replacement installer through a separately authenticated channel and
  rotate the key and password.

## Legacy format migration

Legacy records signed only over a package digest are not accepted by the new
desktop client or returned by the update API. Re-publish desired releases
with the current `server/scripts/publish_release.py` command and a trusted
private key. Existing clients with the previous updater must first receive a
trusted installer containing the new manifest verifier.
