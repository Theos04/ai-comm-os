# AI Communication OS - One-Click Start Script

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Starting AI Communication OS..." -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# 0. Check if Docker is running
Write-Host "Checking Docker status..." -ForegroundColor Yellow
docker info >$null 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "Error: Docker Desktop is not running or not accessible." -ForegroundColor Red
    Write-Host "Please start Docker Desktop and try again." -ForegroundColor Yellow
    exit 1
}

# 1. Start Docker Containers
Write-Host "Starting Docker services..." -ForegroundColor Yellow
docker compose up -d
if ($LASTEXITCODE -ne 0) {
    Write-Host "Error: Failed to start Docker services." -ForegroundColor Red
    exit 1
}

# 2. Launch Local Chrome with Profile
# Note: Port changed to 9241 to avoid conflict with dockerized chrome-bulky on 9240
Write-Host "Launching Chrome with Local Profile (Bulky Bot)..." -ForegroundColor Yellow
$chromePath = "D:\Win_1130649_chrome-win\chrome-win\chrome.exe"
$userDataDir = "C:\Users\mailt\AppData\Local\Chromium\User Data\Default"
$remotePort = 9241 

# Check if Chrome is already running on that port
$portCheck = netstat -ano | findstr ":$remotePort"
if ($portCheck) {
    Write-Host "Warning: Something is already running on port $remotePort. Chrome might already be open." -ForegroundColor Magenta
}
else {
    Start-Process $chromePath -ArgumentList "--remote-debugging-port=$remotePort", "--user-data-dir=`"$userDataDir`""
    Write-Host "Chrome launched successfully on port $remotePort." -ForegroundColor Green
}

# 3. Wait for services
Write-Host "Waiting for services to initialize..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

Write-Host ""
Write-Host "Everything is ready!" -ForegroundColor Green
Write-Host "Dashboard: http://localhost:5000" -ForegroundColor Cyan
Write-Host "Local Chrome Debug: http://localhost:9241" -ForegroundColor Cyan
Write-Host "Docker Chrome Debug: http://localhost:9240" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
