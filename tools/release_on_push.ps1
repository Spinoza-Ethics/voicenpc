# Called by .githooks/pre-push when main is pushed.
#
# Normal run (from the hook):
#   1. Runs build.ps1 (tests, DLL, companion.exe, dist\voicenpc-v<version>.zip).
#      If the build fails, the push is cancelled.
#   2. Starts a hidden background copy of this script with -Publish, then returns
#      so git continues with the push.
#
# Publish run (background):
#   Waits until origin/main points at the pushed commit, then creates the GitHub
#   Release v<version> on that commit with the zip attached and marked Latest.
#   Output goes to build\release-on-push.log.

param(
    [Parameter(Mandatory)][string]$Sha,
    [switch]$Publish,
    [string]$Version
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

if ($Publish) {
    $log = Join-Path $root "build\release-on-push.log"
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $log) | Out-Null
    Start-Transcript -LiteralPath $log -Force | Out-Null
    try {
        $zip = Join-Path $root "dist\voicenpc-v$Version.zip"
        if (-not (Test-Path -LiteralPath $zip)) { throw "Missing $zip" }

        $deadline = (Get-Date).AddMinutes(15)
        $remoteSha = $null
        while ((Get-Date) -lt $deadline) {
            $line = (git -C $root ls-remote origin refs/heads/main 2>$null) | Select-Object -First 1
            if ($line) { $remoteSha = ($line -split "\s+")[0] }
            if ($remoteSha -eq $Sha) { break }
            Start-Sleep -Seconds 10
        }
        if ($remoteSha -ne $Sha) { throw "origin/main never reached $Sha; no release created." }

        gh release create "v$Version" $zip `
            --repo Spinoza-Ethics/voicenpc `
            --target $Sha `
            --title "voicenpc v$Version" `
            --generate-notes `
            --latest
        if ($LASTEXITCODE -ne 0) { throw "gh release create failed." }
        Write-Host "Published release v$Version."
    } catch {
        Write-Host "RELEASE FAILED: $_" -ForegroundColor Red
        exit 1
    } finally {
        Stop-Transcript | Out-Null
    }
    exit 0
}

Write-Host "Building the release before pushing main..." -ForegroundColor Cyan
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root "build.ps1")
if ($LASTEXITCODE -ne 0) {
    Write-Host "Build failed. Push cancelled." -ForegroundColor Red
    exit 1
}

$version = (Get-Content -LiteralPath (Join-Path $root "VERSION") -Raw).Trim()
$self = $PSCommandPath
$args = "-NoProfile -ExecutionPolicy Bypass -File `"$self`" -Publish -Sha $Sha -Version $version"
Start-Process -FilePath "powershell.exe" -ArgumentList $args -WindowStyle Hidden
Write-Host "Release v$version will be published as soon as the push finishes." -ForegroundColor Green
exit 0
