$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root "sidecar\.venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "sidecar venv not found: $python"
}

& $python (Join-Path $PSScriptRoot "smoke_argos.py") @args
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
