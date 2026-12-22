# ===========================================================================
#  IntelliBI HRIntel - INTERNAL URL  https://hr.intellibi.internal  (SERVER PC)
#  The same script as OperationsIntel's setup_internal_url.ps1, for HRIntel.
#  Run via "Setup Internal URL (Server).bat" (it asks for administrator permission). Built-in Windows only.
#  Port 80 of every address is SalesIntel's and port 443 of the PC's own address (SalesIntel) and of the
#  OperationsIntel address are theirs, so HRIntel gets its OWN office IP address on this PC (default 192.168.1.204)
#  and only ports 443 / 80 of THAT address go to HRIntel.
#
#  Before running: certs\hrintel.crt + certs\hrintel.key + certs\intellibi_root_ca.crt (made on the Dell with
#  hrintel_app\tls_tool.py make-cert). If HRIntel does not serve HTTPS yet, this script switches it on
#  (tls_tool.py enable-https) and restarts HRIntel.
#
#  What it sets up (all permanent - survives app restarts and PC reboots):
#    1. A second fixed IP address on this PC's office network adapter (SkipAsSource: this PC keeps using its own
#       address for everything it sends - Google, e-mail, SalesIntel, OperationsIntel are unaffected).
#    2. Port 443 of that address -> 127.0.0.1:8622 (HTTPS) and port 80 -> 127.0.0.1:8620 (moves to https://).
#    3. Firewall: TCP 443 + 80 on that address, ONLY from the office network (local subnet).
#    4. This PC trusts the IntelliBI Internal Root CA and resolves hr.intellibi.internal to that address.
#    5. Checks: https://hr.intellibi.internal/ is HRIntel with a valid certificate, http:// moves to https://,
#       SalesIntel and OperationsIntel still answer, and all of it again after the IP Helper service restarts.
#       If any check fails, everything this script added is removed again automatically.
#  SalesIntel's and OperationsIntel's settings (forwards, firewall rules, hosts lines) are never changed or removed.
#  Undo:  powershell -ExecutionPolicy Bypass -File setup_internal_url.ps1 -Remove
# ===========================================================================
param([switch]$Remove, [string]$HostName = 'hr.intellibi.internal', [string]$Ip = '',
      [string]$SalesHost = 'crm.intellibi.internal', [string]$OpsHost = 'ops.intellibi.internal', [switch]$NoRestartTest)
$ErrorActionPreference = 'Stop'
$Here      = $PSScriptRoot
$Root      = Split-Path (Split-Path $Here -Parent) -Parent       # the HR Automation folder
$Py        = Join-Path $Root '.venv\Scripts\python.exe'
$RuleName  = 'IntelliBI HRIntel (HTTPS 443 + HTTP 80, office network only)'
$Tag       = '# IntelliBI HRIntel'
$HostsFile = Join-Path $env:SystemRoot 'System32\drivers\etc\hosts'
New-Item -ItemType Directory -Force (Join-Path $Root 'logs') | Out-Null
$StateFile = Join-Path $Root 'logs\internal_url_state.json'
$LogFile   = Join-Path $Root 'logs\setup_internal_url.log'
$RootCa    = Join-Path $Root 'certs\intellibi_root_ca.crt'
$TaskName  = 'IntelliBI HRIntel Server'

function Log([string]$m, [string]$color = '') {
    $line = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + '  ' + $m
    try { Add-Content -Path $LogFile -Value $line -Encoding ASCII } catch {}
    if ($color) { Write-Host $m -ForegroundColor $color } else { Write-Host $m }
}

function Get-Port {
    $port = 8620
    try {
        $v = & $Py -c "import sys; sys.path[:0]=[r'$Root\common']; import config_loader as c; print((c.get('hrintel',{}) or {}).get('port',8620))" 2>$null
        if ($LASTEXITCODE -eq 0 -and "$v".Trim() -match '^\d+$') { $port = [int]"$v".Trim() }
    } catch {}
    return $port
}

