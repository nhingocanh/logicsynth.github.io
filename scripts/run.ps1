$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (!(Test-Path ".venv\Scripts\python.exe") -or !(Test-Path "frontend\dist\index.html")) {
  throw "Run scripts/start.ps1 once first."
}
& .\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
