# Start local static server from repo root
Set-Location $PSScriptRoot\..
Write-Host "Open http://127.0.0.1:8080/public/"
python -m http.server 8080