function Restart-HRIntel([int]$port) {
    # the watchdog of the automatic start-up starts it again; without it, Start HRIntel.bat
    Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" | Where-Object { "$($_.CommandLine)" -like '*hrintel_app*run.py*' -and "$($_.CommandLine)" -notlike '*--demo*' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) { Start-ScheduledTask -TaskName $TaskName }
    else { Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', "`"`"$(Join-Path $Root 'Start HRIntel.bat')`" --no-browser`"" -WorkingDirectory $Root -WindowStyle Minimized | Out-Null }
    for ($i = 0; $i -lt 40; $i++) {
        Start-Sleep -Seconds 3
        $h = Get-Health "http://127.0.0.1:$port/healthz"
        if ((Test-IsHR $h) -and $h.tls -and $h.tls.enabled) { return $h }
    }
    return (Get-Health "http://127.0.0.1:$port/healthz")
}

function Write-HostsText([string]$text, [bool]$append) {
    # written with .NET and retried (SalesIntel 25-Nov-2026: an antivirus hosts-file guard can hold the file open)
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
           "antivirus 'hosts file protection'. Allow it / pause that protection for a minute and run this again.")
}

function Set-HostsEntry([string]$ip) {
    # removes any earlier line for $HostName ONLY, then (unless $ip is empty) adds "$ip  $HostName"; every other line
    # (SalesIntel's and OperationsIntel's lines included) is kept exactly as it is
    $lines = @()
    if (Test-Path $HostsFile) { $lines = @(Get-Content -Path $HostsFile -Encoding ASCII) }
    $bak = "$HostsFile.intellibi-hr.bak"
    if (-not (Test-Path $bak)) { Copy-Item $HostsFile $bak -ErrorAction SilentlyContinue }
    $pattern = '^\s*[0-9a-fA-F:.]+\s+' + [regex]::Escape($HostName) + '(\s|$)'
    $kept = @($lines | Where-Object { $_ -notmatch $pattern })
    $entry = "$ip`t$HostName`t$Tag"
    if ($ip -and $kept.Count -eq $lines.Count) {
        Write-HostsText ("`r`n" + $entry + "`r`n") $true          # no earlier line: only APPEND
    } elseif ($kept.Count -ne $lines.Count -or $ip) {
        if ($ip) { $kept += $entry }
        Write-HostsText ((($kept) -join "`r`n") + "`r`n") $false
    }
    ipconfig /flushdns | Out-Null
}

function Get-Health([string]$url) {
    # -> @{ok; app; version; tls; error}. An https URL is checked with full certificate validation (Windows store).
    try {
        $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 10
        $j = $null
        try { $j = $r.Content | ConvertFrom-Json } catch {}
        $app = ''; $ver = ''; $tls = $null
        if ($j) { $app = [string]$j.app; $ver = [string]$j.version; $tls = $j.tls }
        return @{ ok = $true; app = $app; version = $ver; tls = $tls; error = '' }
    } catch {
        return @{ ok = $false; app = ''; version = ''; tls = $null; error = $_.Exception.Message }
    }
}

function Get-RedirectTarget([string]$url) {
    # the Location of a 3xx answer (redirects not followed), '' when there is none
    try {
        $rq = [System.Net.HttpWebRequest]::Create($url)
        $rq.AllowAutoRedirect = $false; $rq.Timeout = 10000; $rq.Method = 'GET'
        $rs = $rq.GetResponse()
        $loc = [string]$rs.Headers['Location']; $code = [int]$rs.StatusCode; $rs.Close()
        if ($code -ge 300 -and $code -lt 400) { return $loc }
        return ''
    } catch [System.Net.WebException] {
        if ($_.Exception.Response) {
            $rs = $_.Exception.Response; $code = [int]$rs.StatusCode; $loc = [string]$rs.Headers['Location']; $rs.Close()
            if ($code -ge 300 -and $code -lt 400) { return $loc }
        }
        return ''
    }
}

function Test-IsHR($h)    { return ($h.ok -and $h.app -eq 'HRIntel') }
function Test-IsOps($h)   { return ($h.ok -and $h.app -like '*OperationsIntel*') }
function Test-IsSales($h) { return ($h.ok -and -not ($h.app -like '*OperationsIntel*') -and $h.app -ne 'HRIntel') }

function Get-ProxyLines { return @(netsh interface portproxy show v4tov4) }

function Test-ProxyEntry([string]$address, [int]$port) {
    $rx = '^\s*' + [regex]::Escape($address) + '\s+' + $port + '\s'
    return [bool](@(Get-ProxyLines) -match $rx)
}

function Get-RootThumbprint([string]$path) {
    $c = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($path)
    return $c.Thumbprint
}

