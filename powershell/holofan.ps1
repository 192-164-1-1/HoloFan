param(
  [Parameter(Mandatory, Position = 0)] [ValidateSet('status', 'cmd', 'upload', 'delete')] [string]$Op,
  [Parameter(Position = 1, ValueFromRemainingArguments)] [string[]]$Args2 = @(),
  [string]$Name = '',
  [switch]$Replace,
  [ValidateRange(1, 10)] [int]$Tries = 3,
  [string]$HostIp = '192.168.4.1'
)
# holofan for Windows PowerShell 5.1+ (no extra modules). Control and upload; use python/holofan.py to encode.
#   .\holofan.ps1 status
#   .\holofan.ps1 cmd playNext
#   .\holofan.ps1 cmd playIndex:2 loopSingle
#   .\holofan.ps1 upload .\MYFILE.bin [-Name MYFILE.bin] [-Replace] [-Tries 3]
#   .\holofan.ps1 delete MYFILE.bin
$ErrorActionPreference = 'Stop'
$A = [Text.Encoding]::ASCII
$Codes = @{ playNext = '32'; playPrevious = '33'; playPause = '34'; playPlay = '35'; loopAll = '36'; loopSingle = '37'
            heartbeat = '38'; deleteFile = '39'; playIndex = '40'; bleOff = '43'; bleOn = '44'; powerOn = '45'; powerOff = '89' }
# '88' formats the SD card and is deliberately left out.

