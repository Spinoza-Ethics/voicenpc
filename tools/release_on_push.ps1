# Called by .githooks/pre-push when main is pushed. Does NOT build anything.
#
# Before push (hook run, no -Publish):
#   1. Reads VERSION from the commit being pushed.
#   2. Publishes only if build.ps1 recorded a Yes answer for that version
#      (build\publish-release.txt, written by tools\release_marker.py). Otherwise
#      the push goes ahead without a release.
#   3. Requires dist\voicenpc-v<version>.zip to already exist (made by build.ps1).
#      If it is missing, the push is cancelled with a message.
#   4. If release v<version> already exists, does nothing more and drops the request.
#   5. Starts a hidden background copy with -Publish, then returns so the push runs.
#
# Publish run (background):
#   Waits until origin/main points at the pushed commit, re-checks the request
#   (a later No cancels the release), then creates the GitHub Release
#   v<version> on that commit with the zip attached, marked Latest.
#   On success, drops the request. On failure, the request stays so a later
#   push of the same version can publish it.
#   Output goes to build\release-on-push.log.
#
# The hook reads the marker here in PowerShell, not via Python, so a push never
# depends on Python being installed. The marker format is the one documented in
# tools\release_marker.py: a single line holding the version.

param(
    [Parameter(Mandatory)][string]$Sha,
    [switch]$Publish,
    [string]$Version
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$repo = "Spinoza-Ethics/voicenpc"
$markerFile = Join-Path $root "build\publish-release.txt"
$pollMinutes = 15
$pollSeconds = 5

function Test-ReleaseRequested($ver) {
    if (-not (Test-Path -LiteralPath $markerFile)) { return $false }
    return ((Get-Content -LiteralPath $markerFile -Raw).Trim() -eq $ver)
}

function Clear-ReleaseRequest {
    Remove-Item -LiteralPath $markerFile -Force -ErrorAction SilentlyContinue
}

if ($Publish) {
    $log = Join-Path $root "build\release-on-push.log"
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $log) | Out-Null
    Start-Transcript -LiteralPath $log -Force | Out-Null
    try {
        $zip = Join-Path $root "dist\voicenpc-v$Version.zip"

        $deadline = (Get-Date).AddMinutes($pollMinutes)
        $remoteSha = $null
        while ((Get-Date) -lt $deadline) {
            $line = cmd /c "git -C `"$root`" ls-remote origin refs/heads/main 2>nul" | Select-Object -First 1
            if ($line) { $remoteSha = ($line -split "\s+")[0] }
            if ($remoteSha -eq $Sha) { break }
            Start-Sleep -Seconds $pollSeconds
        }
        if ($remoteSha -ne $Sha) { throw "origin/main never reached $Sha; no release created." }

        if (-not (Test-ReleaseRequested $Version)) {
            Write-Host "Release request for v$Version was withdrawn while waiting; no release created."
            exit 0
        }

        gh release create "v$Version" $zip `
            --repo $repo `
            --target $Sha `
            --title "voicenpc v$Version" `
            --generate-notes `
            --latest
        if ($LASTEXITCODE -ne 0) { throw "gh release create failed." }
        Write-Host "Published release v$Version."
        Clear-ReleaseRequest
    } catch {
        Write-Host "RELEASE FAILED: $_" -ForegroundColor Red
        exit 1
    } finally {
        Stop-Transcript | Out-Null
    }
    exit 0
}

$version = (git -C $root show "${Sha}:VERSION").Trim()
if (-not $version) { Write-Host "Could not read VERSION from $Sha. Push cancelled." -ForegroundColor Red; exit 1 }

if (-not (Test-ReleaseRequested $version)) {
    Write-Host "No release requested for v$version; pushing without a release." -ForegroundColor Yellow
    exit 0
}

$zip = Join-Path $root "dist\voicenpc-v$version.zip"
if (-not (Test-Path -LiteralPath $zip)) {
    Write-Host "No release zip for v$version. Run build.ps1 first, then push. Push cancelled." -ForegroundColor Red
    exit 1
}

# cmd keeps gh's "release not found" stderr out of PowerShell's error handling.
cmd /c "gh release view v$version --repo $repo >nul 2>&1"
if ($LASTEXITCODE -eq 0) {
    Write-Host "Release v$version already exists; pushing without a new release." -ForegroundColor Yellow
    Clear-ReleaseRequest
    exit 0
}

$self = $PSCommandPath
$childArgs = "-NoProfile -ExecutionPolicy Bypass -File `"$self`" -Publish -Sha $Sha -Version $version"
Start-Process -FilePath "powershell.exe" -ArgumentList $childArgs -WindowStyle Hidden
Write-Host "Release v$version (zip ready) will be published once the push lands." -ForegroundColor Green
exit 0
