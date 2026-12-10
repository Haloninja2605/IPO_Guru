$ErrorActionPreference = "Stop"

$repoRoot = $PSScriptRoot
$backendDir = Join-Path $repoRoot "backend"
$frontendDir = Join-Path $repoRoot "frontend"
$venvDir = Join-Path $backendDir ".venv"
$venvPython = Join-Path $venvDir "Scripts\python.exe"
$envFile = Join-Path $backendDir ".env"
$envExample = Join-Path $backendDir ".env.example"

function Get-RequiredCommand {
    param(
        [string]$Name,
        [string]$InstallHint
    )

    $command = Get-Command $Name -ErrorAction SilentlyContinue
    if (-not $command) {
        throw "$Name is required. $InstallHint"
    }

    return $command
}

function Start-ProjectConsole {
    param(
        [string]$Title,
        [string]$WorkingDirectory,
        [string]$Command
    )

    $escapedDirectory = $WorkingDirectory.Replace("'", "''")
    $consoleCommand = "`$Host.UI.RawUI.WindowTitle = '$Title'; Set-Location -LiteralPath '$escapedDirectory'; $Command"
    $encodedCommand = [Convert]::ToBase64String(
        [Text.Encoding]::Unicode.GetBytes($consoleCommand)
    )
    $powerShellExe = (Get-Process -Id $PID).Path

    return Start-Process -FilePath $powerShellExe `
        -ArgumentList @("-NoExit", "-EncodedCommand", $encodedCommand) `
        -PassThru
}

function Wait-ForService {
    param(
        [string]$Url,
        [string]$ServiceName
    )

    $deadline = (Get-Date).AddSeconds(90)
    $lastError = "No response received."
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) {
                Write-Host "$ServiceName is ready at $Url"
                return
            }
        }
        catch {
            $lastError = $_.Exception.Message
        }

        Start-Sleep -Seconds 2
    }

    throw "$ServiceName did not start at $Url within 90 seconds. Last error: $lastError"
}

$pythonLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
if (-not $pythonLauncher) {
    $pythonLauncher = Get-RequiredCommand `
        -Name "python.exe" `
        -InstallHint "Install Python 3.12 or newer."
}
$node = Get-Command node.exe -ErrorAction SilentlyContinue
if (-not $node) {
    $nodeCandidates = @(
        (Join-Path $env:ProgramFiles "nodejs\node.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\nodejs\node.exe")
    )
    $nodePath = $nodeCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if ($nodePath) {
        $node = [pscustomobject]@{ Name = "node.exe"; Source = $nodePath }
    }
}
if (-not $node) {
    throw "node.exe was not found on PATH or in the standard Node.js install folders. Add its install folder to PATH, then reopen PowerShell."
}

$nodeDirectory = Split-Path -Parent $node.Source
if (-not (($env:PATH -split ";") -contains $nodeDirectory)) {
    $env:PATH = "$nodeDirectory;$env:PATH"
}

$npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $npm) {
    $npmPath = Join-Path $nodeDirectory "npm.cmd"
    if (Test-Path -LiteralPath $npmPath) {
        $npm = [pscustomobject]@{ Name = "npm.cmd"; Source = $npmPath }
    }
}
if (-not $npm) {
    throw "npm.cmd was not found alongside Node.js. Repair or reinstall Node.js, then try again."
}

$docker = Get-Command docker.exe -ErrorAction SilentlyContinue
if (-not $docker) {
    $dockerPath = Join-Path $env:ProgramFiles "Docker\Docker\resources\bin\docker.exe"
    if (Test-Path -LiteralPath $dockerPath) {
        $docker = [pscustomobject]@{ Name = "docker.exe"; Source = $dockerPath }
    }
}
if (-not $docker) {
    throw "docker.exe was not found. Install and start Docker Desktop, then reopen PowerShell."
}

$nodeVersionText = (& $node.Source --version).Trim().TrimStart("v")
try {
    $nodeVersion = [version]$nodeVersionText
}
catch {
    throw "Could not determine the installed Node.js version: $nodeVersionText"
}
if ($nodeVersion -lt [version]"22.12.0") {
    throw "Node.js 22.12 or newer is required. Found $nodeVersionText."
}

