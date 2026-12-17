# Packaging the Intentra Windows desktop app

## Build output

The build script creates:

- `dist\Intentra\Intentra.exe` and its onedir dependencies
- `dist\IntentraLauncher.exe`, which selects the active version and performs rollback
- `dist\installer\Intentra-Setup.exe`

The installer stores each onedir build under
`%ProgramFiles%\Intentra\versions\<version>` and places the stable launcher at
`%ProgramFiles%\Intentra\IntentraLauncher.exe`. Shortcuts target the launcher.
It preserves the last known-good version for rollback and retains at most two
versioned builds, plus an untouched legacy flat install where one exists.
Mutable settings and device identity are stored in
`%LOCALAPPDATA%\Intentra\settings_cache.db`; runtime logs are written to
`%LOCALAPPDATA%\Intentra\logs\Intentra.log`.
Pending pairing codes are protected with Windows DPAPI before being cached so
an unexpired code can be reused after a desktop restart. The pairing UI opens
the `/devices` page at the public HTTPS URL configured in
[`configuration.py`](../desktop/src/app/configuration.py); update that value
when the web deployment URL changes.

On first startup after upgrading from an older build, Intentra checks whether
the new SQLite cache already contains data. If it does, it leaves that data
untouched. Otherwise it checks `%USERPROFILE%\.intentra`, copies the SQLite
database using SQLite's backup API, and stages other legacy files before
publishing them without replacing files already present in the new directory.
The migration is locked against concurrent Intentra starts and can resume from
its staging directory after interruption. The old `.intentra` directory is
never removed. Inno Setup does not remove `%LOCALAPPDATA%\Intentra` on uninstall.

## Windows build prerequisites

Install:

- Python 3.12 or a compatible 64-bit Python
- Inno Setup 6
- Visual C++ runtime requirements normally supplied by Windows

The build script requires at least 4 GB free on the repository drive before it
installs or packages anything. The installed PySide6, OpenCV, MediaPipe, and
NumPy package directories on the current build environment already occupy
about 825 MB; PyInstaller's staging output, the onedir distribution, and the
compressed installer need additional temporary space.

Set the release configuration in the build environment. Stable and test
channels use separate public keys; the build fails if the selected key is
missing or not valid base64 for a 32-byte Ed25519 key:

```powershell
$env:INTENTRA_API_BASE_URL = "https://your-production-api.example"
$env:INTENTRA_UPDATE_PUBLIC_KEY = "<base64 Ed25519 public key>"
$env:INTENTRA_TEST_UPDATE_PUBLIC_KEY = "<separate test public key>"
```

Build explicitly with `.\build-windows-installer.ps1 -ReleaseChannel stable`
or `.\build-windows-installer.ps1 -ReleaseChannel test`. The selected public
key and channel are bundled in `intentra.env`; private keys and signing
passwords are never build inputs. If the key is missing or malformed, the
desktop reports the configuration error when checking updates and does not
allow unsigned updates.

Build the packaged app and installer:

```powershell
.\build-windows-installer.ps1 -ReleaseChannel stable
```

You can also pass `-ApiBaseUrl`, `-UpdatePublicKey`, `-PythonExe`, or
`-InnoSetupCompiler`. If `INNO_SETUP_COMPILER` is not set, the script searches
the standard Inno Setup 6 installation directories.

The build script creates `desktop\build\intentra.env`. This file contains only
build-time release configuration, not secrets. It is bundled into the app and
is not committed. Set the release version once in
`desktop\src\services\version.py`; the build script uses that same version for
desktop update comparisons and Inno Setup metadata.

## Website distribution

Copy `dist\installer\Intentra-Setup.exe` to
`web\public\downloads\Intentra-Setup.exe`, then build and deploy the web app.
The Dashboard displays a Download for Windows button targeting
`/downloads/Intentra-Setup.exe`.

For hosting the installer at another location, set this Vite environment
variable when building the website:

```text
VITE_INTENTRA_WINDOWS_DOWNLOAD_URL=https://.../Intentra-Setup.exe
```

Do not commit the installer or any private signing key.
