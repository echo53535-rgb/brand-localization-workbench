# Modified for the portfolio fork. Local startup only; does not install dependencies.
param([int]$Port = 8742, [switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$url = "http://127.0.0.1:$Port"
try {
    $health = Invoke-RestMethod -Uri "$url/healthz" -TimeoutSec 2
    if ($health.ok -and $health.capabilities.localization) {
        Write-Host "本地化工作台已运行：$url"
        if (-not $NoBrowser) { Start-Process $url }
        exit 0
    }
} catch { }
$candidates = @((Join-Path $projectRoot '.venv\Scripts\python.exe'), (Join-Path $projectRoot '..\local-demo-runtime\python.exe'))
$python = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $python) {
    $command = Get-Command python -ErrorAction SilentlyContinue
    if ($command) { $python = $command.Source }
}
if (-not $python) { throw '请安装 Python 3.11+，并按 README 安装依赖。' }
$env:JIANZHOU_PORT = [string]$Port
$env:JIANZHOU_DEMO = '1'
$env:JIANZHOU_PORTFOLIO_EMPTY = '1'
$env:PYTHONUTF8 = '1'
$env:JIANZHOU_DATA_DIR = Join-Path $projectRoot 'data/overseas'
$env:JIANZHOU_NO_BROWSER = if ($NoBrowser) { '1' } else { '0' }
Set-Location -LiteralPath $projectRoot
& $python app.py
exit $LASTEXITCODE

