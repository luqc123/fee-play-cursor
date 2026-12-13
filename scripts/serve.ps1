# Start UTF-8-aware local static server from repo root
Set-Location $PSScriptRoot\..
Write-Host "Open http://127.0.0.1:8080/public/"
Write-Host "Sources page: http://127.0.0.1:8080/public/sources.html"
python scripts/serve_utf8.py --port 8080
