# Local development launcher for Windows PowerShell 5.1+.
[CmdletBinding()]
param(
    [switch]$Stop,
    [switch]$NoBrowser,
    [switch]$SmokeTest,
    [ValidateRange(5, 300)][int]$StartupTimeoutSeconds = 60,
    [ValidateRange(5, 120)][int]$ShutdownTimeoutSeconds = 20
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$projectRoot = $PSScriptRoot
$frontendRoot = Join-Path $projectRoot 'frontend'
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$apiUrl = 'http://127.0.0.1:8000/api/health'
$siteUrl = 'http://127.0.0.1:5173'
$ownedProcesses = @()
$logFiles = @()
$exitCode = 0
$processHost = $null
# Names are scoped to this workspace and Windows session.
$hasher = [System.Security.Cryptography.SHA256]::Create()
try {
    $rootBytes = [System.Text.Encoding]::UTF8.GetBytes($projectRoot.ToLowerInvariant())
    $workspaceId = [System.BitConverter]::ToString($hasher.ComputeHash($rootBytes)).Replace('-', '')
} finally { $hasher.Dispose() }
$signalName = "Local\CreditLens-$workspaceId"
try {
    if (-not ('CreditLensProcessHost' -as [type])) {
        Add-Type -Path (Join-Path $projectRoot 'launcher\WindowsProcessHost.cs')
    }
} catch {
    Write-Error "Cannot load Windows process supervisor: $($_.Exception.Message)" -ErrorAction Continue
    exit 1
}
function Assert-FreePort([int]$Port) {
    # TCP TIME_WAIT sockets can reject an exclusive rebind after all processes exit.
    # Check actual LISTEN sockets instead; service startup still uses strict ports.
    $listeners = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    if (@($listeners | Where-Object Port -eq $Port).Count) {
        throw "Port $Port still has a listener. Stop its existing service before launching CreditLens. No unrelated service was stopped."
    }
}
function Wait-ServicePortsFree {
    $timer = [System.Diagnostics.Stopwatch]::StartNew()
    do {
        $listeners = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
        $busy = @($listeners | Where-Object Port -in 8000,5173 | Select-Object -ExpandProperty Port -Unique)
        if (-not $busy.Count) { return }
        Start-Sleep -Milliseconds 100
    } while ($timer.Elapsed.TotalSeconds -lt $ShutdownTimeoutSeconds)
    throw "Shutdown could not verify free service ports: $($busy -join ', ') still listening. No unrelated listener was terminated."
}
function Get-Ready([string]$Url, [switch]$Health) {
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 2
        if ($response.StatusCode -ne 200) { return $false }
        if ($Health) { return (($response.Content | ConvertFrom-Json).status -eq 'ok') }
        return ($response.Content -match '<div id="root">')
    } catch { return $false }
}
function Assert-Running {
    if ($processHost -and $processHost.StopRequested) { return }
    foreach ($service in $script:ownedProcesses) {
        $service.Process.Refresh()
        if ($service.Process.HasExited) {
            throw "$($service.Name) exited unexpectedly (exit code $($service.Process.ExitCode)). See startup logs below."
        }
    }
}

if ($Stop) {
    try {
        [CreditLensProcessHost]::Stop($signalName, $ShutdownTimeoutSeconds * 1000)
        Wait-ServicePortsFree
        Write-Host 'Shutdown verified: launcher acknowledged completion, all owned processes exited, and ports 8000/5173 are free.'
        exit 0
    } catch {
        Write-Error "CreditLens shutdown FAILED: $($_.Exception.Message)" -ErrorAction Continue
        exit 1
    }
}

