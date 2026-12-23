# Builds the player release.
#
#   powershell -ExecutionPolicy Bypass -File build.ps1                   asks "Make a GitHub Release? (y/N)", then tests + build + zip
#   powershell -ExecutionPolicy Bypass -File build.ps1 -SkipTests       build + zip only (still asks about the release)
#   powershell -ExecutionPolicy Bypass -File build.ps1 -NoBump          rebuild the same version number
#   powershell -ExecutionPolicy Bypass -File build.ps1 -ReleaseName "My Name"   release without asking
#   powershell -ExecutionPolicy Bypass -File build.ps1 -NoRelease       no release, without asking
#
# Every build bumps VERSION first: 1.0 -> 1.1 -> ... -> 1.9 -> 2.0.
#
# If you say Yes, the name you type is used as-is for the GitHub Release title
# and the zip file name. Spaces become "-" in the tag and zip file name.
# The release is created when main is pushed (tools\release_on_push.ps1).
#
# Output:
#   dist\voicenpc\                  the release folder (the Arma launcher can point at @voicenpc inside it)
#   dist\<name>.zip                 the file you give to players, when you chose a release name
#   dist\voicenpc-v<version>.zip    the file you give to players, when you did not
#
# The release never contains config.json, so your API key is never shipped.

param([switch]$SkipTests, [switch]$NoBump, [string]$ReleaseName, [switch]$NoRelease)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot

function Test-ReleaseName($name) {
    $n = $name.Trim()
    if (-not $n) { return "The name cannot be empty." }
    if ($n -match '[\\/:*?"<>|~^\[\]{}@\x00-\x1f]' -or $n.Contains("..")) {
        return 'Not allowed: \ / : * ? " < > | ~ ^ [ ] { } @ ".." or control characters.'
    }
    return $null
}
function Get-ReleaseTag($name) { return ($name.Trim() -replace '\s+', '-') }

# Ask before anything else, so the build can run unattended afterwards.
$releaseName = $null
if ($NoRelease) {
    $releaseName = $null
} elseif ($ReleaseName) {
    $problem = Test-ReleaseName $ReleaseName
    if ($problem) { throw "-ReleaseName: $problem" }
    $releaseName = $ReleaseName.Trim()
} elseif (-not [Console]::IsInputRedirected) {
    $answer = Read-Host "Make a GitHub Release from this build? (y/N)"
    if ($answer -match '^(y|yes)$') {
        while ($true) {
            $candidate = Read-Host "Release name (also used as the zip file name)"
            $problem = Test-ReleaseName $candidate
            if (-not $problem) { $releaseName = $candidate.Trim(); break }
            Write-Host $problem -ForegroundColor Yellow
        }
    }
} else {
    Write-Host "No console to ask in: building without a GitHub Release (use -ReleaseName to make one)."
}

$bumpArgs = @()
if ($NoBump) { $bumpArgs += "--no-bump" }
$version = (& python (Join-Path $root "tools\bump_version.py") @bumpArgs).Trim()
if ($LASTEXITCODE -ne 0) { throw "Could not bump VERSION (see above)." }
Write-Host "Building voicenpc v$version"
if ($releaseName) { Write-Host "GitHub Release: '$releaseName' (tag $(Get-ReleaseTag $releaseName))" }
else { Write-Host "GitHub Release: none" }

$dist = Join-Path $root "dist\voicenpc"
$zipName = if ($releaseName) { "$(Get-ReleaseTag $releaseName).zip" } else { "voicenpc-v$version.zip" }
$zip = Join-Path $root "dist\$zipName"
$nameFile = Join-Path $root "build\publish-name.txt"

