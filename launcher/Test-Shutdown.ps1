# Integration checks: real loopback services, no model changes and no browser.
[CmdletBinding()]
param()
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$launcher = Join-Path $projectRoot 'Start-CreditLens.ps1'
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$testLogs = Join-Path $env:TEMP ('CreditLens-shutdown-tests-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $testLogs | Out-Null
$sentinels = @()
$activeLauncher = $null
$checks = 0
function Assert([bool]$Condition, [string]$Message) { if (-not $Condition) { throw $Message } }
function Pass([string]$Message) { $script:checks++; Write-Host "PASS: $Message" }
function Listeners {
    @([System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() | Where-Object Port -in 8000,5173)
}
function Start-Launcher([string]$Name) {
    $out = Join-Path $testLogs "$Name.stdout.log"
    $err = Join-Path $testLogs "$Name.stderr.log"
    $process = Start-Process powershell.exe -WindowStyle Hidden -PassThru -WorkingDirectory $env:TEMP `
        -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" -NoBrowser' -f $launcher) `
        -RedirectStandardOutput $out -RedirectStandardError $err
    $null = $process.Handle
    $script:activeLauncher = $process
    $deadline = [datetime]::UtcNow.AddSeconds(90)
    do {
        if ($process.HasExited) { throw "Launcher exited early: $(Get-Content $err -Raw)" }
        if ((Get-Content $out -Raw) -match 'CreditLens is ready:') { return $process }
        Start-Sleep -Milliseconds 100
    } while ([datetime]::UtcNow -lt $deadline)
    throw "Launcher readiness timeout. Logs: $testLogs"
}
function Snapshot-Descendants([int]$RootId) {
    $all = @(Get-CimInstance Win32_Process)
    $ids = @($RootId)
    $found = @()
    $foundIds = @()
    do {
        $next = @($all | Where-Object { $_.ParentProcessId -in $ids -and $_.ProcessId -notin $foundIds })
        $found += $next
        $ids = @($next | Select-Object -ExpandProperty ProcessId)
        $foundIds += $ids
    } while ($ids.Count)
    @($found)
}
function Verify-Exit($Process, $Snapshot, [int]$Expected = 0) {
    Assert ($Process.WaitForExit(15000)) 'Launcher did not exit.'
    Assert ($Process.ExitCode -eq $Expected) "Launcher exit $($Process.ExitCode), expected $Expected. Logs: $testLogs"
    foreach ($before in $Snapshot) {
        $current = Get-CimInstance Win32_Process -Filter "ProcessId=$($before.ProcessId)"
        Assert (-not $current -or $current.CreationDate -ne $before.CreationDate) "Owned descendant $($before.ProcessId) survived."
    }
    Assert (@(Listeners).Count -eq 0) 'A service port still has a listener.'
    foreach ($sentinel in $script:sentinels) { Assert (-not $sentinel.HasExited) 'An unrelated Python/Node sentinel was terminated.' }
    foreach ($url in @('http://127.0.0.1:8000/api/health','http://127.0.0.1:5173')) {
        $responded = $false
        try { $null = Invoke-WebRequest -UseBasicParsing $url -TimeoutSec 2; $responded = $true } catch { }
        Assert (-not $responded) "$url still responds after shutdown."
    }
    $script:activeLauncher = $null
}
try {
    Assert (@(Listeners).Count -eq 0) 'Ports 8000/5173 must be free; no existing service was stopped.'
    $sentinels += Start-Process $python -WindowStyle Hidden -PassThru -ArgumentList '-B -c "import time; time.sleep(300)"'
    $sentinels += Start-Process (Get-Command node.exe).Source -WindowStyle Hidden -PassThru -ArgumentList '-e "setInterval(()=>{},1000)"'
    foreach ($sentinel in $sentinels) { $null = $sentinel.Handle }

    $process = Start-Launcher 'normal'
    $snapshot = @(Snapshot-Descendants $process.Id)
    Assert ($snapshot.Count -ge 5) 'Expected Python/npm/Vite descendants were not captured.'
    $output = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $launcher -Stop 2>&1
    Assert ($LASTEXITCODE -eq 0 -and ($output -join "`n") -match 'Shutdown verified:') "Stop failed: $output"
    Verify-Exit $process $snapshot
    Pass 'External -Stop verifies launcher exit, every captured descendant, closed HTTP endpoints/ports, and unrelated Python/Node survival.'

    $process = Start-Launcher 'orphan'
    $snapshot = @(Snapshot-Descendants $process.Id)
    $rootWrapper = $snapshot | Where-Object { $_.ParentProcessId -eq $process.Id -and $_.Name -eq 'cmd.exe' } | Select-Object -First 1
    Assert ($null -ne $rootWrapper) 'Service root wrapper not found.'
    Stop-Process -Id $rootWrapper.ProcessId -Force
    Verify-Exit $process $snapshot 1
    Pass 'Unexpected root-wrapper exit cleans up even orphaned descendants; unrelated Python/Node survive.'

    foreach ($inputKind in @('Q', 'CtrlC')) {
        $process = Start-Launcher $inputKind
        $snapshot = @(Snapshot-Descendants $process.Id)
        & $python -B (Join-Path $PSScriptRoot 'Send-TestConsoleInput.py') $process.Id $inputKind
        Assert ($LASTEXITCODE -eq 0) "$inputKind console injection failed."
        Verify-Exit $process $snapshot
        Pass "Synthetic $inputKind in an isolated Windows console shuts down launcher and all descendants."
    }

    # A fake supervisor deliberately never acknowledges cleanup. -Stop must fail,
    # even though it can independently terminate the owned job.
    Add-Type -Path (Join-Path $PSScriptRoot 'WindowsProcessHost.cs')
    $hash = [System.Security.Cryptography.SHA256]::Create()
    try { $id = [BitConverter]::ToString($hash.ComputeHash([Text.Encoding]::UTF8.GetBytes($projectRoot.ToLowerInvariant()))).Replace('-','') } finally { $hash.Dispose() }
    $fake = [CreditLensProcessHost]::new("Local\CreditLens-$id")
    try {
        $fakeChild = $fake.Start($env:ComSpec, '/d /c ping -t 127.0.0.1', $projectRoot)
        $result = Start-Process powershell.exe -WindowStyle Hidden -PassThru `
            -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" -Stop -ShutdownTimeoutSeconds 5' -f $launcher) `
            -RedirectStandardOutput (Join-Path $testLogs 'timeout.out') -RedirectStandardError (Join-Path $testLogs 'timeout.err')
        $null = $result.Handle
        Assert ($result.WaitForExit(15000)) 'Timeout check did not finish.'
        Assert ($result.ExitCode -eq 1) 'Unacknowledged stop incorrectly returned success.'
        Assert ((Get-Content (Join-Path $testLogs 'timeout.err') -Raw) -match 'did not acknowledge') 'Timeout error lacks acknowledgement diagnosis.'
        Assert ($fake.ActiveProcesses -eq 0) 'External stop did not empty unresponsive supervisor job.'
        Pass 'Unresponsive launcher returns a bounded, explicit failure after independently terminating its owned job.'
    } finally { $fake.KillAndWait(5000); $fake.Dispose() }

    $result = Start-Process powershell.exe -WindowStyle Hidden -PassThru `
        -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" -Stop' -f $launcher) `
        -RedirectStandardOutput (Join-Path $testLogs 'inactive.out') -RedirectStandardError (Join-Path $testLogs 'inactive.err')
    $null = $result.Handle
    Assert ($result.WaitForExit(15000) -and $result.ExitCode -eq 1) 'Inactive stop did not fail safely.'
    Pass 'Inactive -Stop returns exit 1 without touching unrelated processes.'
    Write-Host "$checks shutdown integration checks passed. Logs: $testLogs"
} finally {
    # These handles identify only processes created by this test.
    if ($activeLauncher -and -not $activeLauncher.HasExited) {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $launcher -Stop
        if (-not $activeLauncher.WaitForExit(10000)) { & "$env:SystemRoot\System32\taskkill.exe" /PID $activeLauncher.Id /T /F | Out-Null }
    }
    foreach ($sentinel in $sentinels) {
        if (-not $sentinel.HasExited) { & "$env:SystemRoot\System32\taskkill.exe" /PID $sentinel.Id /T /F | Out-Null }
    }
}
