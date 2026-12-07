param(
    [string]$OutputPath = "backups/ai-dev-os-backup.sql",
    [string]$EncryptionKey = $env:BACKUP_ENCRYPTION_KEY
)

$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')

$backupDir = Split-Path -Parent $OutputPath
if ($backupDir) {
    New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
}

$dumpLines = docker compose exec -T postgres pg_dump -U ai_dev_os ai_dev_os
$dumpText = ($dumpLines -join "`n") + "`n"
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText((Join-Path (Get-Location) $OutputPath), $dumpText, $utf8NoBom)

if ($EncryptionKey) {
    $encPath = "$OutputPath.enc"
    $pythonExe = if (Test-Path ".venv-1/Scripts/python.exe") { ".venv-1/Scripts/python.exe" } else { "python" }
    & $pythonExe -c "import sys; from cryptography.fernet import Fernet; k=sys.argv[1].encode(); data=open(sys.argv[2],'rb').read(); open(sys.argv[3],'wb').write(Fernet(k).encrypt(data))" $EncryptionKey $OutputPath $encPath
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to encrypt backup"
    }
    Remove-Item -Force $OutputPath
    Write-Host "Encrypted backup written to $encPath"
} else {
    Write-Host "Plaintext backup written to $OutputPath (set BACKUP_ENCRYPTION_KEY to encrypt)"
}
