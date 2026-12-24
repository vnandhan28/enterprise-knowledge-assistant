# Starts everything: checks Ollama, updates the index, then runs the API and the web page.
# Run:  .\start.ps1     Stop:  Ctrl+C
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
Set-Location $PSScriptRoot

if (-not (Test-Path $python)) { Write-Host 'Missing .venv. Follow the setup steps in README.md first.'; exit 1 }
if (-not (Test-Path '.env')) { Write-Host 'Missing .env. Copy .env.example to .env and set the demo passwords.'; exit 1 }

try { Invoke-RestMethod 'http://127.0.0.1:11434/api/version' -TimeoutSec 3 | Out-Null }
catch { Write-Host 'Warning: Ollama is not running. Start it from the Start menu, or answers will not work.' }

& $python -m rag.ingest
if ($LASTEXITCODE -ne 0) { exit 1 }

$api = Start-Process $python '-m uvicorn app.api:app --host 127.0.0.1 --port 8000' -NoNewWindow -PassThru
try {
    Write-Host 'Open http://127.0.0.1:7860 in your browser. Press Ctrl+C to stop.'
    & $python -m app.ui
}
finally {
    # The .venv python starts a child process, so stop the whole tree.
    taskkill /PID $api.Id /T /F 2>$null | Out-Null
}
