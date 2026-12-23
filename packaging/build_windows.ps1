param(
    [string]$Python = '.dml-venv/Scripts/python.exe',
    [string]$Dist = 'dist',
    [string]$Work = 'build'
)

$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $buildPython = (Resolve-Path -LiteralPath $Python).Path
    $release = Join-Path $Dist 'Trailer-Dialogue-Remover'
    if (Test-Path -LiteralPath $release) { throw "A release already exists at $release. Choose a new -Dist directory." }

    & $buildPython -m PyInstaller --log-level WARN --distpath $Dist --workpath $Work packaging/windows.spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE." }

    Copy-Item -LiteralPath packaging/RELEASE.md -Destination $release
    Copy-Item -LiteralPath packaging/licenses -Destination $release -Recurse
    $pythonLicense = & $buildPython -c 'from pathlib import Path; import sys; print(Path(sys.base_prefix) / "LICENSE.txt")'
    if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $pythonLicense)) { throw 'Python license file was not found.' }
    Copy-Item -LiteralPath $pythonLicense -Destination (Join-Path $release 'licenses/Python-LICENSE.txt')
    Write-Output (Resolve-Path -LiteralPath $release).Path
} finally {
    Pop-Location
}
