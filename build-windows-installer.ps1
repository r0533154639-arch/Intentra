param(
    [string]$PythonExe = "python",
    [string]$ApiBaseUrl = $env:INTENTRA_API_BASE_URL,
    [ValidateSet("stable", "test")]
    [string]$ReleaseChannel = "stable",
    [string]$UpdatePublicKey = $env:INTENTRA_UPDATE_PUBLIC_KEY,
    [string]$TestUpdatePublicKey = $env:INTENTRA_TEST_UPDATE_PUBLIC_KEY,
    [string]$InnoSetupCompiler = $env:INNO_SETUP_COMPILER
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$desktopRoot = Join-Path $repoRoot "desktop"
$buildRoot = Join-Path $desktopRoot "build"
$distRoot = Join-Path $repoRoot "dist"
$installerRoot = Join-Path $distRoot "installer"

$pythonInfoJson = & $PythonExe -c "import json, struct, sys; print(json.dumps({'version': [sys.version_info.major, sys.version_info.minor], 'bits': struct.calcsize('P') * 8, 'executable': sys.executable}))"
if ($LASTEXITCODE -ne 0) {
    throw "Could not query the selected Python interpreter: $PythonExe"
}
$pythonInfo = $pythonInfoJson | ConvertFrom-Json
if ($pythonInfo.version[0] -ne 3 -or $pythonInfo.version[1] -ne 12 -or $pythonInfo.bits -ne 64) {
    throw "The build requires 64-bit Python 3.12. Selected: $($pythonInfo.executable) ($($pythonInfo.version -join '.')) $($pythonInfo.bits)-bit."
}
Write-Host "Using Python $($pythonInfo.version -join '.') ($($pythonInfo.bits)-bit): $($pythonInfo.executable)"

if (-not $ApiBaseUrl) {
    throw "Set INTENTRA_API_BASE_URL or pass -ApiBaseUrl to the build script."
}
if ($ApiBaseUrl -notmatch '^https://[^/\s?#]+(?:/[^?#]*)?$') {
    throw "INTENTRA_API_BASE_URL must be a valid HTTPS URL for update discovery."
}
$versionSource = Join-Path $desktopRoot "src\services\version.py"
$versionContents = Get-Content -Raw -Path $versionSource
if ($versionContents -notmatch '(?m)^APP_VERSION\s*=\s*"(?<version>(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*))"\s*$') {
    throw "desktop\src\services\version.py must define APP_VERSION using major.minor.patch."
}
$appVersion = $Matches["version"]

if ($ReleaseChannel -eq "stable") {
    $selectedPublicKey = $UpdatePublicKey
    $keySettingName = "INTENTRA_UPDATE_PUBLIC_KEY"
}
else {
    $selectedPublicKey = $TestUpdatePublicKey
    $keySettingName = "INTENTRA_TEST_UPDATE_PUBLIC_KEY"
}
if (-not $selectedPublicKey) {
    throw "$keySettingName is required for a $ReleaseChannel desktop build."
}
try {
    $selectedPublicKey = $selectedPublicKey.Trim()
    $publicKeyBytes = [Convert]::FromBase64String($selectedPublicKey)
}
catch {
    throw "$keySettingName must be canonical base64 for a raw Ed25519 public key."
}
if (
    $publicKeyBytes.Length -ne 32 -or
    -not [String]::Equals(
        [Convert]::ToBase64String($publicKeyBytes),
        $selectedPublicKey,
        [StringComparison]::Ordinal
    )
) {
    throw "$keySettingName must be canonical base64 for a 32-byte Ed25519 public key."
}

$driveRoot = [IO.Path]::GetPathRoot($repoRoot)
$driveName = $driveRoot.TrimEnd('\').TrimEnd(':')
$freeBytes = (Get-PSDrive -Name $driveName).Free
$requiredFreeBytes = 4GB
if ($freeBytes -lt $requiredFreeBytes) {
    $freeGB = [math]::Round($freeBytes / 1GB, 2)
    throw "Only $freeGB GB is free on $driveRoot. Free at least 4 GB before building the Windows installer."
}

New-Item -ItemType Directory -Force -Path $buildRoot, $installerRoot | Out-Null

& $PythonExe -m pip install --quiet --disable-pip-version-check -r (Join-Path $desktopRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    throw "Installing desktop requirements failed with exit code $LASTEXITCODE."
}
& $PythonExe -m pip install --quiet --disable-pip-version-check pyinstaller
if ($LASTEXITCODE -ne 0) {
    throw "Installing PyInstaller failed with exit code $LASTEXITCODE."
}

$releaseConfig = Join-Path $buildRoot "intentra.env"
@(
    "INTENTRA_API_BASE_URL=$ApiBaseUrl"
    "INTENTRA_RELEASE_CHANNEL=$ReleaseChannel"
    "INTENTRA_UPDATE_PUBLIC_KEY=$selectedPublicKey"
    "INTENTRA_DEBUG=false"
) | Set-Content -Encoding ascii -Path $releaseConfig

Push-Location $repoRoot
try {
    & $PythonExe -m PyInstaller --noconfirm --clean (Join-Path $desktopRoot "Intentra.spec")
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE."
    }
    & $PythonExe -m PyInstaller --noconfirm --clean (Join-Path $desktopRoot "IntentraLauncher.spec")
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller launcher build failed with exit code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}

$packagedApp = Join-Path $distRoot "Intentra"
$launcherOutput = Join-Path $distRoot "IntentraLauncher.exe"
if (-not (Test-Path $launcherOutput -PathType Leaf)) {
    throw "PyInstaller did not produce dist\IntentraLauncher.exe."
}
$privateKeyFiles = @(
    Get-ChildItem -Path $packagedApp -Recurse -File
    Get-Item -Path $launcherOutput
) |
    Where-Object {
        $_.Name -match '(?i)(\.private\.pem|-private\.pem|\.key|\.p12|\.pfx)$'
    }
if ($privateKeyFiles) {
    throw "Refusing to build an installer containing private-key material: $($privateKeyFiles.Name -join ', ')"
}

if (-not $InnoSetupCompiler) {
    $candidates = @(
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
    )
    $InnoSetupCompiler = $candidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
}
if (-not $InnoSetupCompiler -or -not (Test-Path $InnoSetupCompiler)) {
    throw "Inno Setup Compiler (ISCC.exe) was not found. Set INNO_SETUP_COMPILER or pass -InnoSetupCompiler."
}

& $InnoSetupCompiler "/DSourceRoot=$repoRoot" "/DDistRoot=$distRoot" "/DOutputDir=$installerRoot" "/DBuildAppVersion=$appVersion" (Join-Path $repoRoot "installer\Intentra.iss")
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup failed with exit code $LASTEXITCODE."
}

Write-Host "Installer: $(Join-Path $installerRoot 'Intentra-Setup.exe')"
