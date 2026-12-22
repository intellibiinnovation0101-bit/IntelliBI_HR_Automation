# HRIntel release from the Dell: pre-checks, blocking tests, version, boot test, approval, publish to GitHub.
# Started by HRIntel_Deploy_Dell.bat. Same steps and banners as SalesIntel_Deploy_Dell.
param([switch]$Check, [switch]$Yes, [string]$Description = "", [string]$Branch = "claude/project-thread-hnaerm")
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "hrintel_common.ps1")
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root
$py = Join-Path $Root ".venv\Scripts\python.exe"
$relFile = Join-Path $PSScriptRoot "release.json"
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
Start-Ui ("HRIntel deployment - Dell ({0})" -f $(if ($Check) { "check only" } else { "release" })) $(if ($Check) { 2 } else { 6 }) `
    (Join-Path $PSScriptRoot ("logs\dell_{0}{1}.log" -f $stamp, $(if ($Check) { "_check" } else { "" })))
$stamped = $false
$oldRel = if (Test-Path $relFile) { [IO.File]::ReadAllText($relFile) } else { $null }

function Undo-Stamp { if ($script:stamped) { if ($null -ne $oldRel) { [IO.File]::WriteAllText($relFile, $oldRel) } else { Remove-Item $relFile -ErrorAction SilentlyContinue }; $script:stamped = $false } }

try {
    Step "Pre-checks"
    $cur = (Invoke-Git rev-parse --abbrev-ref HEAD | Select-Object -Last 1)
    if ($cur -ne $Branch) { throw "This folder is on branch '$cur', not '$Branch'." }
    Ok "branch $Branch"
    if (-not (Test-Path $py)) { throw ".venv\Scripts\python.exe is missing. Start HRIntel once with Start HRIntel.bat." }
    Invoke-Git fetch -q origin $Branch | Out-Null
    $behind = [int](Invoke-Git rev-list --count "HEAD..origin/$Branch" | Select-Object -Last 1)
    if ($behind) { throw "GitHub has $behind newer commit(s) on $Branch. Ask Claude to bring them in first." }
    Ok "up to date with GitHub"
    $changed = @(Invoke-Git status --porcelain --untracked-files=all | ForEach-Object { $_.Substring(3).Trim('"') -replace '^.* -> ', '' })
    $bad = Get-PrivateFiles $changed
    if ($bad.Count) { foreach ($f in $bad) { Fail "private file: $f" }; throw "These files must never go to GitHub. Move them to output\ (ignored by git)." }
    Ok ("{0} changed file(s), none of them private" -f $changed.Count)

    Step "Tests (blocking: the HRIntel suite + syntax check)"
    & $py -m compileall -q hrintel_app common tests | Out-Null
    if ($LASTEXITCODE) { throw "Python syntax error (python -m compileall)." }
    Ok "syntax"
    $ErrorActionPreference = "Continue"
    $t = & $py -m pytest -q -p no:cacheprovider tests 2>&1 | ForEach-Object { "$_" }
    $rc = $LASTEXITCODE; $ErrorActionPreference = "Stop"
    Add-Content $script:LogFile ($t | ForEach-Object { "           pytest: $_" }) -Encoding UTF8
    if ($rc) { $t | Select-String -Pattern "^(FAILED|ERROR)" | Select-Object -First 8 | ForEach-Object { Fail $_ }; throw "Tests failed: $($t | Select-Object -Last 1)" }
    Ok ($t | Select-Object -Last 1)
    if ($Check) { Banner ok "CHECK ONLY - TESTS PASSED, READY TO RELEASE" @("Run again without --check to release."); exit 0 }

    Step "Version"
    $today = Get-Date -Format "yyyy.MM.dd"; $n = 1
    if ($oldRel) { $o = $oldRel | ConvertFrom-Json; if ("$($o.version)" -like "$today.*") { $n = [int]("$($o.version)".Split('.')[3]) + 1 } }
    $version = "$today.$n"
    $rel = [ordered]@{ version = $version; released = (Get-Date -Format "yyyy-MM-dd HH:mm"); from = "Dell"; previous = $(if ($oldRel) { ($oldRel | ConvertFrom-Json).version } else { "" }) }
    [IO.File]::WriteAllText($relFile, ($rel | ConvertTo-Json) + "`r`n"); $stamped = $true
    Ok "HRIntel $version"

    Step "Boot test of the new version"
    $ErrorActionPreference = "Continue"
    $b = & $py -c @"
import sys, tempfile; sys.path[:0] = ['common', 'hrintel_app']
from pathlib import Path
from fastapi.testclient import TestClient
from hrintel.server import create
with tempfile.TemporaryDirectory() as d:
    with TestClient(create({}, Path(d), worker=False)) as c:
        h = c.get('/healthz').json(); p = c.get('/')
        print(h.get('version'), p.status_code)
"@ 2>&1 | ForEach-Object { "$_" }
    $ErrorActionPreference = "Stop"
    $last = "$($b | Select-Object -Last 1)"
    if ($last -ne "$version 200") { Add-Content $script:LogFile $b -Encoding UTF8; throw "HRIntel did not start cleanly: $last" }
    Ok "started on a throw-away database, version $version, start page 200"

    Step "Approval"
    $files = @(Invoke-Git status --porcelain --untracked-files=all | ForEach-Object { $_ })
    Info "Version   : HRIntel $version (before: $(if ($rel.previous) { $rel.previous } else { 'none' }))"
    Info "Branch    : $Branch on GitHub"
    Info "Files     : $($files.Count)"
    $files | Select-Object -First 25 | ForEach-Object { Info "   $_" }
    if ($files.Count -gt 25) { Info "   ... and $($files.Count - 25) more (see the log)" }
    if (-not $Yes) {
        if (-not (Confirm-YN "      Publish HRIntel $version to GitHub?")) { Undo-Stamp; Banner warn "NOT PUBLISHED (your choice)" @("Version number put back; nothing committed or pushed."); exit 0 }
        if (-not $Description) { $Description = Ask "      Short description of the change (optional, press Enter to skip)" "" }
    }
    if (-not $Description) { $Description = "Release of " + (Get-Date -Format "dd-MMM-yyyy HH:mm") }

    Step "Publish"
    Invoke-Git add -A | Out-Null
    $staged = @(Invoke-Git diff --cached --name-only)
    $bad = Get-PrivateFiles $staged
    if ($bad.Count) { Invoke-Git reset -q | Out-Null; throw "private files were about to be committed: $($bad -join ', ')" }
    Invoke-Git commit -q -m "HRIntel $version - $Description" | Out-Null
    $stamped = $false
    Ok "commit $(Invoke-Git rev-parse --short HEAD | Select-Object -Last 1)"
    $pushed = $false
    foreach ($wait in 0, 2, 4, 8, 16) {
        Start-Sleep -Seconds $wait
        try { Invoke-Git push -q -u origin $Branch | Out-Null; $pushed = $true; break } catch { Warn "push failed, trying again ($($_.Exception.Message))" }
    }
    if (-not $pushed) { throw "Could not push to GitHub. The commit is saved on this Dell; run this file again when the internet works." }
    Ok "pushed to GitHub ($Branch)"
    Banner ok "PUBLISHED  HRIntel $version" @($Description, "On the Office PC: double-click deploy\HRIntel_Deploy_OfficePC.bat and press Enter (Deploy).")
    exit 0
} catch {
    Fail $_.Exception.Message
    Undo-Stamp
    Banner fail "NOT PUBLISHED" @("$($_.Exception.Message)".Substring(0, [Math]::Min(300, "$($_.Exception.Message)".Length)))
    exit 1
}
