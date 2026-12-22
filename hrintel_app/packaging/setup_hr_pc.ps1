# ===========================================================================
#  IntelliBI HRIntel - INTERNAL URL  https://hr.intellibi.internal  (STAFF PC)
#  The same script as OperationsIntel's setup_ops_pc.ps1, for HRIntel.
#  Run via "Setup HRIntel PC (Internal URL).bat" (asks for administrator permission).
#  Built-in Windows only. Run ONCE on every office PC that should open HRIntel. Permanent - survives reboots.
#  The SalesIntel and OperationsIntel lines (crm. / ops.intellibi.internal) are never touched.
#    1. This PC trusts the "IntelliBI Internal Root CA" (intellibi_root_ca.crt next to this script; public
#       certificate only) - Edge / Chrome then show the padlock. Firefox: Settings > Privacy & Security >
#       Certificates > "Allow Firefox to automatically trust third-party root certificates" (or import the file).
#    2. This PC resolves hr.intellibi.internal to the HRIntel address of the server PC (hosts file).
#    3. Desktop shortcut "IntelliBI HRIntel" -> https://hr.intellibi.internal/
#    4. Checks HRIntel answers from this PC over https with a valid certificate.
#  Not needed if IT adds the name to the office router / DNS server instead.
#  Undo:  powershell -ExecutionPolicy Bypass -File setup_hr_pc.ps1 -Remove   (the root CA stays: the other apps use it too)
# ===========================================================================
param([string]$ServerIP = '', [switch]$Remove, [string]$HostName = 'hr.intellibi.internal', [string]$CaFile = '')
$ErrorActionPreference = 'Stop'
$DefaultIP = '192.168.1.204'
$Tag       = '# IntelliBI HRIntel'
$HostsFile = Join-Path $env:SystemRoot 'System32\drivers\etc\hosts'
$Desktop   = [Environment]::GetFolderPath('Desktop')
$Link      = Join-Path $Desktop 'IntelliBI HRIntel.url'
if (-not $CaFile) {
    $CaFile = Join-Path $PSScriptRoot 'intellibi_root_ca.crt'
    if (-not (Test-Path $CaFile)) { $CaFile = Join-Path $PSScriptRoot 'certs\intellibi_root_ca.crt' }
}

function Get-RootThumbprint([string]$path) {
    $c = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($path)
    if ($c.Subject -notlike '*IntelliBI Internal Root CA*') { throw "$path is not the IntelliBI Internal Root CA ($($c.Subject)). Nothing was changed." }
    return $c.Thumbprint
}
function Test-RootTrusted([string]$thumb) {
    return [bool](Get-ChildItem -Path Cert:\LocalMachine\Root -ErrorAction SilentlyContinue | Where-Object { $_.Thumbprint -eq $thumb })
}
function Install-Root([string]$path) { Import-Certificate -FilePath $path -CertStoreLocation Cert:\LocalMachine\Root | Out-Null }

function Write-HostsText([string]$text, [bool]$append) {
    $fi = Get-Item -LiteralPath $HostsFile -Force -ErrorAction SilentlyContinue
    if ($fi -and $fi.IsReadOnly) { $fi.IsReadOnly = $false }
    $last = ''
    for ($i = 1; $i -le 6; $i++) {
        try {
            if ($append) { [System.IO.File]::AppendAllText($HostsFile, $text, [System.Text.Encoding]::ASCII) }
            else         { [System.IO.File]::WriteAllText($HostsFile, $text, [System.Text.Encoding]::ASCII) }
            return
        } catch { $last = $_.Exception.Message; Start-Sleep -Seconds 2 }
    }
    throw ("Could not write $HostsFile ($last). Another program is blocking the hosts file - usually the " +
           "antivirus 'hosts file protection'. Allow it / pause that protection for a minute and run this again, " +
           "or add the line by hand (Notepad as administrator). Nothing else was changed.")
}

