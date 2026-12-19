# PaperMind AI - Master Orchestrator Startup Script
Clear-Host
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "           PaperMind AI — System Startup Orchestrator            " -ForegroundColor Cyan
Write-Host "       Your Intelligent Multi-Document Research Companion        " -ForegroundColor White
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host ""

$AllChecksPassed = $true

# 1. Check Python
Write-Host "[1/4] Checking Python runtime..." -NoNewline
$PythonCmd = Get-Command python -ErrorAction SilentlyContinue
if ($PythonCmd) {
    $PyVer = & python --version 2>&1
    Write-Host " OK ($PyVer)" -ForegroundColor Green
} else {
    Write-Host " FAILED" -ForegroundColor Red
    Write-Host "      Python 3.11+ is required but not found in PATH." -ForegroundColor Yellow
    $AllChecksPassed = $false
}

# 2. Check Node.js & npm
Write-Host "[2/4] Checking Node.js & npm..." -NoNewline
$NodeCmd = Get-Command node -ErrorAction SilentlyContinue
$NpmCmd = Get-Command npm -ErrorAction SilentlyContinue
if ($NodeCmd -and $NpmCmd) {
    $NodeVer = & node --version
    Write-Host " OK (Node $NodeVer)" -ForegroundColor Green
} else {
    Write-Host " FAILED" -ForegroundColor Red
    Write-Host "      Node.js and npm are required. Install from https://nodejs.org" -ForegroundColor Yellow
    $AllChecksPassed = $false
}

# 3. Check Ollama Service & Default Model (qwen2.5:3b)
Write-Host "[3/4] Checking Ollama local LLM daemon..." -NoNewline
try {
    $OllamaResponse = Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -Method Get -TimeoutSec 3 -ErrorAction Stop
    Write-Host " OK (Connected)" -ForegroundColor Green
    
    $AvailableModels = $OllamaResponse.models | ForEach-Object { $_.name }
    $HasQwen = $false
    foreach ($m in $AvailableModels) {
        if ($m -like "qwen2.5:3b*" -or $m -like "qwen2.5*") {
            $HasQwen = $true
            break
        }
    }
    
    if ($HasQwen) {
        Write-Host "      Model 'qwen2.5:3b' is installed and ready." -ForegroundColor Green
    } else {
        Write-Host "      [WARNING] Model 'qwen2.5:3b' was not found in Ollama." -ForegroundColor Yellow
        Write-Host "      To pull the model, open another terminal and run:" -ForegroundColor Yellow
        Write-Host "      ollama pull qwen2.5:3b" -ForegroundColor Cyan
    }
} catch {
    Write-Host " OFFLINE" -ForegroundColor Yellow
    Write-Host "      [NOTICE] Ollama daemon is not responding at http://localhost:11434." -ForegroundColor Yellow
    Write-Host "      AI features require Ollama. Start it by running: 'ollama serve'" -ForegroundColor Yellow
    Write-Host "      (Document browsing, text extraction, and FAISS indexing will still work)." -ForegroundColor Gray
}

# 4. Check Backend and Frontend Directories
Write-Host "[4/4] Checking project structure..." -NoNewline
$BackendDir = Join-Path $PSScriptRoot "backend"
$FrontendDir = Join-Path $PSScriptRoot "frontend"

if ((Test-Path $BackendDir) -and (Test-Path $FrontendDir)) {
    Write-Host " OK" -ForegroundColor Green
} else {
    Write-Host " FAILED" -ForegroundColor Red
    Write-Host "      Project folders 'backend' or 'frontend' were not found." -ForegroundColor Yellow
    $AllChecksPassed = $false
}

if (-not $AllChecksPassed) {
    Write-Host "`n[ERROR] Prerequisites check failed. Please resolve the issues above." -ForegroundColor Red
    Read-Host "Press Enter to exit..."
    exit 1
}

Write-Host "`n-----------------------------------------------------------------" -ForegroundColor Gray
Write-Host "  Launching Services in Separate Windows..." -ForegroundColor White
Write-Host "-----------------------------------------------------------------" -ForegroundColor Gray

# Launch Backend in new window
$BackendScript = Join-Path $PSScriptRoot "start_backend.ps1"
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$BackendScript`""

Start-Sleep -Seconds 2

# Launch Frontend in new window
$FrontendScript = Join-Path $PSScriptRoot "start_frontend.ps1"
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$FrontendScript`""

Write-Host "`n=================================================================" -ForegroundColor Cyan
Write-Host "  PaperMind AI is booting up!                                    " -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "  Web Application:      http://localhost:5173" -ForegroundColor Green
Write-Host "  Backend API:          http://localhost:8000" -ForegroundColor Green
Write-Host "  Interactive API Docs: http://localhost:8000/docs" -ForegroundColor Green
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "Keep both terminal windows open while using PaperMind AI.`n" -ForegroundColor Gray