function Test-RootTrusted([string]$thumb) {
    return [bool](Get-ChildItem -Path Cert:\LocalMachine\Root -ErrorAction SilentlyContinue | Where-Object { $_.Thumbprint -eq $thumb })
}

function Install-Root([string]$path) {
    Import-Certificate -FilePath $path -CertStoreLocation Cert:\LocalMachine\Root | Out-Null
}

function Get-OfficeAdapter {
    # the adapter with the default route (the office network), its primary IPv4 address and prefix length
    $route = Get-NetRoute -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue |
             Sort-Object -Property RouteMetric, InterfaceMetric | Select-Object -First 1
    if (-not $route) { throw 'No office network found (no default route). Connect this PC to the office network. Nothing was changed.' }
    $addr = Get-NetIPAddress -InterfaceIndex $route.InterfaceIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
            Where-Object { $_.IPAddress -notlike '169.254.*' -and -not $_.SkipAsSource } | Select-Object -First 1
    if (-not $addr) { throw 'The office network adapter has no IPv4 address. Nothing was changed.' }
    $ifc = Get-NetIPInterface -InterfaceIndex $route.InterfaceIndex -AddressFamily IPv4
    return @{ Index = [int]$route.InterfaceIndex; Alias = [string]$addr.InterfaceAlias; Ip = [string]$addr.IPAddress;
              Prefix = [int]$addr.PrefixLength; Dhcp = [string]$ifc.Dhcp }
}

function ConvertTo-UInt32([string]$ip) {
    $b = ([System.Net.IPAddress]::Parse($ip)).GetAddressBytes()
    return ([uint32]$b[0] -shl 24) + ([uint32]$b[1] -shl 16) + ([uint32]$b[2] -shl 8) + [uint32]$b[3]
}

function Test-SameSubnet([string]$a, [string]$b, [int]$prefix) {
    $mask = if ($prefix -le 0) { [uint32]0 } else { [uint32]([uint64]4294967295 -shl (32 - $prefix) -band 4294967295) }
    return (((ConvertTo-UInt32 $a) -band $mask) -eq ((ConvertTo-UInt32 $b) -band $mask))
}

function Get-Listeners([int]$port) {
    return @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}

function Save-State($s) { $s | ConvertTo-Json | Set-Content -Path $StateFile -Encoding ASCII }

function Read-State {
    if (Test-Path $StateFile) { try { return (Get-Content $StateFile -Raw | ConvertFrom-Json) } catch {} }
    return $null
}

function Undo-HR([string]$ip, [int]$ifIndex, [bool]$ipAdded) {
    # removes ONLY what this script adds; SalesIntel's and OperationsIntel's forwards / rules / hosts lines are never
    # touched. The IntelliBI Internal Root CA stays trusted (both of them use the same root).
    if ($ip -and $ip -ne '0.0.0.0') {
        netsh interface portproxy delete v4tov4 listenport=443 listenaddress=$ip | Out-Null
        netsh interface portproxy delete v4tov4 listenport=80 listenaddress=$ip | Out-Null
    }
    netsh advfirewall firewall delete rule name="$RuleName" | Out-Null
    Set-HostsEntry ''
    if ($ipAdded -and $ip) {
        Remove-NetIPAddress -IPAddress $ip -InterfaceIndex $ifIndex -Confirm:$false -ErrorAction SilentlyContinue
    }
}

function Test-All([bool]$salesWasUp, [bool]$salesProxy0, [bool]$opsWasUp) {
    $p = @()
    $o = Get-Health "https://$HostName/healthz"
    if (-not (Test-IsHR $o)) {
        $what = if ($o.ok) { "answered by '" + $o.app + "' (not HRIntel)" } else { $o.error }
        $p += "https://$HostName/ -> $what"
    }
    $loc = Get-RedirectTarget "http://$HostName/"
    if ($loc -notlike "https://$HostName/*") {
        $p += "http://$HostName/ does not move to https://$HostName/ (got '" + $loc + "')"
    }
    if ($salesWasUp) {
        $s = Get-Health "http://$SalesHost/health"
        if (-not (Test-IsSales $s)) { $p += "http://$SalesHost/ (SalesIntel) -> $(if ($s.ok) { $s.app } else { $s.error })" }
    }
    if ($salesProxy0 -and -not (Test-ProxyEntry '0.0.0.0' 80)) { $p += "SalesIntel's 0.0.0.0:80 forward is missing" }
    if ($opsWasUp) {
        $q = Get-Health "https://$OpsHost/health"
        if (-not (Test-IsOps $q)) { $p += "https://$OpsHost/ (OperationsIntel) -> $(if ($q.ok) { $q.app } else { $q.error })" }
    }
    return $p
}