try {
    foreach ($relativePath in @('.venv\Scripts\python.exe', 'api.py', 'predict.py',
        'models\credit_card_approval.joblib', 'models\credit_card_approval.metadata.json',
        'frontend\package.json', 'frontend\node_modules\vite\bin\vite.js',
        'frontend\node_modules\react\package.json', 'frontend\node_modules\@vitejs\plugin-react\package.json')) {
        if (-not (Test-Path -LiteralPath (Join-Path $projectRoot $relativePath) -PathType Leaf)) {
            throw "Missing prerequisite: $relativePath. Follow README.md Setup using the existing .venv and npm.cmd ci."
        }
    }
    $node = (Get-Command node.exe -CommandType Application -ErrorAction SilentlyContinue)
    $npm = (Get-Command npm.cmd -CommandType Application -ErrorAction SilentlyContinue)
    if (-not $node -or -not $npm) { throw 'Node.js and npm.cmd must be on PATH. Install a Vite-compatible Node.js runtime; see README.md.' }
    $nodeVersion = & $node.Source -p 'process.versions.node'
    if ($LASTEXITCODE -ne 0) { throw 'Unable to run node.exe.' }
    $version = [version]$nodeVersion
    if (-not (($version.Major -eq 20 -and $version.Minor -ge 19) -or $version -ge [version]'22.12.0')) {
        throw "Node.js $nodeVersion is unsupported. Vite requires ^20.19.0 or >=22.12.0."
    }
    Assert-FreePort 8000
    Assert-FreePort 5173
    Push-Location $projectRoot
    try {
        # Import the real API/model without refitting or evaluating the test set.
        $preflight = & $python -B -c 'import api, uvicorn' 2>&1
        if ($LASTEXITCODE -ne 0) { throw "Python API/model prerequisite check failed. Check README.md Setup.`n$($preflight -join "`n")" }
    } finally { Pop-Location }
    $processHost = [CreditLensProcessHost]::new($signalName)
    $processHost.StartKeyboard()
    $logRoot = Join-Path ([System.IO.Path]::GetTempPath()) ('CreditLens-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $logRoot | Out-Null
    Write-Host "Startup logs: $logRoot"
    $apiOut = Join-Path $logRoot 'backend.stdout.log'
    $apiErr = Join-Path $logRoot 'backend.stderr.log'
    $webOut = Join-Path $logRoot 'frontend.stdout.log'
    $webErr = Join-Path $logRoot 'frontend.stderr.log'
    $logFiles = @($apiOut, $apiErr, $webOut, $webErr)
    # cmd performs only quoted log redirection; the supervisor creates it suspended,
    # assigns job membership, then resumes it. All Python/npm/Vite descendants stay owned.
    $apiArguments = '/d /s /c ""{0}" -B -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log 1>"{1}" 2>"{2}""' -f $python, $apiOut, $apiErr
    $backendProcess = $processHost.Start($env:ComSpec, $apiArguments, $projectRoot)
    $ownedProcesses += @{ Name = 'FastAPI backend'; Process = $backendProcess }
    $npmArguments = '/d /s /c ""{0}" run dev -- --clearScreen false 1>"{1}" 2>"{2}""' -f $npm.Source, $webOut, $webErr
    $frontendProcess = $processHost.Start($env:ComSpec, $npmArguments, $frontendRoot)
    $ownedProcesses += @{ Name = 'Vite frontend'; Process = $frontendProcess }
    $timer = [System.Diagnostics.Stopwatch]::StartNew()
    $ready = $false
    Write-Host 'Waiting for FastAPI, Vite, and the frontend API proxy...'
    while ($timer.Elapsed.TotalSeconds -lt $StartupTimeoutSeconds) {
        if ($processHost.StopRequested) { throw 'Startup cancelled by shutdown request.' }
        Assert-Running
        if ((Get-Ready $apiUrl -Health) -and (Get-Ready $siteUrl) -and (Get-Ready "$siteUrl/api/health" -Health)) {
            $ready = $true
            break
        }
        Start-Sleep -Milliseconds 300
    }
    if (-not $ready) { throw "Startup timed out after $StartupTimeoutSeconds seconds. Check the backend/frontend logs below and ports 8000/5173." }
    Assert-Running
    Write-Host "CreditLens is ready: $siteUrl"
    if (-not $NoBrowser -and -not $SmokeTest) {
        try { Start-Process $siteUrl }
        catch { Write-Warning "Could not open the browser. Open $siteUrl manually. $($_.Exception.Message)" }
    }
    if ($SmokeTest) {
        Write-Host 'Smoke test passed: backend, frontend HTML, and proxied health returned HTTP 200.'
    } else {
        Write-Host 'Keep this terminal open. Press Q (or Ctrl+C), or run this script with -Stop in another terminal.'
        while (-not $processHost.WaitForStop(200)) { Assert-Running }
    }
} catch {
    $exitCode = 1
    Write-Error "CreditLens startup/runtime failure: $($_.Exception.Message)" -ErrorAction Continue
    foreach ($logFile in $logFiles) {
        if (Test-Path -LiteralPath $logFile) {
            Write-Host "--- $logFile (last 20 lines) ---"
            Get-Content -LiteralPath $logFile -Tail 20
        }
    }
} finally {
    if ($processHost) {
        $cleanupOK = $false
        try {
            $processHost.KillAndWait($ShutdownTimeoutSeconds * 1000)
            if ($ownedProcesses.Count) {
                Wait-ServicePortsFree
            }
            $cleanupOK = $true
            Write-Host 'Shutdown verified: all launcher-owned processes exited and service ports are free.'
        } catch {
            $exitCode = 1
            Write-Error "CreditLens cleanup FAILED: $($_.Exception.Message)" -ErrorAction Continue
        } finally {
            $processHost.Complete($cleanupOK)
            $processHost.Dispose()
        }
    }
}
exit $exitCode
