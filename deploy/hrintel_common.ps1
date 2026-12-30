# Shared by the Dell and Office PC deployment: numbered steps, OK / FAILED lines, the final banner and a log file.
# Same look as SalesIntel's deployment tools. Never prints secrets.
$script:StepN = 0
$script:StepTotal = 0
$script:LogFile = $null
$script:T0 = Get-Date

function Start-Ui([string]$Title, [int]$Total, [string]$Log) {
    $script:StepTotal = $Total; $script:StepN = 0; $script:T0 = Get-Date; $script:LogFile = $Log
    New-Item -ItemType Directory -Force (Split-Path $Log -Parent) | Out-Null
    Write-Line ("=" * 78)
    Write-Line "  $Title" Cyan
    Write-Line ("  {0:dd-MMM-yyyy HH:mm:ss}   log: {1}" -f (Get-Date), $Log) DarkGray
    Write-Line ("=" * 78)
}
function Write-Line([string]$s = "", [string]$Color = "") {
    if ($Color) { Write-Host $s -ForegroundColor $Color } else { Write-Host $s }
    if ($script:LogFile) { Add-Content -Path $script:LogFile -Value ("{0:HH:mm:ss} {1}" -f (Get-Date), $s) -Encoding UTF8 }
}
$script:StepTimes = @(); $script:StepCur = $null
function Close-Step { if ($script:StepCur) { $script:StepTimes += ,@($script:StepCur[0], ((Get-Date) - $script:StepCur[1]).TotalSeconds); $script:StepCur = $null } }
function Step([string]$t) { Close-Step; $script:StepCur = @($t, (Get-Date)); $script:StepN++; Write-Line ""; Write-Line "[$($script:StepN)/$($script:StepTotal)] $t" Cyan }
function Ok([string]$s) { Write-Line "      OK  $s" Green }
function Info([string]$s) { Write-Line "      $s" }
function Warn([string]$s) { Write-Line "      !   $s" Yellow }
function Fail([string]$s) { Write-Line "      FAILED  $s" Red }
function Banner([string]$Kind, [string]$Title, [string[]]$Lines = @()) {
    $c = @{ ok = "Green"; fail = "Red"; warn = "Yellow" }[$Kind]
    Write-Line ""; Write-Line ("=" * 78) $c; Write-Line "  $Title" $c
    foreach ($x in $Lines) { Write-Line "  $x" $c }
    Close-Step
    $slow = @($script:StepTimes | Where-Object { $_[1] -ge 5 } | ForEach-Object { "{0} {1}:{2:00}" -f (($_[0] -split " \(")[0]), [int][Math]::Floor($_[1] / 60), [int]($_[1] % 60) })
    if ($slow.Count) { Write-Line ("  Time per step: " + ($slow -join " | ")) DarkGray }
    Write-Line ("  ({0} s - log: {1})" -f [int]((Get-Date) - $script:T0).TotalSeconds, $script:LogFile) DarkGray
    Write-Line ("=" * 78) $c
}
function Ask([string]$Prompt, [string]$Default = "") {
    if (-not [Environment]::UserInteractive) { return $Default }
    $v = Read-Host $Prompt
    if ([string]::IsNullOrWhiteSpace($v)) { return $Default } else { return $v.Trim() }
}
function Confirm-YN([string]$Prompt) { return (Ask "$Prompt [Y/N]" "n") -match '^(y|yes)$' }

# git.exe with its output in the log; throws when git fails
function Invoke-Git {
    $ErrorActionPreference = "Continue"   # git writes progress to stderr
    $out = & git @args 2>&1 | ForEach-Object { "$_" }
    $rc = $LASTEXITCODE
    if ($script:LogFile -and $out) { Add-Content -Path $script:LogFile -Value ($out | ForEach-Object { "           git: $_" }) -Encoding UTF8 }
    if ($rc) { throw "git $($args -join ' ') failed: $(($out | Select-Object -Last 2) -join ' ')" }
    return $out
}

# files that must never reach GitHub (salaries, employee data, databases, keys)
$script:PrivatePattern = '^(output|data|credentials|temp|logs|certs)/|config/config\.local\.yaml$|\.(xlsx|xls|xlsm|csv|pdf|db|sqlite|sqlite3|key|pem|env|pfx|p12|crt|cer)$'
$script:PrivateAllowed = @("credentials/sql_server.example.json", "credentials/README.md")
function Get-PrivateFiles([string[]]$Files) {
    return @($Files | Where-Object { $_ -and ($_ -match $script:PrivatePattern) -and ($script:PrivateAllowed -notcontains $_) })
}