function Invoke-Setup {
    $Port = Get-Port
    Log ''
    Log "=== IntelliBI HRIntel - internal URL https://$HostName (server PC) ==="

    if ($Remove) {
        $st = Read-State
        if (-not $st) { Log 'Nothing to remove (no logs\\internal_url_state.json).'; return 0 }
        Undo-HR ([string]$st.ip) ([int]$st.ifIndex) ([bool]$st.ipAdded)
        Remove-Item $StateFile -ErrorAction SilentlyContinue
        Log ("Removed: the 443 / 80 forwards on $($st.ip), the firewall rule, the hosts line" +
             $(if ($st.ipAdded) { " and the address $($st.ip)" } else { '' }) + '. SalesIntel, OperationsIntel and port ' + $Port + ' are unchanged.')
        return 0
    }

    # --- 1) HRIntel answers and serves HTTPS; SalesIntel and OperationsIntel today -------------------------------
    Log "[1/8] Checking HRIntel (127.0.0.1:$Port), SalesIntel ($SalesHost) and OperationsIntel ($OpsHost) ..."
    $hr0 = Get-Health "http://127.0.0.1:$Port/healthz"
    if (-not (Test-IsHR $hr0)) {
        throw "HRIntel does not answer on http://127.0.0.1:$Port/healthz ($($hr0.error)$($hr0.app)). Start it and run this again. Nothing was changed."
    }
    if (-not (Test-Path (Join-Path $Root 'certs\hrintel.crt')) -or -not (Test-Path (Join-Path $Root 'certs\hrintel.key')) -or -not (Test-Path $RootCa)) {
        throw "certs\hrintel.crt, certs\hrintel.key and certs\intellibi_root_ca.crt are needed in $Root (get them with: .venv\Scripts\python.exe hrintel_app\tls_tool.py fetch-cert ..., see deploy\README.md). Nothing was changed."
    }
    if (-not ($hr0.tls -and $hr0.tls.enabled -and $hr0.tls.redirect_http)) {
        Log '      HRIntel does not serve HTTPS yet: switching it on (tls_tool.py enable-https) and restarting HRIntel ...'
        & $Py (Join-Path $Root 'hrintel_app\tls_tool.py') enable-https --host $HostName | ForEach-Object { Log "      $_" }
        if ($LASTEXITCODE) { throw 'HTTPS could not be switched on (see the line above). Nothing else was changed.' }
        $hr0 = Restart-HRIntel $Port
        if (-not ((Test-IsHR $hr0) -and $hr0.tls -and $hr0.tls.enabled)) { throw "HRIntel did not come back with HTTPS on. See logs\hrintel.log. Run  python hrintel_app\tls_tool.py enable-https --off  to undo." }
    }
    if ($hr0.tls.warning) { throw "HRIntel's certificate is missing or expires soon ($($hr0.tls.cert_expires)). Make a new one on the Dell. Nothing was changed." }
    $HttpsPort = [int]$hr0.tls.https_port
    $sales0 = Get-Health "http://$SalesHost/health"
    $salesWasUp = Test-IsSales $sales0
    $salesProxy0 = Test-ProxyEntry '0.0.0.0' 80
    $ops0 = Get-Health "https://$OpsHost/health"
    $opsWasUp = Test-IsOps $ops0
    Log ("      HRIntel " + $hr0.version + " OK (HTTPS on " + $HttpsPort + ", certificate until " + $hr0.tls.cert_expires + ").  SalesIntel: " +
         $(if ($salesWasUp) { 'OK ' + $sales0.version } else { 'not answering' }) + ".  OperationsIntel: " +
         $(if ($opsWasUp) { 'OK ' + $ops0.version } else { 'not answering' }) + ".")
    $l443 = @(Get-Listeners 443 | Where-Object { $_.LocalAddress -in @('0.0.0.0', '::') })
    if ($l443.Count -gt 0) {
        throw ("Port 443 is already used on every address of this PC (process id " + (($l443 | ForEach-Object { $_.OwningProcess }) -join ', ') +
               "; 4 = IIS / Windows web service). Nothing was changed - send this message to the IT contact.")
    }

    # --- 2) the office adapter ------------------------------------------------------------------------------------
    Log '[2/8] Office network adapter ...'
    $ad = Get-OfficeAdapter
    Log "      $($ad.Alias): $($ad.Ip)/$($ad.Prefix), DHCP $($ad.Dhcp)"
    if ($ad.Dhcp -ne 'Disabled') {
        throw ("The adapter '$($ad.Alias)' gets its address from DHCP. A second fixed address needs a fixed (static) " +
               "address on the adapter. Set $($ad.Ip) as a static address first (or reserve it in the router and set it " +
               "static), then run this again. Nothing was changed.")
    }

    # --- 3) the HRIntel address ------------------------------------------------------------------------------------
    if (-not $Ip) {
        $p = $ad.Ip.Split('.'); $def = "$($p[0]).$($p[1]).$($p[2]).204"
        $in = Read-Host "  HRIntel office IP address (a free fixed address, outside the router's DHCP range) [$def]"
        $Ip = if ($in.Trim()) { $in.Trim() } else { $def }
    }
    if ($Ip -notmatch '^\d{1,3}(\.\d{1,3}){3}$') { throw "'$Ip' is not an IPv4 address. Nothing was changed." }
    if ($Ip -eq $ad.Ip) { throw "$Ip is this PC's own SalesIntel address. Choose another free address. Nothing was changed." }
    if (-not (Test-SameSubnet $Ip $ad.Ip $ad.Prefix)) {
        throw "$Ip is not in the office network $($ad.Ip)/$($ad.Prefix). Nothing was changed."
    }
    $theirs = @(Get-ProxyLines | Where-Object { $_ -match ('^\s*' + [regex]::Escape($Ip) + '\s+(443|80)\s+127\.0\.0\.1\s+(\d+)') -and [int]$Matches[2] -notin @($Port, $HttpsPort) })
    if ($theirs.Count) { throw "$Ip already forwards to another app ($($theirs -join '; ')) - it is SalesIntel's or OperationsIntel's address. Choose another. Nothing was changed." }
    Log "[3/8] Address $Ip ..."
    $have = Get-NetIPAddress -IPAddress $Ip -ErrorAction SilentlyContinue
    $ipAdded = $false
    if ($have) {
        Log "      $Ip is already on this PC - kept."
    } else {
        if (Test-Connection -ComputerName $Ip -Count 2 -Quiet) {
            throw "$Ip answers on the network - another device uses it. Choose a free address. Nothing was changed."
        }
        New-NetIPAddress -InterfaceIndex $ad.Index -IPAddress $Ip -PrefixLength $ad.Prefix -SkipAsSource $true | Out-Null
        $ipAdded = $true
        $ok = $false
        for ($i = 0; $i -lt 15; $i++) {
            $st = (Get-NetIPAddress -IPAddress $Ip -ErrorAction SilentlyContinue).AddressState
            if ($st -eq 'Preferred') { $ok = $true; break }
            if ($st -eq 'Duplicate') { break }
            Start-Sleep -Seconds 1
        }
        if (-not $ok) {
            Remove-NetIPAddress -IPAddress $Ip -InterfaceIndex $ad.Index -Confirm:$false -ErrorAction SilentlyContinue
            throw "Windows could not use $Ip (state: $st - another device has it?). Removed again. Nothing else was changed."
        }
        Log "      added to $($ad.Alias) (this PC keeps sending from $($ad.Ip))."
    }
    Save-State @{ ip = $Ip; ifIndex = $ad.Index; ipAdded = $ipAdded; port = $Port; httpsPort = $HttpsPort; host = $HostName;
                  at = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') }

    try {
        # --- 4) IP Helper + forwards --------------------------------------------------------------------------------
        Log "[4/8] Forward $Ip`:443 -> 127.0.0.1:$HttpsPort (HTTPS) and $Ip`:80 -> 127.0.0.1:$Port (moves to https) ..."
        Set-Service -Name iphlpsvc -StartupType Automatic
        if ((Get-Service iphlpsvc).Status -ne 'Running') { Start-Service iphlpsvc }
        netsh interface portproxy delete v4tov4 listenport=443 listenaddress=$Ip | Out-Null
        netsh interface portproxy delete v4tov4 listenport=80 listenaddress=$Ip | Out-Null
        netsh interface portproxy add v4tov4 listenport=443 listenaddress=$Ip connectport=$HttpsPort connectaddress=127.0.0.1 | Out-Null
        netsh interface portproxy add v4tov4 listenport=80 listenaddress=$Ip connectport=$Port connectaddress=127.0.0.1 | Out-Null

        # --- 5) firewall --------------------------------------------------------------------------------------------
        Log "[5/8] Firewall: TCP 443 + 80 on $Ip from the office network (local subnet) only ..."
        netsh advfirewall firewall delete rule name="$RuleName" | Out-Null
        netsh advfirewall firewall add rule name="$RuleName" dir=in action=allow protocol=TCP localip=$Ip "localport=443,80" remoteip=localsubnet profile=any | Out-Null

        # --- 6) trust the root ------------------------------------------------------------------------------------
        Log '[6/8] This PC trusts the IntelliBI Internal Root CA ...'
        $thumb = Get-RootThumbprint $RootCa
        if (Test-RootTrusted $thumb) { Log '      already trusted.' } else { Install-Root $RootCa; Log "      installed ($thumb)." }

        # --- 7) hosts -----------------------------------------------------------------------------------------------
        Log "[7/8] hosts: $HostName -> $Ip on this PC ..."
        Set-HostsEntry $Ip

        # --- 8) checks (and the restart test) -----------------------------------------------------------------------
        Log '[8/8] Checking https://, http:// -> https://, SalesIntel and OperationsIntel ...'
        $problems = @(Test-All $salesWasUp $salesProxy0 $opsWasUp)
        if (-not $problems.Count -and -not $NoRestartTest) {
            Log '      Restarting the IP Helper service once (as after a reboot; SalesIntel and OperationsIntel pause for ~3 seconds) ...'
            Restart-Service iphlpsvc -Force
            Start-Sleep -Seconds 3
            $problems = @(Test-All $salesWasUp $salesProxy0 $opsWasUp)
        }
        if ($problems.Count) { throw ('CHECK FAILED: ' + ($problems -join ' | ')) }
    } catch {
        $why = $_.Exception.Message
        Log "  $why" 'Yellow'
        Log '  Undoing everything this script added ...' 'Yellow'
        Undo-HR $Ip $ad.Index $ipAdded
        Remove-Item $StateFile -ErrorAction SilentlyContinue
        if ((Get-Service iphlpsvc).Status -eq 'Running') { Restart-Service iphlpsvc -Force } else { Start-Service iphlpsvc }
        Start-Sleep -Seconds 3
        $s1 = Get-Health "http://$SalesHost/health"
        Log ("  SalesIntel after the undo: " + $(if (Test-IsSales $s1) { 'OK ' + $s1.version } else { 'NOT answering - ' + $s1.error })) $(if (Test-IsSales $s1) { 'Green' } else { 'Red' })
        $o1 = Get-Health "https://$OpsHost/health"
        if ($opsWasUp) { Log ("  OperationsIntel after the undo: " + $(if (Test-IsOps $o1) { 'OK ' + $o1.version } else { 'NOT answering - ' + $o1.error })) $(if (Test-IsOps $o1) { 'Green' } else { 'Red' }) }
        Log '  Nothing of HRIntel''s internal URL is left. Send logs\setup_internal_url.log to Claude.' 'Yellow'
        return 1
    }

    $hr = Get-Health "https://$HostName/healthz"
    Log ''
    Log "  OK  https://$HostName/  -> HRIntel $($hr.version) (valid certificate; http:// moves to https://)" 'Green'
    if ($salesWasUp) { Log "  OK  http://$SalesHost/  -> SalesIntel (unchanged)" 'Green' }
    if ($opsWasUp) { Log "  OK  https://$OpsHost/  -> OperationsIntel (unchanged)" 'Green' }
    Log "  On every office PC that should open HRIntel run once:  'Setup HRIntel PC (Internal URL).bat'"
    Log "  (copy it with setup_hr_pc.ps1 AND certs\intellibi_root_ca.crt; address $Ip)."
    Log "  On this PC, http://localhost:$Port/ keeps working."
    Log '  Router: keep this address out of the DHCP range (or reserve it), like the SalesIntel and OperationsIntel addresses.'
    return 0
}

if ($MyInvocation.InvocationName -ne '.') {
    try { exit (Invoke-Setup) }
    catch { Log ("  " + $_.Exception.Message) 'Yellow'; exit 1 }
}
