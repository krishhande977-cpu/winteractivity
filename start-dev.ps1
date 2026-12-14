# DeployBot Local Startup Script (Windows PowerShell)
Write-Host "Starting DeployBot Backend (http://localhost:8000) and Frontend (http://localhost:3000)..." -ForegroundColor Cyan

$backendJob = Start-Process -FilePath ".\backend\.venv\Scripts\python.exe" -ArgumentList "-m uvicorn app.main:app --host 0.0.0.0 --port 8000" -WorkingDirectory ".\backend" -PassThru
$frontendJob = Start-Process -FilePath "npm.cmd" -ArgumentList "run dev" -WorkingDirectory ".\frontend" -PassThru

Write-Host "Backend PID: $($backendJob.Id) | Frontend PID: $($frontendJob.Id)" -ForegroundColor Green
Write-Host "Open http://localhost:3000 in your browser (Demo login: demo@deploybot.dev / DeployBot123!)" -ForegroundColor Yellow
