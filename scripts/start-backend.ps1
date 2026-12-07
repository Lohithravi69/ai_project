param()

$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
