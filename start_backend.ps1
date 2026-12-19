$ErrorActionPreference = 'Stop'
$ProjectRoot = $PSScriptRoot
$BackendDir = Join-Path $ProjectRoot 'backend'
$Requirements = Join-Path $BackendDir 'requirements.txt'
$MainFile = Join-Path $BackendDir 'app\main.py'
$ExitCode = 0
$LocationPushed = $false

try {
    Write-Host ''
    Write-Host 'Starting PaperMind AI Backend...' -ForegroundColor Cyan

    if (-not (Test-Path $MainFile)) {
        throw 'Backend entry point app/main.py not found.'
    }

    # Reuse an existing virtual environment if available.
    $Candidates = @(
        (Join-Path $BackendDir '.venv\Scripts\python.exe'),
        (Join-Path $BackendDir 'venv\Scripts\python.exe'),
        (Join-Path $ProjectRoot '.venv\Scripts\python.exe')
    )

    $PythonExe = $null

    foreach ($Candidate in $Candidates) {
        if (Test-Path $Candidate) {
            $PythonExe = $Candidate
            break
        }
    }

    # Create a virtual environment if none exists.
    if (-not $PythonExe) {
        $VenvDir = Join-Path $BackendDir '.venv'

        if (Get-Command py -ErrorAction SilentlyContinue) {
            & py -3 -m venv $VenvDir
        } elseif (Get-Command python -ErrorAction SilentlyContinue) {
            & python -m venv $VenvDir
        } else {
            throw 'Python 3 was not found. Install Python and add it to PATH.'
        }

        if ($LASTEXITCODE -ne 0) {
            throw 'Virtual environment creation failed.'
        }

        $PythonExe = Join-Path $VenvDir 'Scripts\python.exe'
    }

    if (-not (Test-Path $PythonExe)) {
        throw 'Virtual environment Python executable is missing.'
    }

    Write-Host 'Python environment verified.' -ForegroundColor Green

    # Install requirements only if essential imports are missing.
    & $PythonExe -c 'import fastapi, uvicorn' 2>$null

    if ($LASTEXITCODE -ne 0) {
        if (-not (Test-Path $Requirements)) {
            throw 'Backend requirements.txt not found.'
        }

        Write-Host 'Installing backend dependencies...' -ForegroundColor Yellow
        & $PythonExe -m pip install -r $Requirements

        if ($LASTEXITCODE -ne 0) {
            throw 'Backend dependency installation failed.'
        }
    }

    # Ensure runtime directories exist.
    $UploadsDir = Join-Path $BackendDir 'data\uploads'
    $IndexesDir = Join-Path $BackendDir 'data\indexes'

    New-Item -ItemType Directory -Path $UploadsDir -Force | Out-Null
    New-Item -ItemType Directory -Path $IndexesDir -Force | Out-Null

    Push-Location $BackendDir
    $LocationPushed = $true

    Write-Host ''
    Write-Host 'API Documentation: http://127.0.0.1:8000/docs' -ForegroundColor Cyan
    Write-Host 'Starting FastAPI with Uvicorn...' -ForegroundColor Green
    Write-Host 'Press Ctrl+C to terminate backend server.' -ForegroundColor Gray

    & $PythonExe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

    if ($LASTEXITCODE -ne 0) {
        $ExitCode = 1
        Write-Host 'Uvicorn exited with an error.' -ForegroundColor Red
    }
}
catch {
    Write-Host ('Backend startup failed: ' + $_.Exception.Message) -ForegroundColor Red
    $ExitCode = 1
}
finally {
    if ($LocationPushed) {
        Pop-Location
    }
}

exit $ExitCode
