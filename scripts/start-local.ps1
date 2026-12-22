$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python)) {
    py -3 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 or newer is required.' }
}
& $python -c "import sys; assert sys.version_info >= (3,12), 'Python 3.12 or newer required'"
if ($LASTEXITCODE -ne 0) { throw 'Unsupported Python version' }
& $python -m pip install -r backend/requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Backend dependency installation failed' }
if (!(Test-Path -LiteralPath 'frontend\node_modules')) {
    npm.cmd --prefix frontend ci
    if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed' }
}
$cluster = Join-Path $projectRoot '.run\postgres-data'
$pgCtl = 'C:\Program Files\PostgreSQL\16\bin\pg_ctl.exe'
if ((Test-Path -LiteralPath $cluster) -and (Test-Path -LiteralPath $pgCtl)) {
    & $pgCtl -D $cluster status | Out-Null
    if ($LASTEXITCODE -ne 0) {
        & $pgCtl -D $cluster -l (Join-Path $projectRoot '.run\postgres.log') -o '-h 127.0.0.1 -p 55432' -w start
        if ($LASTEXITCODE -ne 0) { throw 'Project database did not start' }
    }
}
& $python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw 'Migration failed' }
$logDir = Join-Path $projectRoot '.run'
[void][IO.Directory]::CreateDirectory($logDir)
function IsReady([string]$url) {
    try { return (Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 -Uri $url).StatusCode -eq 200 }
    catch { return $false }
}
if (!(IsReady 'http://127.0.0.1:8000/api/health')) {
    Start-Process -WindowStyle Hidden -FilePath $python -ArgumentList '-m','uvicorn','backend.app.main:app','--host','127.0.0.1','--port','8000','--no-access-log' -WorkingDirectory $projectRoot -RedirectStandardError (Join-Path $logDir 'api.stderr.log') -RedirectStandardOutput (Join-Path $logDir 'api.stdout.log')
}
if (!(IsReady 'http://127.0.0.1:5173/')) {
    $nodePath = (Get-Command node.exe).Source
    Start-Process -WindowStyle Hidden -FilePath $nodePath -ArgumentList 'node_modules/vite/bin/vite.js','--host','127.0.0.1','--port','5173','--strictPort' -WorkingDirectory (Join-Path $projectRoot 'frontend') -RedirectStandardError (Join-Path $logDir 'web.stderr.log') -RedirectStandardOutput (Join-Path $logDir 'web.stdout.log')
}
for ($i = 0; $i -lt 20; $i++) {
    if ((IsReady 'http://127.0.0.1:5173/') -and (IsReady 'http://127.0.0.1:8000/api/health')) {
        Write-Output 'AeroCipher is ready at http://127.0.0.1:5173/'
        return
    }
    Start-Sleep -Seconds 1
}
throw 'Startup timed out. Inspect .run logs and any processes occupying ports 5173 or 8000.'

