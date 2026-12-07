param(
    [string]$InputPath = "backups/ai-dev-os-backup.sql",
    [string]$EncryptionKey = $env:BACKUP_ENCRYPTION_KEY
)

$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')

if (-not (Test-Path $InputPath)) {
    throw "Backup file not found: $InputPath"
}

$sqlContent = ""
if ($InputPath.EndsWith(".enc")) {
    if (-not $EncryptionKey) {
        throw "Encrypted backup requires -EncryptionKey or BACKUP_ENCRYPTION_KEY"
    }
    $pythonExe = if (Test-Path ".venv-1/Scripts/python.exe") { ".venv-1/Scripts/python.exe" } else { "python" }
    $sqlContent = & $pythonExe -c "import sys; from cryptography.fernet import Fernet; k=sys.argv[1].encode(); print(Fernet(k).decrypt(open(sys.argv[2],'rb').read()).decode('utf-8'), end='')" $EncryptionKey $InputPath
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to decrypt backup"
    }
} else {
    $sqlContent = [System.IO.File]::ReadAllText((Resolve-Path $InputPath))
}

$sqlContent | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U ai_dev_os -d ai_dev_os
Write-Host "Backup restored from $InputPath"
