param([string]$Exe = 'C:\Program Files\5DDisplayer\5DDisplayer\5DDisplayer.exe', [string]$OutDir = $env:TEMP, [int[]]$Profiles = @(5, 4, 6, 1))
# Optional developer check: encodes a test image with the vendor's 5DDisplayer (loaded as a library, nothing is
# executed as a program) and writes the raw BGR input plus the vendor output, so holofan.py can be compared:
#   powershell -File verify_against_5ddisplayer.ps1  then  python ../python/verify.py <OutDir>
Add-Type -AssemblyName System.Drawing
$asm = [Reflection.Assembly]::LoadFrom($Exe)
$bt = $asm.GetType('F20AD.Utils.Bin'); $F = [Reflection.BindingFlags]'Public,NonPublic,Instance,Static'
foreach ($p in $Profiles) {
  $bin = [Activator]::CreateInstance($bt, [object[]]@([int]$p))
  $rotate = [bool]$bt.GetField('isRotate', $F).GetValue($bin)
  $rows = [int]$bt.GetField('row_num', $F).GetValue($bin)
  if ($rotate) { $W = 1000; $H = 1000 } else { $W = $rows * 3; $H = $rows }
  $bmp = New-Object Drawing.Bitmap $W, $H, ([Drawing.Imaging.PixelFormat]::Format24bppRgb)
  $g = [Drawing.Graphics]::FromImage($bmp)
  $lg = New-Object Drawing.Drawing2D.LinearGradientBrush (New-Object Drawing.Point 0, 0), (New-Object Drawing.Point $W, $H), ([Drawing.Color]::Red), ([Drawing.Color]::Blue)
  $g.FillRectangle($lg, 0, 0, $W, $H)
  $rnd = New-Object Random 1
  for ($i = 0; $i -lt 300; $i++) { $b = New-Object Drawing.SolidBrush ([Drawing.Color]::FromArgb($rnd.Next(256), $rnd.Next(256), $rnd.Next(256))); $g.FillEllipse($b, $rnd.Next($W), $rnd.Next($H), $rnd.Next(10, 120), $rnd.Next(10, 120)); $b.Dispose() }
  $g.Dispose()
  $bd = $bmp.LockBits((New-Object Drawing.Rectangle 0, 0, $W, $H), 'ReadOnly', $bmp.PixelFormat)
  $raw = New-Object byte[] ($W * $H * 3)
  for ($y = 0; $y -lt $H; $y++) { [Runtime.InteropServices.Marshal]::Copy([IntPtr]($bd.Scan0.ToInt64() + $y * $bd.Stride), $raw, $y * $W * 3, $W * 3) }
  $bmp.UnlockBits($bd)
  [IO.File]::WriteAllBytes((Join-Path $OutDir "verify_p${p}_${W}x${H}.bgr"), $raw)
  $a = New-Object object[] 4; $a[0] = [Drawing.Bitmap]$bmp.psobject.BaseObject; $a[1] = [int]($W / 2); $a[2] = [int]($W / 2); $a[3] = [int]$W
  $out = [byte[]]$bt.GetMethod('bitmapToBin', $F).Invoke($bin, $a)
  [IO.File]::WriteAllBytes((Join-Path $OutDir "verify_p${p}_${W}x${H}.vendor"), $out)
  "profile $p rotate=$rotate ${W}x${H} -> $($out.Length) bytes"
}
