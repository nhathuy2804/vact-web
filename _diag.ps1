$ErrorActionPreference = 'Stop'
$p = Join-Path (Get-Location) 'VACT_Launcher.bat'
$env:VACT_SELF = $p
$raw = Get-Content -LiteralPath $p -Raw -Encoding UTF8
$parts = $raw -split '(?m)^###PS_START###\r?\n', 2
$block = $parts[1].Replace('[void]$form.ShowDialog()', '')
Invoke-Expression $block
$form.Show(); [System.Windows.Forms.Application]::DoEvents()

$lines = New-Object System.Collections.Generic.List[string]

function Walk($c, [string]$path) {
    $name = if ($c.Name) { $c.Name } else { $c.GetType().Name }
    $here = "$path/$name"
    if ($c -is [System.Windows.Forms.Button] -or $c -is [System.Windows.Forms.Label]) {
        $txt = $c.Text
        if ($txt) {
            $flags = [System.Windows.Forms.TextFormatFlags]::SingleLine
            $sz = [System.Windows.Forms.TextRenderer]::MeasureText($txt, $c.Font)
            $availW = $c.ClientSize.Width
            $availH = $c.ClientSize.Height
            $pad = 0
            if ($c -is [System.Windows.Forms.Button]) { $pad = 12 }
            $fit = $sz.Width -le ($availW - $pad)
            $fitH = $sz.Height -le $availH
            if (-not $fit -or -not $fitH) {
                $lines.Add(("CLIP {0} type={1} need={2}x{3} have={4}x{5} text='{6}'" -f $here, $c.GetType().Name, $sz.Width, $sz.Height, $availW, $availH, $txt.Replace("`n"," ").Replace("`r","")))
            }
        }
    }
    foreach ($k in $c.Controls) { Walk $k $here }
}
Walk $form "form"

# sibling overlap check per container
function CheckOverlaps($c, [string]$path) {
    $name = if ($c.Name) { $c.Name } else { $c.GetType().Name }
    $here = "$path/$name"
    $kids = @($c.Controls)
    for ($i = 0; $i -lt $kids.Count; $i++) {
        $a = $kids[$i]
        for ($j = $i + 1; $j -lt $kids.Count; $j++) {
            $b = $kids[$j]
            if ($a.Visible -and $b.Visible) {
                $inter = [System.Drawing.Rectangle]::Intersect($a.Bounds, $b.Bounds)
                if (-not $inter.IsEmpty) {
                    $lines.Add(("OVERLAP in {0}: {1} {2} vs {3} {4} shared={5}x{6} at {7},{8}" -f $here, (Iif($a.Name,$a.Name,$a.GetType().Name)), $a.Bounds, (Iif($b.Name,$b.Name,$b.GetType().Name)), $b.Bounds, $inter.Width, $inter.Height, $inter.X, $inter.Y))
                }
            }
        }
    }
    foreach ($k in $kids) { CheckOverlaps $k $here }
}
function Iif($v, $a, $b) { if ($v) { $a } else { $b } }
CheckOverlaps $form "form"

# controls clipped by parent
function CheckClip($c, [string]$path) {
    $name = if ($c.Name) { $c.Name } else { $c.GetType().Name }
    $here = "$path/$name"
    if ($c -ne $form -and $c.Parent) {
        $pw = $c.Parent.ClientSize.Width; $ph = $c.Parent.ClientSize.Height
        if ($c.Right -gt $pw -or $c.Bottom -gt $ph -or $c.Left -lt 0 -or $c.Top -lt 0) {
            $lines.Add(("PARENT-CLIP {0} bounds={1} parent={2}x{3}" -f $here, $c.Bounds, $pw, $ph))
        }
    }
    foreach ($k in $c.Controls) { CheckClip $k $here }
}
CheckClip $form "form"

$lines.Add(("CLIENT {0}x{1} FORM {2}x{3}" -f $form.ClientSize.Width, $form.ClientSize.Height, $form.Width, $form.Height))
if ($form.Controls | Where-Object { $_.Name -eq 'progress' }) {}
[System.IO.File]::WriteAllLines((Join-Path (Get-Location) '_diag.txt'), $lines, (New-Object System.Text.UTF8Encoding($false)))
Write-Output ("issues=" + ($lines.Count - 1))
$form.Close()
