$ErrorActionPreference = 'Stop'
$OrtidaRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $OrtidaRoot
$env:UV_CACHE_DIR = Join-Path $OrtidaRoot '.cache\uv'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $OrtidaRoot '.python'
if (-not $env:DATABASE_URL) { $env:DATABASE_URL = 'postgresql://ortida:ortida-local-only@127.0.0.1:55432/ortida' }

function Invoke-OrtidaCheck {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Check failed: $Program $Arguments (exit $LASTEXITCODE)" }
}

Invoke-OrtidaCheck -Program 'uv' -Arguments @('lock', '--check', '--offline')
Invoke-OrtidaCheck -Program 'npm' -Arguments @('run', 'build')
Invoke-OrtidaCheck -Program 'uv' -Arguments @('run', '--frozen', 'python', 'tools/compile_catalogs.py')
Invoke-OrtidaCheck -Program 'uv' -Arguments @('run', '--frozen', 'python', 'manage.py', 'collectstatic', '--noinput')
Invoke-OrtidaCheck -Program 'uv' -Arguments @('run', '--frozen', 'python', 'manage.py', 'check')
Invoke-OrtidaCheck -Program 'uv' -Arguments @('run', '--frozen', 'python', 'manage.py', 'makemigrations', '--check', '--dry-run')
Invoke-OrtidaCheck -Program 'uv' -Arguments @('run', '--frozen', 'ruff', 'check', 'ortida', 'tests', 'tools', 'manage.py')
Invoke-OrtidaCheck -Program 'uv' -Arguments @('run', '--frozen', 'mypy', 'ortida/domain')
Invoke-OrtidaCheck -Program 'uv' -Arguments @('run', '--frozen', 'pytest', '-q')
Invoke-OrtidaCheck -Program 'uv' -Arguments @('run', '--frozen', 'python', 'tools/verify_ph0.py')
Write-Output 'Local checks passed. This does not pass PH0 or authorize a release.'