function Get-Frame([string]$n, [int]$i = -1) {
  if ($i -ge 0) { , $A.GetBytes("c31c$($Codes[$n])abe$($i.ToString('00'))a4a8c2e3") } else { , $A.GetBytes("c31c$($Codes[$n])abca4a8c2e3") }
}
function Read-For($s, [int]$ms) {
  $all = New-Object Collections.Generic.List[byte]; $buf = New-Object byte[] 8192; $sw = [Diagnostics.Stopwatch]::StartNew()
  while ($sw.ElapsedMilliseconds -lt $ms) { if ($s.DataAvailable) { $n = $s.Read($buf, 0, $buf.Length); if ($n -le 0) { break }; $all.AddRange([byte[]]$buf[0..($n - 1)]) } else { Start-Sleep -Milliseconds 20 } }
  $A.GetString($all.ToArray())
}
function ConvertFrom-Status([string]$t) {
  $i = $t.LastIndexOf('c30c38'); if ($i -lt 0) { return $null }
  $m = [regex]::Match($t.Substring($i), '^c30c38...(?<list>.*?)(?<cur>\d\d)H5\d(?<play>[01])a4a8c2e3'); if (-not $m.Success) { return $null }
  $files = foreach ($f in [regex]::Matches($m.Groups['list'].Value, '\d\d(?<i>\d\d)\d\d\.(?<n>.+?\.(?i:bin))')) { [pscustomobject]@{ Index = [int]$f.Groups['i'].Value; Name = $f.Groups['n'].Value } }
  [pscustomobject]@{ Files = @($files); Playing = [int]$m.Groups['cur'].Value; IsPlaying = $m.Groups['play'].Value -eq '1' }
}
function Invoke-Control([string[]]$specs) {
  $c = New-Object Net.Sockets.TcpClient; $c.Connect($HostIp, 5233); $s = $c.GetStream()
  try {
    $hb = Get-Frame 'heartbeat'; $s.Write($hb, 0, $hb.Length); $last = Read-For $s 1200
    foreach ($spec in $specs) {
      $n, $i = $spec -split ':'; if (-not $Codes.ContainsKey($n)) { throw "unknown command $n" }
      $f = if ($i) { Get-Frame $n ([int]$i) } else { Get-Frame $n }
      $s.Write($f, 0, $f.Length); Start-Sleep -Milliseconds 1500
      $s.Write($hb, 0, $hb.Length); $r = Read-For $s 1200; if ($r) { $last = $r }
    }
    # No complete status: send extra heartbeats only (never the commands again; a repeated deleteFile
    # would delete the next file). Throw rather than return an empty-looking file list.
    $st = ConvertFrom-Status $last
    for ($k = 0; -not $st -and $k -lt 3; $k++) { $s.Write($hb, 0, $hb.Length); $r = Read-For $s 1500; if ($r) { $st = ConvertFrom-Status $r } }
    if (-not $st) { throw 'no valid status from the fan (port 5233)' }
    $st
  } finally { $c.Close() }
}
# Delete one file by name, safely: index from a fresh status, one delete, wait, fresh status.
function Remove-ByName([string]$name) {
  $hit = @((Invoke-Control @()).Files | ? { $_.Name -ieq $name })
  if (-not $hit.Count) { return Invoke-Control @() }
  $null = Invoke-Control @("deleteFile:$($hit[0].Index)"); Start-Sleep -Seconds 3
  Invoke-Control @()
}
function Wait-Ack($s, [string]$prefix) {
  $buf = New-Object byte[] 128; $have = 0; $sw = [Diagnostics.Stopwatch]::StartNew()
  while ($sw.ElapsedMilliseconds -lt 5000) {
    if ($s.DataAvailable) {
      $n = $s.Read($buf, $have, 128 - $have); if ($n -le 0) { break }; $have += $n
      if ($have -ge 14) { $t = $A.GetString($buf, 0, $have); if ($t.StartsWith($prefix) -and $t.EndsWith('a4a8c2e3')) { return }; if ($have -ge 120) { $have = 0 } }
    } else { Start-Sleep -Milliseconds 5 }
  }
  throw "no '$prefix' ack within 5 s"
}
function Send-File([string]$path, [string]$name) {
  $data = [IO.File]::ReadAllBytes((Resolve-Path $path))
  $packets = [int][Math]::Ceiling($data.Length / 1440.0); $nameB = [Text.Encoding]::GetEncoding(936).GetBytes($name)
  $c = New-Object Net.Sockets.TcpClient; $c.NoDelay = $true; $c.Connect($HostIp, 5499); $s = $c.GetStream()
  try {
    $info = New-Object Collections.Generic.List[byte]
    $info.AddRange($A.GetBytes('d31d66DF')); $info.Add([byte]($nameB.Length + 0x3D))
    $sz = [BitConverter]::GetBytes([int]($packets * 1440)); [Array]::Reverse($sz); $info.AddRange([byte[]]$sz)
    $info.AddRange($nameB); $info.AddRange($A.GetBytes('a4a8c2e3'))
    $ib = $info.ToArray(); $s.Write($ib, 0, $ib.Length); Wait-Ack $s 'd30d66'
    $pkt = New-Object byte[] 1460
    [Array]::Copy($A.GetBytes('d31d88JMP'), 0, $pkt, 0, 9); [Array]::Copy($A.GetBytes('000a4a8c2e3'), 0, $pkt, 1449, 11)
    $sw = [Diagnostics.Stopwatch]::StartNew()
    for ($i = 0; $i -lt $packets; $i++) {
      $off = $i * 1440; $n = [Math]::Min(1440, $data.Length - $off)
      [Array]::Clear($pkt, 9, 1440); [Array]::Copy($data, $off, $pkt, 9, $n); $s.Write($pkt, 0, 1460)
      $k = $i + 1; if ($k -eq $packets -or ($k % 20) -eq 0) { Wait-Ack $s 'd30d88'; Write-Progress -Activity "Uploading $name" -PercentComplete (100 * $k / $packets) }
    }
    $end = $A.GetBytes('d31d88DEFa4a8c2e3'); $s.Write($end, 0, $end.Length); Start-Sleep -Milliseconds 500
    "uploaded $name ($packets packets) in {0:N1} s" -f $sw.Elapsed.TotalSeconds
  } finally { $c.Close() }
}
# The fan needs a pause between two uploads, so wait 5/10/15 s before the attempts.
# Before a retry, delete a partial file a failed attempt may have left under the same name.
function Send-FileSafe([string]$path, [string]$name) {
  if ($Replace) { $null = Remove-ByName $name }
  for ($k = 1; $k -le $Tries; $k++) {
    Start-Sleep -Seconds (5 * $k)
    try { return Send-File $path $name } catch {
      if ($k -ge $Tries) { throw }
      Write-Warning "attempt $k failed: $($_.Exception.Message)"
      try { Start-Sleep -Seconds 3; $null = Remove-ByName $name } catch {}
    }
  }
}

switch ($Op) {
  'status' { $st = Invoke-Control @(); $st.Files | Format-Table; "playing: $($st.Playing)  running: $($st.IsPlaying)" }
  'cmd'    { $st = Invoke-Control $Args2; $st.Files | Format-Table; "playing: $($st.Playing)  running: $($st.IsPlaying)" }
  'upload' { if (-not $Args2) { throw 'usage: holofan.ps1 upload FILE.bin [-Name NAME.bin] [-Replace] [-Tries 3]' }; if (-not $Name) { $Name = [IO.Path]::GetFileName($Args2[0]) }; Send-FileSafe (Resolve-Path $Args2[0]).Path $Name }
  'delete' { if (-not $Args2) { throw 'usage: holofan.ps1 delete NAME.bin' }; $st = Remove-ByName $Args2[0]; $st.Files | Format-Table; "playing: $($st.Playing)  running: $($st.IsPlaying)" }
}
