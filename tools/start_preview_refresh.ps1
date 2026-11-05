param([switch]$Stop)

$ErrorActionPreference = 'Stop'
$OrtidaRoot = Split-Path -Parent $PSScriptRoot
$OrtidaPython = Join-Path $OrtidaRoot '.venv\Scripts\python.exe'
$OrtidaState = Join-Path $OrtidaRoot 'artifacts\local-preview'
$OrtidaPidFile = Join-Path $OrtidaState 'refresh-worker.json'
New-Item -ItemType Directory -Path $OrtidaState -Force | Out-Null

if (Test-Path -LiteralPath $OrtidaPidFile) {
    $OrtidaWorker = Get-Content -LiteralPath $OrtidaPidFile -Raw | ConvertFrom-Json
    $OrtidaProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($OrtidaWorker.pid)"
    if ($OrtidaProcess -and $OrtidaProcess.ExecutablePath -eq $OrtidaPython -and
        $OrtidaProcess.CommandLine -match 'manage.py.*refresh_creator_sources.*--watch') {
        if (-not $Stop) {
            Write-Output 'The local source refresh worker is already running.'
            exit 0
        }
        $OrtidaChildren = Get-CimInstance Win32_Process -Filter "ParentProcessId=$($OrtidaWorker.pid)"
        foreach ($OrtidaChild in $OrtidaChildren) {
            if ($OrtidaChild.Name -eq 'python.exe' -and $OrtidaChild.CommandLine -match 'manage.py.*refresh_creator_sources.*--watch') {
                Stop-Process -Id $OrtidaChild.ProcessId
            }
        }
        Stop-Process -Id $OrtidaWorker.pid
        Write-Output 'Stopped the local source refresh worker.'
    }
}
if ($Stop) { exit 0 }
if (-not $env:DATABASE_URL) { $env:DATABASE_URL = 'postgresql://ortida:ortida-local-only@127.0.0.1:55432/ortida' }
$env:DJANGO_DEBUG = '1'
$env:ORTIDA_CREATOR_PREVIEW = '1'
$env:PYTHONUNBUFFERED = '1'
$env:PYTHONIOENCODING = 'utf-8'
$OrtidaProcess = Start-Process -FilePath $OrtidaPython -ArgumentList @('manage.py', 'refresh_creator_sources', '--watch') `
    -WorkingDirectory $OrtidaRoot -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $OrtidaState 'refresh.out.log') `
    -RedirectStandardError (Join-Path $OrtidaState 'refresh.err.log')
@{pid=$OrtidaProcess.Id} | ConvertTo-Json | Set-Content -LiteralPath $OrtidaPidFile
Write-Output 'Started the local source refresh worker. It runs while this computer is awake.'
