# One-time developer setup. Run from the project folder:
#
#   powershell -ExecutionPolicy Bypass -File setup-dev.ps1
#
# It checks Python and the C++ compiler, installs the Python packages,
# builds the DLL and runs every test. Safe to run again at any time.

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$ok = $true

function Step($text) { Write-Host ""; Write-Host "== $text" -ForegroundColor Cyan }
function Good($text) { Write-Host "  OK   $text" -ForegroundColor Green }
function Bad($text) { Write-Host "  MISSING  $text" -ForegroundColor Yellow; $script:ok = $false }

Step "Python 3.11 or newer"
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) {
    Bad "Python not found. Install it from https://www.python.org/downloads/ and tick 'Add python.exe to PATH'."
} else {
    $v = (& python -c "import sys; print('%d.%d' % sys.version_info[:2])").Trim()
    if ([version]$v -lt [version]"3.11") { Bad "Python $v found, but 3.11 or newer is needed." } else { Good "Python $v" }
}

Step "C++ compiler (Visual Studio Build Tools)"
$vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
$vs = if (Test-Path -LiteralPath $vswhere) {
    & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
}
if ($vs) {
    Good "Found at $vs"
} else {
    Bad "Install 'Build Tools for Visual Studio' from https://visualstudio.microsoft.com/downloads/ and tick 'Desktop development with C++'."
}

if (-not $ok) {
    Write-Host ""
    Write-Host "Install the missing items above, then run setup-dev.ps1 again." -ForegroundColor Yellow
    exit 1
}

Step "Installing Python packages"
& python -m pip install --upgrade -r (Join-Path $root "companion\requirements-dev.txt")
if ($LASTEXITCODE -ne 0) { throw "pip install failed." }

Step "Building the DLL"
& cmd /c (Join-Path $root "dll\build.bat")
if ($LASTEXITCODE -ne 0) { throw "DLL build failed." }

Step "Running tests"
Push-Location (Join-Path $root "companion"); try { & python -m pytest tests -q } finally { Pop-Location }
$a = $LASTEXITCODE
Push-Location (Join-Path $root "dll"); try { & python -m pytest tests -q } finally { Pop-Location }
$b = $LASTEXITCODE
Push-Location $root; try { & python -m pytest tools -q } finally { Pop-Location }
$c = $LASTEXITCODE
if ($a -ne 0 -or $b -ne 0 -or $c -ne 0) { throw "Some tests failed (see above)." }

Step "Enabling the release-on-push hook"
& git -C $root config core.hooksPath .githooks
if ($LASTEXITCODE -ne 0) { throw "Could not set core.hooksPath (is this a git clone?)." }
Good "Pushing main publishes a GitHub Release when build.ps1 was answered Yes for that version"

Step "Setup complete"
Write-Host "Next:"
Write-Host "  1. Start the companion:   cd companion; python main.py"
Write-Host "     The first run asks for your Gemini API key and saves it to companion\config.json."
Write-Host "  2. Build a release:       powershell -ExecutionPolicy Bypass -File build.ps1"
Write-Host "     It asks whether to publish a GitHub Release for this version on the next push."