if (-not (Test-Path -LiteralPath $envFile)) {
    Copy-Item -LiteralPath $envExample -Destination $envFile
    Write-Host "Created backend\.env from the example. Replace its placeholder secrets before production use."
}

Write-Host "Starting PostgreSQL and Redis..."
& $docker.Source compose up -d --wait postgres redis
if ($LASTEXITCODE -ne 0) {
    throw "Docker Compose could not start PostgreSQL and Redis. Review the Docker error above; Docker Desktop may be running while image pulls fail because of registry connectivity, authentication, or TLS."
}

if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host "Creating the backend virtual environment..."
    if ($pythonLauncher.Name -eq "py.exe") {
        & $pythonLauncher.Source -3 -m venv $venvDir
    }
    else {
        & $pythonLauncher.Source -m venv $venvDir
    }
    if ($LASTEXITCODE -ne 0) {
        throw "Could not create the backend virtual environment."
    }
}

$pythonVersionText = (& $venvPython --version).Trim()
if ($pythonVersionText -notmatch "Python\s+(\d+\.\d+)") {
    throw "Could not determine the backend Python version: $pythonVersionText"
}
if ([version]$Matches[1] -lt [version]"3.12") {
    throw "Python 3.12 or newer is required. Found $pythonVersionText."
}

Write-Host "Installing backend dependencies..."
& $venvPython -m pip install -r (Join-Path $backendDir "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    throw "Backend dependency installation failed."
}

$localRedisEnvironment = @{
    REDIS_URL = "redis://localhost:6380/0"
    CELERY_BROKER_URL = "redis://localhost:6380/1"
    CELERY_RESULT_BACKEND = "redis://localhost:6380/2"
    RATELIMIT_STORAGE_URI = "redis://localhost:6380/0"
}
$previousRedisEnvironment = @{}
foreach ($name in $localRedisEnvironment.Keys) {
    $previousRedisEnvironment[$name] = [Environment]::GetEnvironmentVariable(
        $name,
        "Process"
    )
    [Environment]::SetEnvironmentVariable(
        $name,
        $localRedisEnvironment[$name],
        "Process"
    )
}

try {
    Write-Host "Initializing the database..."
    Push-Location $backendDir
    try {
        & $venvPython -m flask --app run.py init-db
        if ($LASTEXITCODE -ne 0) {
            throw "Database initialization failed."
        }
    }
    finally {
        Pop-Location
    }

    Write-Host "Starting the Celery analysis worker..."
    Start-ProjectConsole `
        -Title "IPO Guru - Celery Worker" `
        -WorkingDirectory $backendDir `
        -Command "& '$venvPython' -m celery -A celery_worker.celery worker --loglevel=info --pool=solo" | Out-Null

    Write-Host "Starting the Flask API..."
    Start-ProjectConsole `
        -Title "IPO Guru - Flask API" `
        -WorkingDirectory $backendDir `
        -Command "& '$venvPython' -m flask --app run.py run --debug" | Out-Null
    Wait-ForService -Url "http://127.0.0.1:5000/api/health" -ServiceName "Flask API"
}
finally {
    foreach ($name in $localRedisEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable(
            $name,
            $previousRedisEnvironment[$name],
            "Process"
        )
    }
}

Write-Host "Installing frontend dependencies..."
Push-Location $frontendDir
try {
    & $npm.Source install
    if ($LASTEXITCODE -ne 0) {
        throw "Frontend dependency installation failed."
    }
}
finally {
    Pop-Location
}

Write-Host "Starting the Vite development server..."
Start-ProjectConsole `
    -Title "IPO Guru - Vite" `
    -WorkingDirectory $frontendDir `
    -Command "& '$($npm.Source)' run dev -- --host 127.0.0.1" | Out-Null
Wait-ForService -Url "http://127.0.0.1:5173" -ServiceName "Vite frontend"

Start-Process "http://127.0.0.1:5173"
Write-Host "IPO Guru is running. Keep the Celery, Flask, and Vite windows open."
