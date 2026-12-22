param([string]$Root = "Z:\LILA-Docs-2026-12", [int]$Port = 8765)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (!(Test-Path -LiteralPath $Root -PathType Container)) { throw "Document root not found." }
python scripts/lila_web_server.py --root "$Root" --port $Port
if ($LASTEXITCODE -ne 0) { throw "Knowledge Agent stopped. Check terminal output." }
