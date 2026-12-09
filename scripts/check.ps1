$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $python = Join-Path $root "sidecar\.venv\Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $python)) {
        throw "sidecar venv not found: $python. Install sidecar dependencies first."
    }

    function Invoke-Check([string]$label, [scriptblock]$command) {
        Write-Output "==> $label"
        & $command
        if ($LASTEXITCODE -ne 0) {
            throw "$label failed (exit $LASTEXITCODE)"
        }
    }

    Invoke-Check "TypeScript typecheck" { pnpm exec tsc --noEmit }
    Invoke-Check "Frontend tests" { pnpm test }
    Invoke-Check "Rust format" {
        cargo fmt --manifest-path (Join-Path $root "src-tauri\Cargo.toml") --check
    }
    Invoke-Check "Rust tests" {
        cargo test --manifest-path (Join-Path $root "src-tauri\Cargo.toml")
    }
    Invoke-Check "Sidecar tests" { & $python -m pytest sidecar/tests -q }

    Write-Output "all checks passed"
}
finally {
    Pop-Location
}
