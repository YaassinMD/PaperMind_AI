$ErrorActionPreference = "Stop"

$ProjectRoot = $PSScriptRoot
$FrontendPath = Join-Path $ProjectRoot "frontend"
$ExitCode = 0

Write-Host ""
Write-Host "Starting PaperMind AI Frontend..." -ForegroundColor Cyan

try {
    if (-not (Test-Path -LiteralPath $FrontendPath -PathType Container)) {
        throw "Frontend directory not found."
    }

    if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
        throw "Node.js is not installed or not available in PATH."
    }

    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
        throw "npm is not installed or not available in PATH."
    }

    Push-Location $FrontendPath

    if (-not (Test-Path "package.json")) {
        throw "package.json not found in frontend directory."
    }

    if (-not (Test-Path "node_modules")) {
        Write-Host "Installing frontend dependencies..." -ForegroundColor Yellow
        npm install

        if ($LASTEXITCODE -ne 0) {
            throw "npm install failed."
        }
    }

    Write-Host "Node.js and npm verified." -ForegroundColor Green
    Write-Host "Starting Vite development server..." -ForegroundColor Cyan
    Write-Host "Website: http://localhost:5173" -ForegroundColor Green
    Write-Host "Press Ctrl+C to stop the frontend server." -ForegroundColor Gray

    npm run dev -- --host 127.0.0.1

    if ($LASTEXITCODE -ne 0) {
        throw "Vite development server exited with an error."
    }
}
catch {
    Write-Host ("Frontend startup failed: " + $_.Exception.Message) -ForegroundColor Red
    $ExitCode = 1
}
finally {
    if ((Get-Location).Path -eq $FrontendPath) {
        Pop-Location
    }
}

exit $ExitCode
