$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$dir = Join-Path $root "src-tauri\argos-models"
$dest = Join-Path $dir "translate-en_zh-1_9.argosmodel"
$url = "https://argos-net.com/v1/translate-en_zh-1_9.argosmodel"
$expected = "433E7C4F034D87FBE2353161E05F18646D7999452F801A4E1F0378522B9850AB"

New-Item -ItemType Directory -Force -Path $dir | Out-Null

function Test-Archive($path) {
    if (-not (Test-Path -LiteralPath $path)) { return $false }
    $actual = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
    return $actual -eq $expected
}

if (Test-Archive $dest) {
    Write-Output "argos model already present: $dest"
    exit 0
}

if (Test-Path -LiteralPath $dest) {
    Write-Output "argos model checksum mismatch, re-downloading"
    Remove-Item -LiteralPath $dest -Force
}

$partial = "$dest.part"
if (Test-Path -LiteralPath $partial) {
    Remove-Item -LiteralPath $partial -Force
}

Write-Output "downloading $url"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
try {
    Invoke-WebRequest -Uri $url -OutFile $partial -UseBasicParsing
} catch {
    if (Test-Path -LiteralPath $partial) { Remove-Item -LiteralPath $partial -Force }
    throw "failed to download argos model: $_"
}

if (-not (Test-Archive $partial)) {
    Remove-Item -LiteralPath $partial -Force
    throw "argos model checksum mismatch (expected $expected)"
}

Move-Item -LiteralPath $partial -Destination $dest -Force
Write-Output "argos model ready: $dest"