function Step($text) { Write-Host ""; Write-Host "== $text" -ForegroundColor Cyan }
function Check($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed (see above)." } }

# A build that fails part-way must not leave an earlier Yes in place for this version.
python (Join-Path $root "tools\release_marker.py") clear; Check "Clearing the release request"
if (Test-Path -LiteralPath $nameFile) { Remove-Item -LiteralPath $nameFile -Force }

Step "Checking nothing is holding the files open"
if (Get-Process -Name arma3_x64, arma3 -ErrorAction SilentlyContinue) {
    throw "Close Arma 3 first. It locks the mod files."
}
if (Get-Process -Name companion -ErrorAction SilentlyContinue) {
    Write-Host "Closing the running companion.exe so it can be replaced."
    Stop-Process -Name companion -Force
    Start-Sleep -Seconds 1
}

if (-not $SkipTests) {
    Step "Companion tests"
    Push-Location (Join-Path $root "companion")
    try { python -m pytest tests -q; Check "Companion tests" } finally { Pop-Location }

    Step "Mod and packer tests"
    Push-Location $root
    try { python -m pytest tools -q; Check "Mod tests" } finally { Pop-Location }
}

Step "Building the DLL"
& cmd /c (Join-Path $root "dll\build.bat"); Check "DLL build"

if (-not $SkipTests) {
    Step "DLL tests"
    Push-Location (Join-Path $root "dll")
    try { python -m pytest tests -q; Check "DLL tests" } finally { Pop-Location }
}

Step "Building companion.exe"
Push-Location (Join-Path $root "companion")
try {
    # PyInstaller bundles only packages installed in this Python, so install the
    # companion requirements first and confirm the speech packages import.
    python -m pip install -q --disable-pip-version-check -r requirements-dev.txt; Check "Installing companion requirements"
    python -c "import onnx_asr, onnxruntime, kokoro_onnx, espeakng_loader, sounddevice"; Check "Speech packages import check"
    # Build into build\ first so PyInstaller never touches dist\.
    # Full warning list (harmless ones included): build\pyinstaller\companion\warn-companion.txt
    # onnxruntime: data and binaries only. --collect-all would also import its optional
    # onnxruntime.quantization submodule, which needs the separate onnx package.
    python -m PyInstaller --onefile --console --noconfirm --log-level ERROR --name companion `
        --collect-all onnx_asr `
        --collect-data onnxruntime --collect-binaries onnxruntime `
        --collect-all kokoro_onnx `
        --collect-all espeakng_loader `
        --collect-all language_tags `
        --collect-all csvw `
        --collect-all segments `
        --collect-all phonemizer `
        --collect-all rdflib `
        --distpath (Join-Path $root "build\exe") `
        --workpath (Join-Path $root "build\pyinstaller") `
        --specpath (Join-Path $root "build\pyinstaller") `
        main.py
    Check "PyInstaller"
} finally {
    Pop-Location
}

Step "Assembling dist\voicenpc"
# The downloaded AI models live in dist\voicenpc\RequiredAiModels. Keep them across rebuilds
# (about 1.7 GB, so they are not downloaded again) and keep them out of the zip.
$modelsKeep = Join-Path $root "build\keep-models"
$modelsNow = Join-Path $dist "RequiredAiModels"
if (Test-Path -LiteralPath $modelsNow) {
    if (Test-Path -LiteralPath $modelsKeep) { Remove-Item -LiteralPath $modelsKeep -Recurse -Force }
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $modelsKeep) | Out-Null
    Move-Item -LiteralPath $modelsNow -Destination $modelsKeep
}
if (Test-Path -LiteralPath $dist) { Remove-Item -LiteralPath $dist -Recurse -Force }
$mod = Join-Path $dist "@voicenpc"
$addonSrc = Join-Path $root "build\addon\voicenpc"
if (Test-Path -LiteralPath $addonSrc) { Remove-Item -LiteralPath $addonSrc -Recurse -Force }
New-Item -ItemType Directory -Force -Path (Join-Path $mod "addons"), $addonSrc | Out-Null

Copy-Item -LiteralPath (Join-Path $root "build\exe\companion.exe") -Destination $dist
Copy-Item -LiteralPath (Join-Path $root "companion\voice.toml") -Destination $dist
Copy-Item -LiteralPath (Join-Path $root "README.md") -Destination (Join-Path $dist "README.txt")
Copy-Item -LiteralPath (Join-Path $root "dll\build\vocal_bridge_x64.dll") -Destination $mod
Copy-Item -LiteralPath (Join-Path $root "mod\config.cpp") -Destination $addonSrc
Copy-Item -LiteralPath (Join-Path $root "mod\functions") -Destination $addonSrc -Recurse
python (Join-Path $root "tools\pack_pbo.py") $addonSrc (Join-Path $mod "addons\voicenpc.pbo"); Check "PBO packing"

Step "Making $zip"
if (Test-Path -LiteralPath $zip) { Remove-Item -LiteralPath $zip -Force }
Compress-Archive -Path (Join-Path $dist "*") -DestinationPath $zip

# Put the kept AI models back into dist for local testing (they are not in the zip).
if (Test-Path -LiteralPath $modelsKeep) {
    Move-Item -LiteralPath $modelsKeep -Destination $modelsNow
}

Step "Checking no API key is in the release"
$files = Get-ChildItem -LiteralPath $dist -Recurse -File
if ($files | Where-Object { $_.Name -ieq "config.json" }) { throw "config.json ended up in the release. Not shipping it." }
$devConfig = Join-Path $root "companion\config.json"
if (Test-Path -LiteralPath $devConfig) {
    $devKey = [string]((Get-Content -LiteralPath $devConfig -Raw | ConvertFrom-Json).gemini_api_key)
    if ($devKey.Length -ge 20) {
        foreach ($f in $files + (Get-Item -LiteralPath $zip)) {
            $text = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($f.FullName))
            if ($text.Contains($devKey)) { throw "Your API key was found inside $($f.FullName). Not shipping it." }
        }
    }
}
# Also catch any classic Google API key, even when there is no dev config to compare against.
foreach ($f in $files) {
    $text = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($f.FullName))
    if ($text -match 'AIza[0-9A-Za-z_\-]{35}') { throw "A Google API key was found inside $($f.FullName). Not shipping it." }
}
Write-Host "No key found."

Step "GitHub Release"
if ($releaseName) {
    python (Join-Path $root "tools\release_marker.py") set $version; Check "Recording the release request"
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $nameFile) | Out-Null
    [IO.File]::WriteAllText($nameFile, $releaseName + "`n", (New-Object Text.UTF8Encoding($false)))
    Write-Host "Release '$releaseName' will be published when main is pushed."
} else {
    Write-Host "No GitHub Release for this build."
}

Step "Done: voicenpc v$version"
Write-Host "Give players:   $zip"
Write-Host "Test folder:    $dist"
