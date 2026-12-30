# fasttest.ps1 - one shared, safe and quick way to run a project's test suite from the deployment tools.
# Added 30-Dec-2026 (same file in HRIntel and Identity; SalesIntel / OperationsIntel use fasttest.py with the same rules):
#   1. PARALLEL: with pytest-xdist the suite runs on several CPU cores (about 3x faster). Nothing else changes.
#   2. SAFE: a test that fails in the parallel run is run again on its own. The release is blocked only if it
#      fails there too, so a test that only needs a quiet machine can never block a good release.
#   3. SKIP WHEN UNCHANGED: when every file is byte-for-byte what already passed today, the tests are not
#      repeated (typical case: you answered N at the approval and run the tool again). -Retest forces a run.
# Never prints or stores secrets: only the SHA-256 of the files is kept in the state file.

function Write-FastInfo([string]$m) {
    if (Get-Command Info -ErrorAction SilentlyContinue) { Info $m } else { Write-Host "      $m" }
}

function Get-CodeFingerprint([string]$Repo, [string]$Extra = "") {
    $skipParts = @("_to_delete", "_backups", "logs", "cache", "output", "temp", "releases", "dist", "build", "__pycache__", ".venv", ".git", "node_modules", ".pytest_cache")
    $skipNames = @("release.json", "deploy_state.json", "latest.json")
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    $files = @(& git -C $Repo -c core.quotepath=off ls-files -c -o --exclude-standard 2>$null)
    $rc = $LASTEXITCODE; $ErrorActionPreference = $old
    $sha = [Security.Cryptography.SHA256]::Create()
    $sb = New-Object Text.StringBuilder
    [void]$sb.Append(("{0:yyyy-MM-dd}|{1}|" -f (Get-Date), $Extra))
    if ($rc -ne 0 -or $files.Count -eq 0) { [void]$sb.Append([Guid]::NewGuid().ToString()); $files = @() }   # git unavailable: never claim "unchanged"
    foreach ($rel in ($files | Sort-Object)) {
        $parts = $rel -split '[\\/]'
        if ($skipNames -contains $parts[-1]) { continue }
        if ($parts.Count -gt 1 -and (@($parts[0..($parts.Count - 2)] | Where-Object { $skipParts -contains $_ }).Count)) { continue }
        $path = Join-Path $Repo $rel
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { continue }              # deleted but still in the index
        try {
            $fi = Get-Item -LiteralPath $path
            if ($fi.Length -gt 20MB) { [void]$sb.Append("$rel|$($fi.Length)|$($fi.LastWriteTimeUtc.Ticks);"); continue }
            $hash = [BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($path))).Replace("-", "")
            [void]$sb.Append("$rel|$hash;")
        } catch { [void]$sb.Append("$rel|?;") }
    }
    return [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($sb.ToString()))).Replace("-", "")
}

function Invoke-PytestLines([string]$Py, [string[]]$PyArgs, [string]$WorkDir) {
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    Push-Location $WorkDir
    try { $out = @(& $Py @PyArgs 2>&1 | ForEach-Object { "$_" }); $rc = $LASTEXITCODE } finally { Pop-Location; $ErrorActionPreference = $old }
    if ($script:LogFile) { Add-Content -Path $script:LogFile -Value ($out | ForEach-Object { "           pytest: $_" }) -Encoding UTF8 }
    return [pscustomobject]@{ Rc = $rc; Out = $out }
}

function Get-PytestSummary([string[]]$Out) {
    $hit = @($Out | Where-Object { $_ -match '\d+ (passed|failed|error|skipped)' })
    $s = if ($hit.Count) { $hit[-1] } elseif ($Out.Count) { $Out[-1] } else { "?" }
    return ($s.Trim("= ")).Substring(0, [Math]::Min(140, $s.Trim("= ").Length))
}

# -> object with Rc (0 = passed), Summary, Output. BaseArgs is the full serial command after python (e.g. -m pytest -q ... tests).
function Invoke-FastPytest([string]$Py, [string[]]$BaseArgs, [string]$Repo, [string]$WorkDir, [string]$StateFile,
                           [switch]$Retest, [switch]$Serial, [string]$Extra = "", [string[]]$Paths = @()) {
    $fp = Get-CodeFingerprint $Repo $Extra
    $state = $null
    if (Test-Path $StateFile) { try { $state = Get-Content $StateFile -Raw | ConvertFrom-Json } catch { $state = $null } }
    if (-not $Retest -and $state -and $state.fp -eq $fp) {
        Write-FastInfo "Same files as the run that passed at $($state.at) today ($($state.summary)) - tests not repeated. (-Retest runs them again.)"
        return [pscustomobject]@{ Rc = 0; Summary = "$($state.summary)  [not repeated: nothing changed]"; Output = @() }
    }
    $w = [Math]::Min(4, [Environment]::ProcessorCount)
    if ($env:INTELLIBI_TEST_WORKERS -match '^\d+$' -and [int]$env:INTELLIBI_TEST_WORKERS -gt 0) { $w = [int]$env:INTELLIBI_TEST_WORKERS }
    $par = (-not $Serial) -and $w -gt 1
    if ($par) {
        $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
        & $Py -c "import xdist" 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-FastInfo "Installing pytest-xdist for the parallel test run (one time) ..."
            & $Py -m pip install -q --disable-pip-version-check pytest-xdist 2>&1 | Out-Null
            & $Py -c "import xdist" 2>$null | Out-Null
            if ($LASTEXITCODE -ne 0) { $par = $false }
        }
        $ErrorActionPreference = $old
    }
    $cmd = @($BaseArgs) + @("-rfE")
    if ($par) { $cmd += @("-n", "$w"); Write-FastInfo "Running the tests on $w CPU cores in parallel ..." }
    else { Write-FastInfo "Running the tests (one at a time) ..." }
    $r = Invoke-PytestLines $Py $cmd $WorkDir
    $out = $r.Out; $rc = $r.Rc; $summary = Get-PytestSummary $out
    if ($rc -ne 0 -and $par) {
        $ids = @()
        foreach ($line in $out) { if ($line -match '^(?:FAILED|ERROR) (.+?)(?: - .*)?$' -and ($ids -notcontains $Matches[1])) { $ids += $Matches[1] } }
        if ($ids.Count -gt 0 -and $ids.Count -le 80) {
            Write-FastInfo "$($ids.Count) test(s) failed in the parallel run - running them again on their own to be sure ..."
            $alone = @($BaseArgs | Where-Object { $Paths -notcontains $_ })     # the failed test ids replace the folder argument (e.g. tests)
            $r2 = Invoke-PytestLines $Py ($alone + @("-rfE") + $ids) $WorkDir
            if ($r2.Rc -eq 0) { $summary = "$summary; the $($ids.Count) that failed passed again on their own"; $rc = 0 }
            else { $out = $r2.Out; $rc = $r2.Rc; $summary = Get-PytestSummary $out }
        } else {
            Write-FastInfo "The parallel run did not finish cleanly - running the whole suite one at a time ..."
            $r3 = Invoke-PytestLines $Py @($BaseArgs) $WorkDir
            $out = $r3.Out; $rc = $r3.Rc; $summary = Get-PytestSummary $out
        }
    }
    if ($rc -eq 0) {
        New-Item -ItemType Directory -Force (Split-Path $StateFile -Parent) | Out-Null
        ([pscustomobject]@{ fp = $fp; at = (Get-Date -Format "HH:mm"); summary = $summary } | ConvertTo-Json) | Set-Content -Path $StateFile -Encoding ASCII
    }
    return [pscustomobject]@{ Rc = $rc; Summary = $summary; Output = $out }
}
