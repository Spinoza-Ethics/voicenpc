# Called by .githooks/pre-push when main is pushed. Does NOT build anything.
#
# Before push (hook run, no -Publish):
#   1. Reads VERSION from the commit being pushed.
#   2. Publishes only if build.ps1 recorded a Yes answer for that version
#      (build\publish-release.txt, see tools\release_marker.py). Otherwise the
#      push goes ahead without a release.
#   3. Requires dist\voicenpc-v<version>.zip to already exist (made by build.ps1).
#      If it is missing, the push is cancelled with a message.
#   4. If release v<version> already exists, does nothing more.
#   5. Starts a hidden background copy with -Publish, then returns so the push runs.
#
# Publish run (background):
#   Waits until origin/main points at the pushed commit, then creates the GitHub
#   Release v<version> on that commit with the zip attached, marked Latest.
#   On success, clears the release request. On failure, the request stays so a
#   later push of the same version can publish it.
#   Output goes to build\release-on-push.log.

param(
    [Parameter(Mandatory)][string]$Sha,
    [switch]$Publish,
    [string]$Version
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$repo = "Spinoza-Ethics/voicenpc"
$releaseTool = Join-Path $root "tools\release_marker.py"

if ($Publish) {
    $log = Join-Path $root "build\release-on-push.log"
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $log) | Out-Null
    Start-Transcript -LiteralPath $log -Force | Out-Null
    try {
        $zip = Join-Path $root "dist\voicenpc-v$Version.zip"

        $deadline = (Get-Date).AddMinutes(15)
        $remoteSha = $null
        while ((Get-Date) -lt $deadline) {
            $line = cmd /c "git -C `"$root`" ls-remote origin refs/heads/main 2>nul" | Select-Object -First 1
            if ($line) { $remoteSha = ($line -split "\s+")[0] }
            if ($remoteSha -eq $Sha) { break }
            Start-Sleep -Seconds 5
        }
        if ($remoteSha -ne $Sha) { throw "origin/main never reached $Sha; no release created." }

        gh release create "v$Version" $zip `
            --repo $repo `
            --target $Sha `
            --title "voicenpc v$Version" `
            --generate-notes `
            --latest
        if ($LASTEXITCODE -ne 0) { throw "gh release create failed." }
        Write-Host "Published release v$Version."

        python $releaseTool check $Version
        if ($LASTEXITCODE -eq 0) { python $releaseTool clear }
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

python $releaseTool check $version
if ($LASTEXITCODE -ne 0) {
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
    exit 0
}

$self = $PSCommandPath
$args = "-NoProfile -ExecutionPolicy Bypass -File `"$self`" -Publish -Sha $Sha -Version $version"
Start-Process -FilePath "powershell.exe" -ArgumentList $args -WindowStyle Hidden
Write-Host "Release v$version (zip ready) will be published once the push lands." -ForegroundColor Green
exit 0
