$ErrorActionPreference = "Continue"

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$out = Join-Path $root "src-tauri\sidecar-dist"
$work = Join-Path $PSScriptRoot "build\pyinstaller"

if (Test-Path $out) {
    Remove-Item -LiteralPath $out -Recurse -Force
}

& $python -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --name wavreader-sidecar `
    --paths $PSScriptRoot `
    --collect-data langdetect `
    --distpath $out `
    --workpath $work `
    --specpath $work `
    (Join-Path $PSScriptRoot "sidecar_entry.py")

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE"
}

$exe = Join-Path $out "wavreader-sidecar\wavreader-sidecar.exe"
if (-not (Test-Path $exe)) {
    throw "sidecar executable not found at $exe"
}
Write-Output "sidecar built: $exe"