function Set-HostsEntry([string]$ip) {
    # removes any earlier line for $HostName ONLY, then (unless $ip is empty) adds "$ip  $HostName"
    $lines = @()
    if (Test-Path $HostsFile) { $lines = @(Get-Content -Path $HostsFile -Encoding ASCII) }
    $bak = "$HostsFile.intellibi-hr.bak"
    if (-not (Test-Path $bak)) { Copy-Item $HostsFile $bak -ErrorAction SilentlyContinue }
    $pattern = '^\s*[0-9a-fA-F:.]+\s+' + [regex]::Escape($HostName) + '(\s|$)'
    $kept = @($lines | Where-Object { $_ -notmatch $pattern })
    $entry = "$ip`t$HostName`t$Tag"
    if ($ip -and $kept.Count -eq $lines.Count) {
        Write-HostsText ("`r`n" + $entry + "`r`n") $true
    } elseif ($kept.Count -ne $lines.Count -or $ip) {
        if ($ip) { $kept += $entry }
        Write-HostsText ((($kept) -join "`r`n") + "`r`n") $false
    }
    ipconfig /flushdns | Out-Null
}

function Invoke-PcSetup {
    Write-Host ''
    Write-Host "=== IntelliBI HRIntel - internal URL https://$HostName (this PC) ==="
    if ($Remove) {
        Set-HostsEntry ''
        if (Test-Path $Link) { Remove-Item $Link }
        Write-Host 'Removed the HRIntel hosts line and desktop shortcut (SalesIntel and OperationsIntel unchanged).'
        return 0
    }
    if (-not $ServerIP) {
        $in = Read-Host "  HRIntel address of the server PC [$DefaultIP]"
        $ServerIP = if ($in.Trim()) { $in.Trim() } else { $DefaultIP }
    }
    if ($ServerIP -notmatch '^\d{1,3}(\.\d{1,3}){3}$') { throw "'$ServerIP' is not an IPv4 address. Nothing was changed." }

    if (-not (Test-Path $CaFile)) { throw "intellibi_root_ca.crt was not found next to this script ($CaFile). Copy it from the server's certs\ folder. Nothing was changed." }
    $thumb = Get-RootThumbprint $CaFile
    Write-Host "[1/4] Trust the IntelliBI Internal Root CA ..."
    if (Test-RootTrusted $thumb) { Write-Host '      already trusted.' } else { Install-Root $CaFile; Write-Host "      installed ($thumb)." }
    Write-Host "[2/4] $HostName -> $ServerIP (hosts file) ..."
    Set-HostsEntry $ServerIP
    Write-Host "[3/4] Desktop shortcut 'IntelliBI HRIntel' ..."
    @('[InternetShortcut]', "URL=https://$HostName/", "IconFile=https://$HostName/favicon.ico", 'IconIndex=0') |
        Set-Content -Path $Link -Encoding ASCII
    Write-Host "[4/4] Checking https://$HostName/ from this PC ..."
    try {
        $r = Invoke-WebRequest -Uri "https://$HostName/healthz" -UseBasicParsing -TimeoutSec 15
        $j = $null; try { $j = $r.Content | ConvertFrom-Json } catch {}
        if (-not $j -or [string]$j.app -ne 'HRIntel') {
            throw "it answered, but not as HRIntel (app: $([string]$j.app)) - is $ServerIP the HRIntel address?"
        }
        Write-Host ''
        Write-Host "  OK  https://$HostName/  opens from this PC with a valid certificate (HRIntel $($j.version))." -ForegroundColor Green
        Write-Host "  Use the new desktop shortcut, or type  https://$HostName  in the browser. Log in once on the new address."
    } catch {
        Write-Host ''
        Write-Host "  https://$HostName/ did not answer correctly from this PC: $($_.Exception.Message)" -ForegroundColor Yellow
        $p = Test-Connection -ComputerName $ServerIP -Count 1 -Quiet
        Write-Host "  $ServerIP reachable (ping): $p"
        Write-Host "  -> check the server PC is on, HRIntel is running, 'Setup Internal URL (Server).bat' of HRIntel was run there, and the IP is right."
    }
    return 0
}

if ($MyInvocation.InvocationName -ne '.') {
    try { exit (Invoke-PcSetup) }
    catch { Write-Host ("  " + $_.Exception.Message) -ForegroundColor Yellow; exit 1 }
}
