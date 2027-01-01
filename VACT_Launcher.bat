@echo off
set "VACT_SELF=%~f0"
start "" conhost.exe --headless powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "$c=(Get-Content -LiteralPath $env:VACT_SELF -Raw -Encoding UTF8) -split '(?m)^###PS_START###\r?\n',2; Invoke-Expression $c[1]"
exit /b
###PS_START###
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.IO.Compression.FileSystem

# --- DPI / net chu: khong de Windows phong to anh da render (nguyen nhan chu mo) ---
if (-not ('VactDpi' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class VactDpi {
    [DllImport("user32.dll")]
    public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")]
    public static extern bool SetProcessDpiAwarenessContext(IntPtr dpiContext);
    [DllImport("shcore.dll")]
    public static extern int SetProcessDpiAwareness(int value);
}
'@
}
$dpiOk = $false
# 1) PER_MONITOR_AWARE_V2 (Windows 10 1703+)
try { $dpiOk = [VactDpi]::SetProcessDpiAwarenessContext([IntPtr](-4)) } catch { $dpiOk = $false }
if (-not $dpiOk) {
    # 2) PROCESS_PER_MONITOR_DPI_AWARE (Windows 8.1+)
    try { $dpiOk = ([VactDpi]::SetProcessDpiAwareness(2) -eq 0) } catch { $dpiOk = $false }
}
if (-not $dpiOk) {
    # 3) System DPI Aware (du phong)
    try { [VactDpi]::SetProcessDPIAware() | Out-Null } catch {}
}

# Ve chu bang GDI (TextRenderer) thay vi GDI+ (DrawString): chu sac hon.
[System.Windows.Forms.Application]::SetCompatibleTextRenderingDefault($false)
[System.Windows.Forms.Application]::EnableVisualStyles()
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$RepoZipUrl = "https://github.com/nhathuy2804/vact-web/archive/refs/heads/main.zip"
$RcloneFallbackUrl = "https://github.com/rclone/rclone/releases/download/v1.76.0/rclone-v1.76.0-windows-amd64.zip"

function Get-RcloneDownloadUrl {
    try {
        $wcApi = New-Object System.Net.WebClient
        $wcApi.Headers.Add("User-Agent", "VACT-Launcher/1.0")
        $json = $wcApi.DownloadString("https://api.github.com/repos/rclone/rclone/releases/latest") | ConvertFrom-Json
        $asset = $json.assets | Where-Object { $_.name -like "*windows-amd64.zip" } | Select-Object -First 1
        if ($asset -and $asset.browser_download_url) { return $asset.browser_download_url }
    } catch {}
    return $RcloneFallbackUrl
}

$SelfPath = $env:VACT_SELF
$SelfDir  = Split-Path -Parent $SelfPath

function Test-LayoutRoot($dir) {
    $hasWeb = Test-Path (Join-Path $dir "vact-web\app.py")
    $hasPy  = $null -ne (Get-ChildItem -Path (Join-Path $dir "python") -Filter "python.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1)
    return ($hasWeb -and $hasPy)
}

if (Test-LayoutRoot $SelfDir) {
    $AppRoot = $SelfDir
} else {
    $AppRoot = Join-Path $SelfDir "VACT-Portable"
}

$WebDir     = Join-Path $AppRoot "vact-web"
$PyRoot     = Join-Path $AppRoot "python"
$RcloneDir  = Join-Path $AppRoot "rclone"
$RcloneExe  = Join-Path $RcloneDir "rclone.exe"
$RcloneConf = Join-Path $RcloneDir "rclone.conf"
$OAuthClientFile = Join-Path $RcloneDir "oauth_client.json"
$EnvFile    = Join-Path $WebDir ".env"
$DbFile     = Join-Path $WebDir "vact.db"
$LogFile    = Join-Path $AppRoot "vact_server.log"

$script:ServerProc = $null
$script:OAuthProc  = $null
$script:OAuthMode  = $null
$script:IsBusy     = $false
$script:CancelRequested = $false
$script:RepoDownload = $null
$script:RcloneDownload = $null
$StorageModeFile   = Join-Path $AppRoot "storage_mode.txt"
$CloudFolderName   = "VACT-Data"   # Thu muc chua vact.db tren moi remote Cloud
$script:StorageMode = "dropbox"   # local | dropbox | onedrive | gdrive

function Get-StorageProfiles {
    return @(
        [pscustomobject]@{ Key='local';    Label='Lưu local (không đồng bộ Cloud)'; RemoteType='';         RemoteName='';          NeedsClientId=$false; Complex=$false; Default=$false }
        [pscustomobject]@{ Key='dropbox';  Label='Cloud: Dropbox (mặc định, dễ dàng, có thể đăng nhập bằng Google)'; RemoteType='dropbox'; RemoteName='vactcloud'; NeedsClientId=$false; Complex=$false; Default=$true }
        [pscustomobject]@{ Key='onedrive'; Label='Cloud: OneDrive (Microsoft)';     RemoteType='onedrive'; RemoteName='vactcloud'; NeedsClientId=$false; Complex=$false; Default=$false }
        [pscustomobject]@{ Key='gdrive';   Label='Cloud: Google Drive (phức tạp, KHÔNG khuyến khích - cần tự tạo Client ID)'; RemoteType='drive'; RemoteName='gdrive'; NeedsClientId=$true; Complex=$true; Default=$false }
    )
}

function Get-StorageProfile([string]$Key) {
    $p = Get-StorageProfiles | Where-Object { $_.Key -eq $Key } | Select-Object -First 1
    if ($p) { return $p }
    return (Get-StorageProfiles | Where-Object { $_.Default } | Select-Object -First 1)
}

function Load-StorageMode {
    if (Test-Path $StorageModeFile) {
        $v = (Get-Content -LiteralPath $StorageModeFile -Raw -Encoding UTF8 -ErrorAction SilentlyContinue).Trim()
        if ($v -in @('local','dropbox','onedrive','gdrive')) { return $v }
    }
    return 'dropbox'
}

function Save-StorageMode([string]$Mode) {
    try {
        New-Item -ItemType Directory -Path $AppRoot -Force | Out-Null
        [System.IO.File]::WriteAllText($StorageModeFile, $Mode, (New-Object System.Text.UTF8Encoding($false)))
    } catch {}
}

$script:StorageMode = Load-StorageMode

function Get-PythonExe {
    $preferred = Join-Path $PyRoot "python-3.14.10-embed-amd64\python.exe"
    if (Test-Path $preferred) { return $preferred }
    $found = Get-ChildItem -Path $PyRoot -Filter "python.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { return $found.FullName }
    return $null
}

function Get-RcloneRemoteName([string]$Mode) {
    if (-not $Mode) { $Mode = $script:StorageMode }
    $p = Get-StorageProfile $Mode
    if ($p.RemoteName) { return [string]$p.RemoteName }
    return 'vactcloud'
}

function Get-StorageLabel([string]$Mode) {
    if (-not $Mode) { $Mode = $script:StorageMode }
    switch ($Mode) {
        'local'    { return 'Local (không Cloud)' }
        'dropbox'  { return 'Dropbox' }
        'onedrive' { return 'OneDrive' }
        'gdrive'   { return 'Google Drive' }
        default    { return $Mode }
    }
}

function Get-CloudRemotePath([string]$FileName) {
    $remote = Get-RcloneRemoteName $script:StorageMode
    return ("{0}:{1}/{2}" -f $remote, $CloudFolderName, $FileName)
}

function Get-ConfigRemoteType([string]$Remote) {
    if (-not (Test-Path $RcloneConf)) { return "" }
    $txt = Get-Content -LiteralPath $RcloneConf -Raw -Encoding UTF8 -ErrorAction SilentlyContinue
    if (-not $txt) { return "" }
    $txt = $txt.TrimStart([char[]]@([char]0xFEFF))
    $pattern = '(?ms)^\[' + [regex]::Escape($Remote) + '\]\s*\r?\n(.*?)(?=^\[|\z)'
    $match = [regex]::Match($txt, $pattern)
    if (-not $match.Success) { return "" }
    $tm = [regex]::Match($match.Groups[1].Value, '(?m)^\s*type\s*=\s*(\S+)')
    if ($tm.Success) { return $tm.Groups[1].Value.Trim().ToLowerInvariant() }
    return ""
}

function Test-DriveReady {
    if ($script:StorageMode -eq 'local') { return $false }
    if (-not (Test-Path $RcloneExe) -or -not (Test-Path $RcloneConf)) { return $false }
    $profile = Get-StorageProfile $script:StorageMode
    $type = Get-ConfigRemoteType ([string]$profile.RemoteName)
    return ($type -eq ([string]$profile.RemoteType).ToLowerInvariant())
}

function Get-PrimaryLanIp {
    try {
        $sock = New-Object System.Net.Sockets.Socket([System.Net.Sockets.AddressFamily]::InterNetwork, [System.Net.Sockets.SocketType]::Dgram, [System.Net.Sockets.ProtocolType]::Udp)
        try {
            $sock.Connect((New-Object System.Net.IPEndPoint([System.Net.IPAddress]::Parse('8.8.8.8'), 65530)))
            $ip = ([System.Net.IPEndPoint]$sock.LocalEndPoint).Address.ToString()
            if ($ip -and $ip -notlike '127.*' -and $ip -notlike '169.254.*') { return $ip }
        } finally {
            $sock.Dispose()
        }
    } catch {}
    return $null
}

function Get-LanUrls {
    $urls = @("http://127.0.0.1:8000")
    $primary = Get-PrimaryLanIp
    if ($primary) {
        $urls += "http://${primary}:8000"
        return $urls
    }
    try {
        $ips = [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
            Where-Object {
                $_.OperationalStatus -eq 'Up' -and
                $_.NetworkInterfaceType -ne 'Loopback' -and
                $_.Description -notmatch 'Virtual|VMware|VirtualBox|Hyper-V|WSL|TAP-|VPN|Tailscale|ZeroTier'
            } |
            ForEach-Object { $_.GetIPProperties().UnicastAddresses } |
            Where-Object { $_.Address.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetwork } |
            ForEach-Object { $_.Address.ToString() } |
            Where-Object { $_ -notlike '169.254.*' } |
            Select-Object -Unique
        foreach ($s in $ips) { $urls += "http://${s}:8000" }
    } catch {}
    return $urls
}

# --- UI helpers (bo goc, the trang, nut phang co hieu ung hover) ---
function New-RoundedPath([System.Drawing.RectangleF]$Rect, [float]$Radius) {
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $d = $Radius * 2
    $path.AddArc($Rect.X, $Rect.Y, $d, $d, 180, 90)
    $path.AddArc($Rect.Right - $d, $Rect.Y, $d, $d, 270, 90)
    $path.AddArc($Rect.Right - $d, $Rect.Bottom - $d, $d, $d, 0, 90)
    $path.AddArc($Rect.X, $Rect.Bottom - $d, $d, $d, 90, 90)
    $path.CloseFigure()
    return $path
}

function Set-RoundedRegion($Control, [int]$Radius) {
    if ($Control.Width -le 0 -or $Control.Height -le 0) { return }
    $rect = New-Object System.Drawing.RectangleF(0, 0, [float]$Control.Width, [float]$Control.Height)
    $path = New-RoundedPath $rect ([float]$Radius)
    $Control.Region = New-Object System.Drawing.Region($path)
    $path.Dispose()
}

function New-Card([int]$X, [int]$Y, [int]$W, [int]$H) {
    $card = New-Object System.Windows.Forms.Panel
    $card.Location = New-Object System.Drawing.Point($X, $Y)
    $card.Size = New-Object System.Drawing.Size($W, $H)
    $card.BackColor = [System.Drawing.Color]::White
    $card.Add_Paint({
        param($s, $e)
        $e.Graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $rect = New-Object System.Drawing.RectangleF(0.5, 0.5, [float]($s.Width - 1), [float]($s.Height - 1))
        $path = New-RoundedPath $rect ([float]10)
        $pen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(217, 227, 219), 1)
        $e.Graphics.DrawPath($pen, $path)
        $pen.Dispose()
        $path.Dispose()
    })
    Set-RoundedRegion $card 10
    return $card
}

function Add-CardTitle($Card, [string]$Text) {
    $lbl = New-Object System.Windows.Forms.Label
    $lbl.Text = $Text
    $lbl.Font = New-Object System.Drawing.Font($uiFontName, 9.5, [System.Drawing.FontStyle]::Bold)
    $lbl.ForeColor = [System.Drawing.Color]::FromArgb(15, 23, 42)
    $lbl.Location = New-Object System.Drawing.Point(18, 13)
    $lbl.Size = New-Object System.Drawing.Size(($Card.Width - 36), 24)
    $Card.Controls.Add($lbl)
    return $lbl
}

function Set-FlatButton($Button, $Back, $Fore, $Hover, $Pressed, [int]$Radius = 8) {
    $Button.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
    $Button.FlatAppearance.BorderSize = 0
    $Button.BackColor = $Back
    $Button.ForeColor = $Fore
    $Button.Cursor = [System.Windows.Forms.Cursors]::Hand
    $Button.Tag = @{ Normal = $Back; Hover = $Hover; Pressed = $Pressed }
    $Button.Add_MouseEnter({ param($s, $e) if ($s.Enabled) { $s.BackColor = [System.Drawing.Color]$s.Tag.Hover } })
    $Button.Add_MouseLeave({ param($s, $e) $s.BackColor = [System.Drawing.Color]$s.Tag.Normal })
    $Button.Add_MouseDown({ param($s, $e) if ($s.Enabled) { $s.BackColor = [System.Drawing.Color]$s.Tag.Pressed } })
    $Button.Add_MouseUp({ param($s, $e) if ($s.Enabled) { $s.BackColor = [System.Drawing.Color]$s.Tag.Normal } })
    Set-RoundedRegion $Button $Radius
}

# --- UI Setup ---
$form = New-Object System.Windows.Forms.Form
$form.Text = "V-ACT Portable Launcher"
# Keo dan nhe chieu cao form de moi dong co khoang tho deu va xuong hang gon
$form.ClientSize = New-Object System.Drawing.Size(656, 738)
$form.StartPosition = "CenterScreen"
$form.FormBorderStyle = "FixedSingle"
$form.MaximizeBox = $false
$form.BackColor = [System.Drawing.Color]::FromArgb(243, 247, 243)

$uiFontName = "Segoe UI"
$form.Font = New-Object System.Drawing.Font($uiFontName, 9)
try {
    $formIco = Join-Path $WebDir "static\favicon.ico"
    if (-not (Test-Path $formIco)) { $formIco = Join-Path $SelfDir "static\favicon.ico" }
    if (Test-Path $formIco) { $form.Icon = New-Object System.Drawing.Icon($formIco) }
} catch {}

# Header gradient (keo dan nhe, tach khoang cach ro rang, duong dan dai tu xuong hang)
$header = New-Object System.Windows.Forms.Panel
$header.Location = New-Object System.Drawing.Point(20, 14)
$header.Size = New-Object System.Drawing.Size(616, 98)
$header.BackColor = [System.Drawing.Color]::FromArgb(40, 118, 75)
$header.Add_Paint({
    param($s, $e)
    $e.Graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $e.Graphics.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::ClearTypeGridFit
    $rect = New-Object System.Drawing.Rectangle(0, 0, $s.Width, $s.Height)
    $brush = New-Object System.Drawing.Drawing2D.LinearGradientBrush($rect, [System.Drawing.Color]::FromArgb(40, 118, 75), [System.Drawing.Color]::FromArgb(57, 134, 90), 0)
    $e.Graphics.FillRectangle($brush, $rect)
    $brush.Dispose()

    $glow = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(30, 255, 255, 255))
    $e.Graphics.FillEllipse($glow, ($s.Width - 130), -70, 190, 190)
    $e.Graphics.FillEllipse($glow, ($s.Width - 78), 42, 130, 130)
    $glow.Dispose()

    $titleFont = New-Object System.Drawing.Font($uiFontName, 17.5, [System.Drawing.FontStyle]::Bold)
    $subFont   = New-Object System.Drawing.Font($uiFontName, 9)
    $pathFont  = New-Object System.Drawing.Font($uiFontName, 8)
    $badgeFont = New-Object System.Drawing.Font($uiFontName, 7.5, [System.Drawing.FontStyle]::Bold)
    $white     = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::White)
    $soft      = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(226, 238, 229))
    $faint     = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(219, 234, 254))
    $flagSingle = [System.Windows.Forms.TextFormatFlags]::SingleLine -bor [System.Windows.Forms.TextFormatFlags]::NoPrefix
    $flagWrap   = [System.Windows.Forms.TextFormatFlags]::WordBreak -bor [System.Windows.Forms.TextFormatFlags]::NoPrefix

    [System.Windows.Forms.TextRenderer]::DrawText($e.Graphics, "V-ACT Web", $titleFont, (New-Object System.Drawing.Point(22, 8)), $white.Color, $flagSingle)
    [System.Windows.Forms.TextRenderer]::DrawText($e.Graphics, "Máy chủ web & đồng bộ dữ liệu Cloud", $subFont, (New-Object System.Drawing.Point(24, 42)), $soft.Color, $flagSingle)
    $pathRect = New-Object System.Drawing.Rectangle(24, 62, 480, 32)
    [System.Windows.Forms.TextRenderer]::DrawText($e.Graphics, "Thư mục cài đặt: $AppRoot", $pathFont, $pathRect, $faint.Color, $flagWrap)

    # Badge "PORTABLE"
    $badgeRectF = New-Object System.Drawing.RectangleF(($s.Width - 104), 14, 82, 24)
    $badgePath = New-RoundedPath $badgeRectF ([float]12)
    $badgeFill = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(38, 255, 255, 255))
    $e.Graphics.FillPath($badgeFill, $badgePath)
    $badgeRect = New-Object System.Drawing.Rectangle(($s.Width - 104), 14, 82, 24)
    $flagCenter = $flagSingle -bor [System.Windows.Forms.TextFormatFlags]::HorizontalCenter -bor [System.Windows.Forms.TextFormatFlags]::VerticalCenter
    [System.Windows.Forms.TextRenderer]::DrawText($e.Graphics, "PORTABLE", $badgeFont, $badgeRect, $white.Color, $flagCenter)

    $badgeFill.Dispose(); $badgePath.Dispose()
    $faint.Dispose(); $soft.Dispose(); $white.Dispose(); $badgeFont.Dispose()
    $pathFont.Dispose(); $subFont.Dispose(); $titleFont.Dispose()
})
Set-RoundedRegion $header 14
$form.Controls.Add($header)

# Status Card (can deu 3 hang trang thai)
$grpStatus = New-Card 20 122 616 122
$form.Controls.Add($grpStatus)
$null = Add-CardTitle $grpStatus "Trạng thái hệ thống"

function New-StatusRow($Card, [int]$Top, [string]$Name) {
    $dot = New-Object System.Windows.Forms.Label
    $dot.Text = "●"
    $dot.Font = New-Object System.Drawing.Font($uiFontName, 10)
    $dot.ForeColor = [System.Drawing.Color]::FromArgb(148, 163, 184)
    $dot.Location = New-Object System.Drawing.Point(18, ($Top - 1))
    $dot.Size = New-Object System.Drawing.Size(24, 22)
    $Card.Controls.Add($dot)

    $lblName = New-Object System.Windows.Forms.Label
    $lblName.Text = $Name
    $lblName.ForeColor = [System.Drawing.Color]::FromArgb(100, 116, 139)
    $lblName.Location = New-Object System.Drawing.Point(44, $Top)
    $lblName.Size = New-Object System.Drawing.Size(136, 22)
    $Card.Controls.Add($lblName)

    $lblValue = New-Object System.Windows.Forms.Label
    $lblValue.Text = "Đang kiểm tra..."
    $lblValue.Font = New-Object System.Drawing.Font($uiFontName, 9, [System.Drawing.FontStyle]::Bold)
    $lblValue.ForeColor = [System.Drawing.Color]::FromArgb(71, 85, 105)
    $lblValue.Location = New-Object System.Drawing.Point(184, $Top)
    $lblValue.Size = New-Object System.Drawing.Size(414, 22)
    $Card.Controls.Add($lblValue)

    return [pscustomobject]@{ Dot = $dot; Value = $lblValue }
}

$rowEnv   = New-StatusRow $grpStatus 42 "Môi trường"
$rowDrive = New-StatusRow $grpStatus 67 "Nơi lưu dữ liệu"
$rowPass  = New-StatusRow $grpStatus 92 "Mật khẩu Web"
$lblEnvStat   = $rowEnv.Value
$lblDriveStat = $rowDrive.Value
$lblPassStat  = $rowPass.Value

# Setup Card (dong mo ta dai tu xuong hang, cac nut canh deu)
$grpSetup = New-Card 20 254 616 248
$form.Controls.Add($grpSetup)
$null = Add-CardTitle $grpSetup "Thiết lập lần đầu"

$lblStore = New-Object System.Windows.Forms.Label
$lblStore.Text = "Nơi lưu dữ liệu"
$lblStore.ForeColor = [System.Drawing.Color]::FromArgb(27, 48, 34)
$lblStore.Font = New-Object System.Drawing.Font($uiFontName, 9, [System.Drawing.FontStyle]::Bold)
$lblStore.Location = New-Object System.Drawing.Point(18, 40)
$lblStore.Size = New-Object System.Drawing.Size(220, 20)
$grpSetup.Controls.Add($lblStore)

$lblStoreHint = New-Object System.Windows.Forms.Label
$lblStoreHint.Text = "Bấm chọn nơi lưu dữ liệu trước khi đăng nhập Cloud"
$lblStoreHint.ForeColor = [System.Drawing.Color]::FromArgb(100, 116, 139)
$lblStoreHint.Font = New-Object System.Drawing.Font($uiFontName, 8.25)
$lblStoreHint.Location = New-Object System.Drawing.Point(18, 60)
$lblStoreHint.Size = New-Object System.Drawing.Size(580, 20)
$grpSetup.Controls.Add($lblStoreHint)

$lblStoreNote = New-Object System.Windows.Forms.Label
$lblStoreNote.Text = "Local: lưu vact.db trên máy này, không đồng bộ Cloud."
$lblStoreNote.ForeColor = [System.Drawing.Color]::FromArgb(82, 100, 90)
$lblStoreNote.Font = New-Object System.Drawing.Font($uiFontName, 8.25)
$lblStoreNote.Location = New-Object System.Drawing.Point(18, 122)
$lblStoreNote.Size = New-Object System.Drawing.Size(580, 28)
$grpSetup.Controls.Add($lblStoreNote)
$script:StoreNoteLabel = $lblStoreNote

function Set-StorageChipStyle($Button, [bool]$Selected) {
    if ($Selected) {
        $Button.FlatAppearance.BorderSize = 0
        $Button.BackColor = [System.Drawing.Color]::FromArgb(40, 118, 75)
        $Button.ForeColor = [System.Drawing.Color]::White
        $Button.Tag = @{ Normal = [System.Drawing.Color]::FromArgb(40, 118, 75); Hover = [System.Drawing.Color]::FromArgb(31, 95, 60); Pressed = [System.Drawing.Color]::FromArgb(23, 75, 47) }
    } else {
        $Button.FlatAppearance.BorderSize = 1
        $Button.FlatAppearance.BorderColor = [System.Drawing.Color]::FromArgb(201, 223, 207)
        $Button.BackColor = [System.Drawing.Color]::FromArgb(237, 245, 239)
        $Button.ForeColor = [System.Drawing.Color]::FromArgb(23, 75, 47)
        $Button.Tag = @{ Normal = [System.Drawing.Color]::FromArgb(237, 245, 239); Hover = [System.Drawing.Color]::FromArgb(226, 238, 229); Pressed = [System.Drawing.Color]::FromArgb(201, 223, 207) }
    }
}

function Set-StorageSelection([string]$Mode) {
    foreach ($sb in $script:StoreButtons) {
        Set-StorageChipStyle $sb.Button ($sb.Mode -eq $Mode)
    }
    if ($script:StoreNoteLabel) {
        $script:StoreNoteLabel.Text = switch ($Mode) {
            'local'    { "Local: lưu vact.db trên máy này, không đồng bộ Cloud." }
            'dropbox'  { "Dropbox: đồng bộ qua tài khoản Dropbox (khuyến nghị). Cần đăng nhập ở bước 2." }
            'onedrive' { "OneDrive: đồng bộ qua tài khoản Microsoft. Cần đăng nhập ở bước 2." }
            'gdrive'   { "Google Drive: cấu hình phức tạp hơn. Cần đăng nhập ở bước 2." }
            default    { "" }
        }
    }
}

$script:StoreButtons = @()
$storeDefs = @(
    @{ Mode = 'local';    Text = 'Local';        Tip = 'Lưu vact.db trên máy này, không đồng bộ Cloud.' },
    @{ Mode = 'dropbox';  Text = 'Dropbox';      Tip = 'Đồng bộ qua tài khoản Dropbox (khuyến nghị). Cần đăng nhập ở bước 2.' },
    @{ Mode = 'onedrive'; Text = 'OneDrive';     Tip = 'Đồng bộ qua tài khoản Microsoft OneDrive. Cần đăng nhập ở bước 2.' },
    @{ Mode = 'gdrive';   Text = 'Google Drive'; Tip = 'Đồng bộ qua Google Drive. Cấu hình phức tạp hơn, cần đăng nhập ở bước 2.' }
)
$tipStore = New-Object System.Windows.Forms.ToolTip
$chipW = 136
$chipGap = 12
$chipIndex = 0
foreach ($def in $storeDefs) {
    $chip = New-Object System.Windows.Forms.Button
    $chip.Text = $def.Text
    $chip.AccessibleName = $def.Mode
    $chip.Location = New-Object System.Drawing.Point((18 + $chipIndex * ($chipW + $chipGap)), 84)
    $chip.Size = New-Object System.Drawing.Size($chipW, 34)
    $chip.Font = New-Object System.Drawing.Font($uiFontName, 9, [System.Drawing.FontStyle]::Bold)
    Set-FlatButton $chip ([System.Drawing.Color]::White) ([System.Drawing.Color]::FromArgb(23, 75, 47)) ([System.Drawing.Color]::FromArgb(226, 238, 229)) ([System.Drawing.Color]::FromArgb(201, 223, 207)) 8
    $tipStore.SetToolTip($chip, $def.Tip)
    $chip.Add_Click({
        param($s, $e)
        $m = [string]$s.AccessibleName
        if (-not $m -or $m -eq $script:StorageMode) { return }
        $script:StorageMode = $m
        Set-StorageSelection $m
        Save-StorageMode $m
        $lblStatus.Text = "Đã chọn nơi lưu: $(Get-StorageLabel $m)"
        Refresh-UI
    })
    $script:StoreButtons += [pscustomobject]@{ Mode = $def.Mode; Button = $chip }
    $grpSetup.Controls.Add($chip)
    $chipIndex++
}
Set-StorageSelection $script:StorageMode

$btnInstall = New-Object System.Windows.Forms.Button
$btnInstall.Text = "1. Tải Python, Web & Rclone"
$btnInstall.Location = New-Object System.Drawing.Point(18, 154)
$btnInstall.Size = New-Object System.Drawing.Size(271, 36)
$btnInstall.Font = New-Object System.Drawing.Font($uiFontName, 9, [System.Drawing.FontStyle]::Bold)
Set-FlatButton $btnInstall ([System.Drawing.Color]::FromArgb(237, 245, 239)) ([System.Drawing.Color]::FromArgb(23, 75, 47)) ([System.Drawing.Color]::FromArgb(226, 238, 229)) ([System.Drawing.Color]::FromArgb(201, 223, 207))
$grpSetup.Controls.Add($btnInstall)

$btnDrive = New-Object System.Windows.Forms.Button
$btnDrive.Text = "2. Đăng nhập Cloud"
$btnDrive.Location = New-Object System.Drawing.Point(301, 154)
$btnDrive.Size = New-Object System.Drawing.Size(297, 36)
$btnDrive.Font = New-Object System.Drawing.Font($uiFontName, 9, [System.Drawing.FontStyle]::Bold)
Set-FlatButton $btnDrive ([System.Drawing.Color]::FromArgb(237, 245, 239)) ([System.Drawing.Color]::FromArgb(23, 75, 47)) ([System.Drawing.Color]::FromArgb(226, 238, 229)) ([System.Drawing.Color]::FromArgb(201, 223, 207))
$grpSetup.Controls.Add($btnDrive)

$btnPass = New-Object System.Windows.Forms.Button
$btnPass.Text = "3. Đặt mật khẩu Web (.env)"
$btnPass.Location = New-Object System.Drawing.Point(18, 198)
$btnPass.Size = New-Object System.Drawing.Size(580, 38)
$btnPass.Font = New-Object System.Drawing.Font($uiFontName, 9, [System.Drawing.FontStyle]::Bold)
Set-FlatButton $btnPass ([System.Drawing.Color]::FromArgb(245, 248, 245)) ([System.Drawing.Color]::FromArgb(51, 65, 85)) ([System.Drawing.Color]::FromArgb(217, 227, 219)) ([System.Drawing.Color]::FromArgb(189, 207, 193))
$grpSetup.Controls.Add($btnPass)

# Run Card (can thang cot LOCAL / LAN va ghi chu ben phai)
$grpRun = New-Card 20 512 616 172
$form.Controls.Add($grpRun)
$lblRunTitle = Add-CardTitle $grpRun "Điều khiển Web & đồng bộ dữ liệu"

$btnStart = New-Object System.Windows.Forms.Button
$btnStart.Text = "Bật Web"
$btnStart.Location = New-Object System.Drawing.Point(18, 42)
$btnStart.Size = New-Object System.Drawing.Size(236, 36)
$btnStart.Font = New-Object System.Drawing.Font($uiFontName, 10, [System.Drawing.FontStyle]::Bold)
Set-FlatButton $btnStart ([System.Drawing.Color]::FromArgb(40, 118, 75)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::FromArgb(31, 95, 60)) ([System.Drawing.Color]::FromArgb(23, 75, 47))
$grpRun.Controls.Add($btnStart)

$btnStop = New-Object System.Windows.Forms.Button
$btnStop.Text = "Tắt Web"
$btnStop.Location = New-Object System.Drawing.Point(262, 42)
$btnStop.Size = New-Object System.Drawing.Size(227, 36)
$btnStop.Font = New-Object System.Drawing.Font($uiFontName, 9, [System.Drawing.FontStyle]::Bold)
Set-FlatButton $btnStop ([System.Drawing.Color]::FromArgb(239, 68, 68)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::FromArgb(220, 38, 38)) ([System.Drawing.Color]::FromArgb(185, 28, 28))
$btnStop.Enabled = $false
$grpRun.Controls.Add($btnStop)

$btnOpenBrowser = New-Object System.Windows.Forms.Button
$btnOpenBrowser.Text = "Mở Web"
$btnOpenBrowser.Location = New-Object System.Drawing.Point(497, 42)
$btnOpenBrowser.Size = New-Object System.Drawing.Size(93, 36)
$btnOpenBrowser.Font = New-Object System.Drawing.Font($uiFontName, 9, [System.Drawing.FontStyle]::Bold)
Set-FlatButton $btnOpenBrowser ([System.Drawing.Color]::FromArgb(245, 248, 245)) ([System.Drawing.Color]::FromArgb(51, 65, 85)) ([System.Drawing.Color]::FromArgb(217, 227, 219)) ([System.Drawing.Color]::FromArgb(189, 207, 193))
$btnOpenBrowser.Enabled = $false
$grpRun.Controls.Add($btnOpenBrowser)

# Cot 1: Badge (X=18, W=58)
# Cot 2: URL TextBox (X=88, W=222)
# Cot 3: Ghi chu canh thang hang doc (X=320, W=270)
$tagLocal = New-Object System.Windows.Forms.Label
$tagLocal.Text = "LOCAL"
$tagLocal.Font = New-Object System.Drawing.Font($uiFontName, 7.5, [System.Drawing.FontStyle]::Bold)
$tagLocal.ForeColor = [System.Drawing.Color]::FromArgb(23, 75, 47)
$tagLocal.BackColor = [System.Drawing.Color]::FromArgb(237, 245, 239)
$tagLocal.TextAlign = "MiddleCenter"
$tagLocal.Location = New-Object System.Drawing.Point(18, 88)
$tagLocal.Size = New-Object System.Drawing.Size(58, 20)
Set-RoundedRegion $tagLocal 10
$grpRun.Controls.Add($tagLocal)

$txtLocalUrl = New-Object System.Windows.Forms.TextBox
$txtLocalUrl.ReadOnly = $true
$txtLocalUrl.BorderStyle = "None"
$txtLocalUrl.Text = "http://127.0.0.1:8000"
$txtLocalUrl.Location = New-Object System.Drawing.Point(88, 88)
$txtLocalUrl.Size = New-Object System.Drawing.Size(222, 20)
$txtLocalUrl.Font = New-Object System.Drawing.Font($uiFontName, 8.5, [System.Drawing.FontStyle]::Bold)
$txtLocalUrl.BackColor = [System.Drawing.Color]::White
$txtLocalUrl.ForeColor = [System.Drawing.Color]::FromArgb(148, 163, 184)
$grpRun.Controls.Add($txtLocalUrl)

$lblLocalNote = New-Object System.Windows.Forms.Label
$lblLocalNote.Text = "Chỉ mở trên máy này"
$lblLocalNote.ForeColor = [System.Drawing.Color]::FromArgb(100, 116, 139)
$lblLocalNote.Font = New-Object System.Drawing.Font($uiFontName, 8)
$lblLocalNote.TextAlign = "MiddleLeft"
$lblLocalNote.Location = New-Object System.Drawing.Point(320, 88)
$lblLocalNote.Size = New-Object System.Drawing.Size(270, 20)
$grpRun.Controls.Add($lblLocalNote)

$tagLan = New-Object System.Windows.Forms.Label
$tagLan.Text = "LAN"
$tagLan.Font = New-Object System.Drawing.Font($uiFontName, 7.5, [System.Drawing.FontStyle]::Bold)
$tagLan.ForeColor = [System.Drawing.Color]::FromArgb(23, 75, 47)
$tagLan.BackColor = [System.Drawing.Color]::FromArgb(237, 245, 239)
$tagLan.TextAlign = "MiddleCenter"
$tagLan.Location = New-Object System.Drawing.Point(18, 114)
$tagLan.Size = New-Object System.Drawing.Size(58, 20)
Set-RoundedRegion $tagLan 10
$grpRun.Controls.Add($tagLan)

$txtLanUrl = New-Object System.Windows.Forms.TextBox
$txtLanUrl.ReadOnly = $true
$txtLanUrl.BorderStyle = "None"
$txtLanUrl.Text = "Chưa có kết nối LAN"
$txtLanUrl.Location = New-Object System.Drawing.Point(88, 114)
$txtLanUrl.Size = New-Object System.Drawing.Size(222, 20)
$txtLanUrl.Font = New-Object System.Drawing.Font($uiFontName, 8.5, [System.Drawing.FontStyle]::Bold)
$txtLanUrl.BackColor = [System.Drawing.Color]::White
$txtLanUrl.ForeColor = [System.Drawing.Color]::FromArgb(148, 163, 184)
$grpRun.Controls.Add($txtLanUrl)

$lblLanNote = New-Object System.Windows.Forms.Label
$lblLanNote.Text = "Điện thoại / máy khác cùng mạng"
$lblLanNote.ForeColor = [System.Drawing.Color]::FromArgb(100, 116, 139)
$lblLanNote.Font = New-Object System.Drawing.Font($uiFontName, 8)
$lblLanNote.TextAlign = "MiddleLeft"
$lblLanNote.Location = New-Object System.Drawing.Point(320, 114)
$lblLanNote.Size = New-Object System.Drawing.Size(270, 20)
$grpRun.Controls.Add($lblLanNote)

$tipRun = New-Object System.Windows.Forms.ToolTip
$tipRun.SetToolTip($txtLocalUrl, "Địa chỉ trên máy chủ: dùng ngay trên máy tính đang chạy V-ACT Web. Chỉ truy cập được trên máy này.")
$tipRun.SetToolTip($tagLocal, "Địa chỉ trên máy chủ: dùng ngay trên máy tính đang chạy V-ACT Web. Chỉ truy cập được trên máy này.")
$tipRun.SetToolTip($txtLanUrl, "Địa chỉ mạng nội bộ: dùng trên điện thoại hoặc máy tính khác cùng Wi-Fi / mạng LAN. Thiết bị phải cùng mạng.")
$tipRun.SetToolTip($tagLan, "Địa chỉ mạng nội bộ: dùng trên điện thoại hoặc máy tính khác cùng Wi-Fi / mạng LAN. Thiết bị phải cùng mạng.")

$btnUpload = New-Object System.Windows.Forms.Button
$btnUpload.Text = "Đẩy vact.db lên Cloud"
$btnUpload.Location = New-Object System.Drawing.Point(386, 140)
$btnUpload.Size = New-Object System.Drawing.Size(204, 26)
$btnUpload.Font = New-Object System.Drawing.Font($uiFontName, 8.5, [System.Drawing.FontStyle]::Bold)
Set-FlatButton $btnUpload ([System.Drawing.Color]::FromArgb(245, 248, 245)) ([System.Drawing.Color]::FromArgb(51, 65, 85)) ([System.Drawing.Color]::FromArgb(217, 227, 219)) ([System.Drawing.Color]::FromArgb(189, 207, 193)) 6
$btnUpload.Enabled = $false
$grpRun.Controls.Add($btnUpload)

$lblUploadHint = New-Object System.Windows.Forms.Label
$lblUploadHint.Text = "Dùng khi cần thay dữ liệu vact.db cho Web."
$lblUploadHint.ForeColor = [System.Drawing.Color]::FromArgb(100, 116, 139)
$lblUploadHint.Font = New-Object System.Drawing.Font($uiFontName, 8)
$lblUploadHint.Location = New-Object System.Drawing.Point(18, 144)
$lblUploadHint.Size = New-Object System.Drawing.Size(360, 22)
$grpRun.Controls.Add($lblUploadHint)

function Update-AddressDisplay([bool]$Running) {
    $gray = [System.Drawing.Color]::FromArgb(148, 163, 184)
    $green = [System.Drawing.Color]::FromArgb(23, 75, 47)
    $txtLocalUrl.Text = "http://127.0.0.1:8000"

    $urls = @(Get-LanUrls)
    if ($urls.Count -gt 1) {
        $txtLanUrl.Text = [string]$urls[1]
    } else {
        $txtLanUrl.Text = "Chưa có kết nối LAN"
    }

    if ($Running) {
        $txtLocalUrl.ForeColor = $green
        $txtLanUrl.ForeColor = $green
    } else {
        $txtLocalUrl.ForeColor = $gray
        $txtLanUrl.ForeColor = $gray
    }
}

# Footer: divider, progress & status
$divider = New-Object System.Windows.Forms.Panel
$divider.Location = New-Object System.Drawing.Point(20, 694)
$divider.Size = New-Object System.Drawing.Size(616, 1)
$divider.BackColor = [System.Drawing.Color]::FromArgb(217, 227, 219)
$form.Controls.Add($divider)

$progress = New-Object System.Windows.Forms.ProgressBar
$progress.Location = New-Object System.Drawing.Point(20, 701)
$progress.Size = New-Object System.Drawing.Size(484, 8)
$progress.Style = "Continuous"
$form.Controls.Add($progress)

$btnAbort = New-Object System.Windows.Forms.Button
$btnAbort.Text = "Ngắt (Esc)"
$btnAbort.AccessibleName = "Ngắt quá trình"
$btnAbort.Location = New-Object System.Drawing.Point(524, 696)
$btnAbort.Size = New-Object System.Drawing.Size(112, 22)
$btnAbort.Font = New-Object System.Drawing.Font($uiFontName, 9, [System.Drawing.FontStyle]::Bold)
Set-FlatButton $btnAbort ([System.Drawing.Color]::FromArgb(239, 68, 68)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::FromArgb(220, 38, 38)) ([System.Drawing.Color]::FromArgb(185, 28, 28))
$btnAbort.Enabled = $false
$btnAbort.Add_Click({ Stop-CurrentOperation })
$form.Controls.Add($btnAbort)

$lblStatus = New-Object System.Windows.Forms.Label
$lblStatus.Text = "Sẵn sàng."
$lblStatus.ForeColor = [System.Drawing.Color]::FromArgb(71, 85, 105)
$lblStatus.Location = New-Object System.Drawing.Point(20, 713)
$lblStatus.Size = New-Object System.Drawing.Size(484, 22)
$form.Controls.Add($lblStatus)

$form.KeyPreview = $true
$form.CancelButton = $btnAbort
$form.Add_KeyDown({
    param($s, $e)
    if ($e.KeyCode -eq [System.Windows.Forms.Keys]::Escape -and $script:IsBusy) {
        Stop-CurrentOperation
        $e.Handled = $true
        $e.SuppressKeyPress = $true
    }
})

function Refresh-UI {
    $mode    = $script:StorageMode
    $modeLbl = Get-StorageLabel $mode
    $envOk   = ($null -ne (Get-PythonExe)) -and (Test-Path (Join-Path $WebDir "app.py")) -and (($mode -eq 'local') -or (Test-Path $RcloneExe))
    $driveOk = Test-DriveReady
    $passOk  = Test-Path $EnvFile
    $running = ($null -ne $script:ServerProc) -and (-not $script:ServerProc.HasExited)
    $green   = [System.Drawing.Color]::FromArgb(22, 163, 74)
    $amber   = [System.Drawing.Color]::FromArgb(217, 119, 6)

    if ($envOk) {
        if ($mode -eq 'local') {
            $lblEnvStat.Text = "Đã sẵn sàng (Python & Web)"
        } else {
            $lblEnvStat.Text = "Đã sẵn sàng (Python, Web, Rclone)"
        }
        $lblEnvStat.ForeColor = $green
        $rowEnv.Dot.ForeColor = $green
        $btnInstall.Text = "1. Cập nhật / Tải lại từ Repo"
    } else {
        if ($mode -eq 'local') {
            $lblEnvStat.Text = "Chưa cài đặt (Python & Web)"
        } else {
            $lblEnvStat.Text = "Chưa cài đặt (Python, Web, Rclone)"
        }
        $lblEnvStat.ForeColor = $amber
        $rowEnv.Dot.ForeColor = $amber
        $btnInstall.Text = "1. Tải Python, Web & Rclone"
    }

    if ($mode -eq 'local') {
        $lblDriveStat.Text = "Local (không đồng bộ Cloud)"
        $lblDriveStat.ForeColor = $green
        $rowDrive.Dot.ForeColor = $green
        $btnDrive.Text = "2. Đăng nhập Cloud (không cần)"
    } elseif ($driveOk) {
        $lblDriveStat.Text = "Đã kết nối $modeLbl"
        $lblDriveStat.ForeColor = $green
        $rowDrive.Dot.ForeColor = $green
        $btnDrive.Text = "2. Đổi tài khoản / Đăng nhập lại"
    } else {
        $lblDriveStat.Text = "Chưa đăng nhập $modeLbl"
        $lblDriveStat.ForeColor = $amber
        $rowDrive.Dot.ForeColor = $amber
        $btnDrive.Text = "2. Đăng nhập $modeLbl"
    }

    if ($passOk) {
        $lblPassStat.Text = "Đã thiết lập (.env)"
        $lblPassStat.ForeColor = $green
        $rowPass.Dot.ForeColor = $green
        $btnPass.Text = "3. Đổi mật khẩu Web (.env)"
    } else {
        $lblPassStat.Text = "Chưa thiết lập (.env)"
        $lblPassStat.ForeColor = $amber
        $rowPass.Dot.ForeColor = $amber
        $btnPass.Text = "3. Đặt mật khẩu Web (.env)"
    }

    $btnStart.Text  = if ($mode -eq 'local') { "Bật Web (Local)" } else { "Bật Web & Kéo dữ liệu" }
    $btnStop.Text   = if ($mode -eq 'local') { "Tắt Web" } else { "Tắt Web & Lưu lên Cloud" }
    $btnUpload.Text = if ($mode -eq 'local') { "Nạp vact.db vào local" } else { "Đẩy vact.db lên Cloud" }
    $lblRunTitle.Text = if ($mode -eq 'local') { "Điều khiển Web (Local)" } else { "Điều khiển Web & đồng bộ Cloud ($modeLbl)" }

    $allGreen = $envOk -and $passOk -and (($mode -eq 'local') -or $driveOk)

    $btnInstall.Enabled     = (-not $script:IsBusy) -and (-not $running)
    foreach ($sb in $script:StoreButtons) { $sb.Button.Enabled = (-not $script:IsBusy) -and (-not $running) }
    $btnDrive.Enabled       = (-not $script:IsBusy) -and (-not $running) -and (Test-Path $RcloneExe) -and ($mode -ne 'local')
    $btnPass.Enabled        = (-not $script:IsBusy) -and (-not $running) -and (Test-Path $WebDir)
    $btnStart.Enabled       = (-not $script:IsBusy) -and (-not $running) -and $allGreen
    $btnStop.Enabled        = (-not $script:IsBusy) -and $running
    $btnOpenBrowser.Enabled = $running
    $btnUpload.Enabled      = (-not $script:IsBusy) -and (-not $running) -and $allGreen
    $btnAbort.Enabled       = $script:IsBusy
}

function Set-EnvFile([string]$SitePass, [string]$AdminPass) {
    $example = Join-Path $WebDir ".env.example"
    if (Test-Path $example) {
        $lines = Get-Content -LiteralPath $example -Encoding UTF8
    } else {
        $lines = @()
    }
    $bytes = New-Object byte[] 36
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $secret = [Convert]::ToBase64String($bytes) -replace '[+/=]', 'x'

    $map = @{
        "SECRET_KEY"     = $secret
        "SITE_PASSWORD"  = $SitePass
        "ADMIN_PASSWORD" = $AdminPass
        "DATABASE_URL"   = "sqlite:///./vact.db"
    }
    $out = New-Object System.Collections.Generic.List[string]
    $seen = @{}
    foreach ($line in $lines) {
        $matched = $false
        foreach ($k in $map.Keys) {
            if ($line -match "^\s*$([regex]::Escape($k))\s*=") {
                $out.Add("$k=$($map[$k])")
                $seen[$k] = $true
                $matched = $true
                break
            }
        }
        if (-not $matched) { $out.Add($line) }
    }
    foreach ($k in $map.Keys) {
        if (-not $seen.ContainsKey($k)) { $out.Add("$k=$($map[$k])") }
    }
    [System.IO.File]::WriteAllLines($EnvFile, $out, (New-Object System.Text.UTF8Encoding($false)))
}

function Show-PasswordDialog {
    $dlg = New-Object System.Windows.Forms.Form
    $dlg.Text = "Thiết lập mật khẩu (.env)"
    $dlg.ClientSize = New-Object System.Drawing.Size(392, 276)
    $dlg.StartPosition = "CenterParent"
    $dlg.FormBorderStyle = "FixedDialog"
    $dlg.MaximizeBox = $false
    $dlg.MinimizeBox = $false
    $dlg.Font = $form.Font
    $dlg.BackColor = [System.Drawing.Color]::FromArgb(243, 247, 243)

    $lblHead = New-Object System.Windows.Forms.Label
    $lblHead.Text = "Đặt mật khẩu truy cập Web"
    $lblHead.Font = New-Object System.Drawing.Font($uiFontName, 11.5, [System.Drawing.FontStyle]::Bold)
    $lblHead.ForeColor = [System.Drawing.Color]::FromArgb(15, 23, 42)
    $lblHead.Location = New-Object System.Drawing.Point(20, 16)
    $lblHead.Size = New-Object System.Drawing.Size(352, 28)
    $dlg.Controls.Add($lblHead)

    $lblHeadSub = New-Object System.Windows.Forms.Label
    $lblHeadSub.Text = "Thông tin được lưu vào file .env, dùng để đăng nhập web trên máy này."
    $lblHeadSub.ForeColor = [System.Drawing.Color]::FromArgb(100, 116, 139)
    $lblHeadSub.Font = New-Object System.Drawing.Font($uiFontName, 8.5)
    $lblHeadSub.Location = New-Object System.Drawing.Point(20, 46)
    $lblHeadSub.Size = New-Object System.Drawing.Size(352, 24)
    $dlg.Controls.Add($lblHeadSub)

    $l1 = New-Object System.Windows.Forms.Label
    $l1.Text = "Mật khẩu cổng Web (tối thiểu 5 ký tự)"
    $l1.Location = New-Object System.Drawing.Point(20, 78)
    $l1.Size = New-Object System.Drawing.Size(352, 22)
    $dlg.Controls.Add($l1)

    $t1 = New-Object System.Windows.Forms.TextBox
    $t1.UseSystemPasswordChar = $true
    $t1.Location = New-Object System.Drawing.Point(20, 102)
    $t1.Size = New-Object System.Drawing.Size(352, 28)
    $t1.BorderStyle = "FixedSingle"
    $dlg.Controls.Add($t1)

    $l2 = New-Object System.Windows.Forms.Label
    $l2.Text = "Mật khẩu Admin (tối thiểu 5 ký tự)"
    $l2.Location = New-Object System.Drawing.Point(20, 140)
    $l2.Size = New-Object System.Drawing.Size(352, 22)
    $dlg.Controls.Add($l2)

    $t2 = New-Object System.Windows.Forms.TextBox
    $t2.UseSystemPasswordChar = $true
    $t2.Location = New-Object System.Drawing.Point(20, 164)
    $t2.Size = New-Object System.Drawing.Size(352, 28)
    $t2.BorderStyle = "FixedSingle"
    $dlg.Controls.Add($t2)

    $btnOk = New-Object System.Windows.Forms.Button
    $btnOk.Text = "Lưu cấu hình"
    $btnOk.Location = New-Object System.Drawing.Point(20, 212)
    $btnOk.Size = New-Object System.Drawing.Size(170, 40)
    $btnOk.Font = New-Object System.Drawing.Font($uiFontName, 9.5, [System.Drawing.FontStyle]::Bold)
    Set-FlatButton $btnOk ([System.Drawing.Color]::FromArgb(40, 118, 75)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::FromArgb(31, 95, 60)) ([System.Drawing.Color]::FromArgb(23, 75, 47))
    $btnOk.Add_Click({
        if ($t1.Text.Length -lt 5 -or $t2.Text.Length -lt 5) {
            [System.Windows.Forms.MessageBox]::Show("Cả 2 mật khẩu phải có ít nhất 5 ký tự!", "Thiếu thông tin", "OK", "Warning") | Out-Null
            return
        }
        Set-EnvFile $t1.Text $t2.Text
        $dlg.DialogResult = [System.Windows.Forms.DialogResult]::OK
        $dlg.Close()
    })
    $dlg.Controls.Add($btnOk)

    $btnCancel = New-Object System.Windows.Forms.Button
    $btnCancel.Text = "Hủy"
    $btnCancel.Location = New-Object System.Drawing.Point(202, 212)
    $btnCancel.Size = New-Object System.Drawing.Size(170, 40)
    $btnCancel.Font = New-Object System.Drawing.Font($uiFontName, 9.5, [System.Drawing.FontStyle]::Bold)
    $btnCancel.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
    Set-FlatButton $btnCancel ([System.Drawing.Color]::FromArgb(245, 248, 245)) ([System.Drawing.Color]::FromArgb(51, 65, 85)) ([System.Drawing.Color]::FromArgb(217, 227, 219)) ([System.Drawing.Color]::FromArgb(189, 207, 193))
    $dlg.Controls.Add($btnCancel)

    $dlg.AcceptButton = $btnOk
    $dlg.CancelButton = $btnCancel
    return $dlg.ShowDialog($form)
}

function Copy-FolderClean([string]$Src, [string]$Dst, [string[]]$ExcludeNames) {
    if (-not (Test-Path $Dst)) { New-Item -ItemType Directory -Path $Dst -Force | Out-Null }
    Get-ChildItem -LiteralPath $Src -Force | ForEach-Object {
        if ($ExcludeNames -contains $_.Name) { return }
        $target = Join-Path $Dst $_.Name
        if ($_.PSIsContainer) {
            Copy-FolderClean $_.FullName $target $ExcludeNames
        } else {
            Copy-Item -LiteralPath $_.FullName -Destination $target -Force
        }
    }
}

function Ensure-DesktopShortcut {
    # Shortcut qua conhost --headless (console khong co cua so, khong phu thuoc
    # co -WindowStyle Hidden bi Windows Terminal bo qua), icon tu favicon.ico cua web.
    try {
        $batPath = Join-Path $AppRoot "VACT_Launcher.bat"
        if (-not (Test-Path $batPath)) { return }
        $psExe = Join-Path $PSHOME "powershell.exe"
        if (-not (Test-Path $psExe)) { $psExe = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe" }
        $conhostExe = Join-Path $env:SystemRoot "System32\conhost.exe"
        if (-not (Test-Path $conhostExe)) { return }
        $batLiteral = $batPath -replace "'", "''"
        $ws = New-Object -ComObject WScript.Shell
        $lnk = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "V-ACT Web.lnk"))
        $lnk.TargetPath = $conhostExe
        $lnk.Arguments = "--headless `"$psExe`" -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command `"`$env:VACT_SELF='$batLiteral'; `$c=(Get-Content -LiteralPath `$env:VACT_SELF -Raw -Encoding UTF8) -split '(?m)^###PS_START###\r?\n',2; Invoke-Expression `$c[1]`""
        $lnk.WorkingDirectory = $AppRoot
        $lnk.Description = "V-ACT Web — Máy chủ & Đồng bộ Cloud"
        $icoPath = Join-Path $WebDir "static\favicon.ico"
        if (Test-Path $icoPath) { $lnk.IconLocation = "$icoPath,0" }
        $lnk.Save()
    } catch {}
}

function Install-FromZip([string]$RepoZip, [string]$RcloneZip) {
    $tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("vact_setup_" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $tmp -Force | Out-Null
    try {
        $repoExt = Join-Path $tmp "repo"
        [System.IO.Compression.ZipFile]::ExtractToDirectory($RepoZip, $repoExt)
        $rootDir = Get-ChildItem -LiteralPath $repoExt -Directory | Select-Object -First 1
        if (-not $rootDir) { throw "Không tìm thấy thư mục gốc trong file zip repo." }

        $srcWeb = @("vact-web", "giao diện mới\vact-web", ".") |
            ForEach-Object { Join-Path $rootDir.FullName $_ } |
            Where-Object { Test-Path (Join-Path $_ "app.py") } | Select-Object -First 1
        if (-not $srcWeb) { throw "Không tìm thấy thư mục vact-web (app.py) trong repo." }

        $srcPy = @("python", "chạy trên gg drive\python") |
            ForEach-Object { Join-Path $rootDir.FullName $_ } |
            Where-Object { Test-Path $_ } | Select-Object -First 1
        if (-not $srcPy) { throw "Không tìm thấy thư mục python trong repo." }

        New-Item -ItemType Directory -Path $AppRoot -Force | Out-Null
        Copy-FolderClean $srcWeb $WebDir @("venv", ".env", "vact.db", "__pycache__", ".git", "python", "rclone", "VACT_Launcher.bat", "Chay_VACT.bat")
        Copy-FolderClean $srcPy  $PyRoot @()

        $rcExt = Join-Path $tmp "rc"
        [System.IO.Compression.ZipFile]::ExtractToDirectory($RcloneZip, $rcExt)
        $rcBin = Get-ChildItem -LiteralPath $rcExt -Filter "rclone.exe" -Recurse | Select-Object -First 1
        if (-not $rcBin) { throw "Không tìm thấy rclone.exe trong gói tải về." }
        New-Item -ItemType Directory -Path $RcloneDir -Force | Out-Null
        Copy-Item -LiteralPath $rcBin.FullName -Destination $RcloneExe -Force

        $selfInRoot = Join-Path $AppRoot "VACT_Launcher.bat"
        if ($SelfPath -ne $selfInRoot) {
            Copy-Item -LiteralPath $SelfPath -Destination $selfInRoot -Force
        }
        Ensure-DesktopShortcut
    } finally {
        Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Stop-CurrentOperation {
    if (-not $script:IsBusy) { return }

    $script:CancelRequested = $true

    if ($script:RepoDownload) {
        try { $script:RepoDownload.CancelAsync() } catch {}
        $script:RepoDownload = $null
    }
    if ($script:RcloneDownload) {
        try { $script:RcloneDownload.CancelAsync() } catch {}
        $script:RcloneDownload = $null
    }
    if ($script:OAuthProc) {
        try { if (-not $script:OAuthProc.HasExited) { $script:OAuthProc.Kill() } } catch {}
        $script:OAuthProc = $null
    }
    if ($oauthTimer) { $oauthTimer.Stop() }

    $script:OAuthMode = $null
    $script:IsBusy = $false
    $progress.Style = "Continuous"
    $progress.Value = 0
    $lblStatus.Text = "Đã ngắt quá trình."
    Refresh-UI
}

# --- Button 1: Download & Install ---
$btnInstall.Add_Click({
    $script:IsBusy = $true
    $script:CancelRequested = $false
    Refresh-UI
    $progress.Style = "Continuous"
    $progress.Value = 0
    $lblStatus.Text = "Đang tải mã nguồn & Python Embeddable từ GitHub..."

    $script:tmpRepo = Join-Path ([System.IO.Path]::GetTempPath()) "vact_repo.zip"
    $script:tmpRc   = Join-Path ([System.IO.Path]::GetTempPath()) "vact_rclone.zip"

    $script:RepoDownload = New-Object System.Net.WebClient
    $wc = $script:RepoDownload
    $wc.Headers.Add("User-Agent", "VACT-Launcher/1.0")
    $wc.Add_DownloadProgressChanged({
        param($s, $e)
        if ($script:CancelRequested) { return }
        if ($e.ProgressPercentage -gt 0 -and $e.ProgressPercentage -le 100) {
            $progress.Value = [int]($e.ProgressPercentage * 0.7)
        } else {
            $mb = [math]::Round($e.BytesReceived / 1MB, 1)
            $lblStatus.Text = "Đang tải gói GitHub... ($mb MB)"
        }
    })
    $wc.Add_DownloadFileCompleted({
        param($s, $e)
        if ($script:RepoDownload -eq $s) { $script:RepoDownload = $null }
        if ($script:CancelRequested -or $e.Cancelled) {
            Remove-Item -LiteralPath $script:tmpRepo -Force -ErrorAction SilentlyContinue
            if (-not $script:CancelRequested) {
                $script:IsBusy = $false
                $progress.Style = "Continuous"
                $progress.Value = 0
                $lblStatus.Text = "Đã ngắt quá trình."
                Refresh-UI
            }
            return
        }
        if ($e.Error) {
            $script:IsBusy = $false
            $progress.Value = 0
            $lblStatus.Text = "Lỗi tải GitHub: $($e.Error.Message)"
            Remove-Item -LiteralPath $script:tmpRepo -Force -ErrorAction SilentlyContinue
            [System.Windows.Forms.MessageBox]::Show($e.Error.Message, "Lỗi tải file", "OK", "Error") | Out-Null
            Refresh-UI
            return
        }
        if ($script:CancelRequested) { return }

        $lblStatus.Text = "Đang tải Rclone từ GitHub..."
        $rcUrl = Get-RcloneDownloadUrl
        if ($script:CancelRequested) {
            Remove-Item -LiteralPath $script:tmpRepo -Force -ErrorAction SilentlyContinue
            return
        }

        $script:RcloneDownload = New-Object System.Net.WebClient
        $wc2 = $script:RcloneDownload
        $wc2.Headers.Add("User-Agent", "VACT-Launcher/1.0")
        $wc2.Add_DownloadProgressChanged({
            param($s2, $e2)
            if ($script:CancelRequested) { return }
            if ($e2.ProgressPercentage -gt 0 -and $e2.ProgressPercentage -le 100) {
                $progress.Value = 70 + [int]($e2.ProgressPercentage * 0.2)
            }
        })
        $wc2.Add_DownloadFileCompleted({
            param($s2, $e2)
            if ($script:RcloneDownload -eq $s2) { $script:RcloneDownload = $null }
            if ($script:CancelRequested -or $e2.Cancelled) {
                Remove-Item -LiteralPath $script:tmpRepo, $script:tmpRc -Force -ErrorAction SilentlyContinue
                if (-not $script:CancelRequested) {
                    $script:IsBusy = $false
                    $progress.Style = "Continuous"
                    $progress.Value = 0
                    $lblStatus.Text = "Đã ngắt quá trình."
                    Refresh-UI
                }
                return
            }
            if ($e2.Error) {
                $script:IsBusy = $false
                $progress.Value = 0
                $errMsg = if ($e2.Error.InnerException) { $e2.Error.InnerException.Message } else { $e2.Error.Message }
                $lblStatus.Text = "Lỗi tải Rclone: $errMsg"
                Remove-Item -LiteralPath $script:tmpRepo, $script:tmpRc -Force -ErrorAction SilentlyContinue
                [System.Windows.Forms.MessageBox]::Show($errMsg, "Lỗi tải Rclone", "OK", "Error") | Out-Null
                Refresh-UI
                return
            }
            try {
                if ($script:CancelRequested) { return }
                $lblStatus.Text = "Đang giải nén và cài đặt (vui lòng đợi)..."
                $progress.Value = 95
                [System.Windows.Forms.Application]::DoEvents()
                if ($script:CancelRequested) { return }
                Install-FromZip $script:tmpRepo $script:tmpRc
                if ($script:CancelRequested) { return }
                $progress.Value = 100
                $lblStatus.Text = "Cài đặt hoàn tất! Đã tạo shortcut 'V-ACT Web' ngoài Desktop."
            } catch {
                if (-not $script:CancelRequested) {
                    $lblStatus.Text = "Lỗi giải nén: $($_.Exception.Message)"
                    [System.Windows.Forms.MessageBox]::Show($_.Exception.Message, "Lỗi cài đặt", "OK", "Error") | Out-Null
                }
            } finally {
                Remove-Item -LiteralPath $script:tmpRepo, $script:tmpRc -Force -ErrorAction SilentlyContinue
                if (-not $script:CancelRequested) {
                    $script:IsBusy = $false
                    Refresh-UI
                }
            }
        })
        if ($script:CancelRequested) { return }
        $wc2.DownloadFileAsync([Uri]$rcUrl, $script:tmpRc)
    })
    $wc.DownloadFileAsync([Uri]$RepoZipUrl, $script:tmpRepo)
})

# --- Button 2: Dang nhap Cloud (Dropbox / OneDrive / Google Drive) ---
function Get-SavedOAuthClient {
    if (Test-Path $OAuthClientFile) {
        try {
            $j = Get-Content -LiteralPath $OAuthClientFile -Raw -Encoding UTF8 | ConvertFrom-Json
            return [pscustomobject]@{
                ClientId     = ([string]$j.client_id).Trim()
                ClientSecret = ([string]$j.client_secret).Trim()
            }
        } catch {}
    }
    return $null
}

function Get-RcloneDriveClient {
    if (-not (Test-Path $RcloneConf)) { return $null }
    $target = Get-RcloneRemoteName 'gdrive'
    $inDrive = $false
    $id = ""
    $secret = ""
    foreach ($line in (Get-Content -LiteralPath $RcloneConf -Encoding UTF8 -ErrorAction SilentlyContinue)) {
        if ($line -match '^\s*\[(.+?)\]\s*$') {
            $inDrive = ($Matches[1].Trim() -eq $target)
            continue
        }
        if (-not $inDrive) { continue }
        if ($line -match '^\s*client_id\s*=\s*(.*)$') { $id = $Matches[1].Trim() }
        elseif ($line -match '^\s*client_secret\s*=\s*(.*)$') { $secret = $Matches[1].Trim() }
    }
    if ($id) { return [pscustomobject]@{ ClientId = $id; ClientSecret = $secret } }
    return $null
}

function Save-OAuthClient($Client) {
    try {
        $obj = [ordered]@{ client_id = $Client.ClientId; client_secret = $Client.ClientSecret }
        ($obj | ConvertTo-Json -Compress) | Set-Content -LiteralPath $OAuthClientFile -Encoding UTF8 -Force
    } catch {}
}

function Clear-SavedOAuthClient {
    Remove-Item -LiteralPath $OAuthClientFile -Force -ErrorAction SilentlyContinue
}

function Show-DriveClientDialog {
    $saved = Get-SavedOAuthClient
    if (-not $saved -or -not $saved.ClientId) { $saved = Get-RcloneDriveClient }
    if (-not $saved) { $saved = [pscustomobject]@{ ClientId = ""; ClientSecret = "" } }
    $script:DlgClientResult = $null

    $dlg = New-Object System.Windows.Forms.Form
    $dlg.Text = "Đăng nhập Google Drive - Client ID riêng"
    $dlg.ClientSize = New-Object System.Drawing.Size(580, 294)
    $dlg.StartPosition = "CenterParent"
    $dlg.FormBorderStyle = "FixedDialog"
    $dlg.MaximizeBox = $false
    $dlg.MinimizeBox = $false
    $dlg.Font = $form.Font
    $dlg.BackColor = [System.Drawing.Color]::FromArgb(243, 247, 243)

    $lblHead = New-Object System.Windows.Forms.Label
    $lblHead.Text = "Đăng nhập Google Drive bằng Client ID riêng"
    $lblHead.Font = New-Object System.Drawing.Font($uiFontName, 11.5, [System.Drawing.FontStyle]::Bold)
    $lblHead.ForeColor = [System.Drawing.Color]::FromArgb(15, 23, 42)
    $lblHead.Location = New-Object System.Drawing.Point(16, 14)
    $lblHead.Size = New-Object System.Drawing.Size(548, 28)
    $dlg.Controls.Add($lblHead)

    $lblInfo = New-Object System.Windows.Forms.Label
    $lblInfo.Text = "Client ID dùng chung của rclone sắp bị gỡ. Hãy tạo Client ID riêng rồi dán vào đây.`r`nĐể trống cả 2 ô nếu vẫn muốn dùng Client ID mặc định của rclone (có thể sắp hết hạn)."
    $lblInfo.ForeColor = [System.Drawing.Color]::FromArgb(100, 116, 139)
    $lblInfo.Font = New-Object System.Drawing.Font($uiFontName, 8.5)
    $lblInfo.Location = New-Object System.Drawing.Point(16, 46)
    $lblInfo.Size = New-Object System.Drawing.Size(548, 42)
    $dlg.Controls.Add($lblInfo)

    $lblId = New-Object System.Windows.Forms.Label
    $lblId.Text = "Client ID:"
    $lblId.Location = New-Object System.Drawing.Point(16, 98)
    $lblId.Size = New-Object System.Drawing.Size(120, 22)
    $dlg.Controls.Add($lblId)

    $tId = New-Object System.Windows.Forms.TextBox
    $tId.Text = $saved.ClientId
    $tId.Location = New-Object System.Drawing.Point(140, 95)
    $tId.Size = New-Object System.Drawing.Size(424, 26)
    $dlg.Controls.Add($tId)

    $lblSecret = New-Object System.Windows.Forms.Label
    $lblSecret.Text = "Client Secret:"
    $lblSecret.Location = New-Object System.Drawing.Point(16, 136)
    $lblSecret.Size = New-Object System.Drawing.Size(120, 22)
    $dlg.Controls.Add($lblSecret)

    $tSecret = New-Object System.Windows.Forms.TextBox
    $tSecret.Text = $saved.ClientSecret
    $tSecret.Location = New-Object System.Drawing.Point(140, 133)
    $tSecret.Size = New-Object System.Drawing.Size(424, 26)
    $dlg.Controls.Add($tSecret)

    $lblHint = New-Object System.Windows.Forms.Label
    $lblHint.Text = "Client ID thường có dạng: 1234567890-abcxyz.apps.googleusercontent.com`r`nTạo tại Google Cloud Console > APIs & Services > Credentials > OAuth client ID (loại Desktop app)."
    $lblHint.ForeColor = [System.Drawing.Color]::FromArgb(100, 116, 139)
    $lblHint.Font = New-Object System.Drawing.Font($uiFontName, 8.5)
    $lblHint.Location = New-Object System.Drawing.Point(16, 168)
    $lblHint.Size = New-Object System.Drawing.Size(548, 46)
    $dlg.Controls.Add($lblHint)

    $btnGuide = New-Object System.Windows.Forms.Button
    $btnGuide.Text = "Mở hướng dẫn tạo Client ID"
    $btnGuide.Location = New-Object System.Drawing.Point(16, 224)
    $btnGuide.Size = New-Object System.Drawing.Size(220, 36)
    $btnGuide.Font = New-Object System.Drawing.Font($uiFontName, 9, [System.Drawing.FontStyle]::Bold)
    Set-FlatButton $btnGuide ([System.Drawing.Color]::FromArgb(245, 248, 245)) ([System.Drawing.Color]::FromArgb(51, 65, 85)) ([System.Drawing.Color]::FromArgb(217, 227, 219)) ([System.Drawing.Color]::FromArgb(189, 207, 193))
    $btnGuide.Add_Click({ Start-Process "https://rclone.org/drive/#making-your-own-client-id" })
    $dlg.Controls.Add($btnGuide)

    $btnOk = New-Object System.Windows.Forms.Button
    $btnOk.Text = "Lưu & Đăng nhập"
    $btnOk.Location = New-Object System.Drawing.Point(250, 224)
    $btnOk.Size = New-Object System.Drawing.Size(150, 36)
    $btnOk.Font = New-Object System.Drawing.Font($uiFontName, 9, [System.Drawing.FontStyle]::Bold)
    Set-FlatButton $btnOk ([System.Drawing.Color]::FromArgb(40, 118, 75)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::FromArgb(31, 95, 60)) ([System.Drawing.Color]::FromArgb(23, 75, 47))
    $btnOk.Add_Click({
        $id = $tId.Text.Trim()
        $secret = $tSecret.Text.Trim()
        if ($id -or $secret) {
            if (-not $id -or -not $secret) {
                [System.Windows.Forms.MessageBox]::Show("Cần nhập đủ cả Client ID và Client Secret (hoặc để trống cả hai).", "Thiếu thông tin", "OK", "Warning") | Out-Null
                return
            }
            if ($id -notmatch '^[A-Za-z0-9._\-]+$' -or $secret -notmatch '^[A-Za-z0-9._\-]+$') {
                [System.Windows.Forms.MessageBox]::Show("Client ID / Secret chỉ được chứa chữ, số, dấu chấm, gạch ngang và gạch dưới.", "Sai định dạng", "OK", "Warning") | Out-Null
                return
            }
        }
        $script:DlgClientResult = [pscustomobject]@{ ClientId = $id; ClientSecret = $secret }
        $dlg.DialogResult = [System.Windows.Forms.DialogResult]::OK
        $dlg.Close()
    })
    $dlg.Controls.Add($btnOk)

    $btnCancel = New-Object System.Windows.Forms.Button
    $btnCancel.Text = "Hủy"
    $btnCancel.Location = New-Object System.Drawing.Point(410, 224)
    $btnCancel.Size = New-Object System.Drawing.Size(141, 36)
    $btnCancel.Font = New-Object System.Drawing.Font($uiFontName, 9, [System.Drawing.FontStyle]::Bold)
    Set-FlatButton $btnCancel ([System.Drawing.Color]::FromArgb(245, 248, 245)) ([System.Drawing.Color]::FromArgb(51, 65, 85)) ([System.Drawing.Color]::FromArgb(217, 227, 219)) ([System.Drawing.Color]::FromArgb(189, 207, 193))
    $btnCancel.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
    $dlg.Controls.Add($btnCancel)

    $dlg.AcceptButton = $btnOk
    $dlg.CancelButton = $btnCancel
    $null = $dlg.ShowDialog($form)
    $dlg.Dispose()
    return $script:DlgClientResult
}

function Test-CloudConnection {
    $mode = $script:StorageMode
    $remote = Get-RcloneRemoteName $mode
    $res = Run-RcloneCapture ("lsd `"{0}:`" --max-depth 1" -f $remote)
    $detail = ([string]$res.StdErr).Trim()
    if (-not $detail) { $detail = ([string]$res.StdOut).Trim() }
    return [pscustomobject]@{ Ok = ($res.ExitCode -eq 0); ExitCode = $res.ExitCode; Detail = $detail }
}

$oauthTimer = New-Object System.Windows.Forms.Timer
$oauthTimer.Interval = 500
$oauthTimer.Add_Tick({
    if ($script:CancelRequested) { $oauthTimer.Stop(); return }
    if ($null -eq $script:OAuthProc) { $oauthTimer.Stop(); return }
    if ($script:OAuthProc.HasExited) {
        $oauthTimer.Stop()
        $code = $script:OAuthProc.ExitCode
        $mode = $script:OAuthMode
        $outTxt = ""
        $errTxt = ""
        try { $outTxt = $script:OAuthProc.StandardOutput.ReadToEnd() } catch {}
        try { $errTxt = $script:OAuthProc.StandardError.ReadToEnd() } catch {}
        $script:OAuthProc = $null
        $script:IsBusy = $false
        $progress.Style = "Continuous"
        $progress.Value = 0
        $label = Get-StorageLabel $mode
        $detail = ([string]$errTxt).Trim()
        if (-not $detail) { $detail = ([string]$outTxt).Trim() }
        if ($detail.Length -gt 500) { $detail = $detail.Substring($detail.Length - 500) }

        if ($code -eq 0 -and (Test-DriveReady)) {
            if ($mode -eq 'onedrive') {
                $test = Test-CloudConnection
                if ($test.Ok) {
                    $lblStatus.Text = "Đăng nhập OneDrive thành công!"
                } elseif ($test.Detail -match 'drive_id and drive_type') {
                    $lblStatus.Text = "OneDrive đã đăng nhập nhưng chưa chọn drive."
                    $open = [System.Windows.Forms.MessageBox]::Show(
                        "OneDrive đã đăng nhập nhưng rclone chưa lấy được drive_id/drive_type (một số bản rclone cần chọn drive thủ công).`r`n`r`nMở cửa sổ 'rclone config' để hoàn tất?`r`nChọn remote tên: vactcloud, type: onedrive.",
                        "Hoàn tất OneDrive", "YesNo", "Warning")
                    if ($open -eq [System.Windows.Forms.DialogResult]::Yes) {
                        Start-Process -FilePath $RcloneExe -ArgumentList @("--config", "`"$RcloneConf`"", "config") -WorkingDirectory $RcloneDir
                    }
                } else {
                    $lblStatus.Text = "Đăng nhập OneDrive xong nhưng kiểm tra kết nối lỗi."
                }
            } else {
                $lblStatus.Text = "Đăng nhập $label thành công!"
            }
        } else {
            $lblStatus.Text = "Đăng nhập $label chưa hoàn tất hoặc bị hủy."
            $msg = "Đăng nhập $label chưa thành công (mã $code).`r`n`r`nBạn có thể bấm lại '2. Đăng nhập $label' để thử lại."
            if ($detail) { $msg += "`r`n`r`nChi tiết từ rclone:`r`n$detail" }
            [System.Windows.Forms.MessageBox]::Show($msg, "Đăng nhập $label", "OK", "Warning") | Out-Null
        }
        Refresh-UI
    }
})

$btnDrive.Add_Click({
    if (-not (Test-Path $RcloneExe)) { return }
    $mode = $script:StorageMode
    if ($mode -eq 'local') {
        [System.Windows.Forms.MessageBox]::Show("Bạn đang chọn 'Lưu local'. Hãy chọn Dropbox / OneDrive / Google Drive ở ô 'Nơi lưu dữ liệu' trước.", "Chưa chọn Cloud", "OK", "Information") | Out-Null
        return
    }

    $remote  = Get-RcloneRemoteName $mode
    $profile = Get-StorageProfile $mode
    $clientArgs = ""
    if ($mode -eq 'gdrive') {
        $client = Show-DriveClientDialog
        if ($null -eq $client) { return }
        if ($client.ClientId) {
            Save-OAuthClient $client
        } else {
            Clear-SavedOAuthClient
        }
        if ($client.ClientId) {
            $clientArgs = " client_id=`"$($client.ClientId)`" client_secret=`"$($client.ClientSecret)`""
        }
    }

    $existingType = Get-ConfigRemoteType $remote
    if ($existingType -and ($existingType -ne ([string]$profile.RemoteType).ToLowerInvariant())) {
        $null = Run-RcloneCapture ("config delete {0}" -f $remote)
    }

    $script:OAuthMode = $mode
    $script:IsBusy = $true
    $script:CancelRequested = $false
    Refresh-UI
    $progress.Style = "Marquee"

    if ($mode -eq 'gdrive') {
        $lblStatus.Text = "Đang mở trình duyệt... Vui lòng chọn tài khoản Google và bấm Cho phép."
        $arguments = "--config `"$RcloneConf`" config create $remote drive scope=drive.file config_is_local=true$clientArgs"
    } elseif ($mode -eq 'onedrive') {
        $lblStatus.Text = "Đang mở trình duyệt... Vui lòng chọn tài khoản Microsoft và bấm Cho phép."
        $arguments = "--config `"$RcloneConf`" config create $remote onedrive config_is_local=true"
    } else {
        $lblStatus.Text = "Đang mở trình duyệt... Vui lòng đăng nhập Dropbox và bấm Cho phép."
        $arguments = "--config `"$RcloneConf`" config create $remote dropbox config_is_local=true"
    }

    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $RcloneExe
    $psi.Arguments = $arguments
    $psi.WorkingDirectory = $RcloneDir
    $psi.CreateNoWindow = $true
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $script:OAuthProc = [System.Diagnostics.Process]::Start($psi)
    $oauthTimer.Start()
})

# --- Button 3: Password Setup ---
$btnPass.Add_Click({
    if ((Show-PasswordDialog) -eq [System.Windows.Forms.DialogResult]::OK) {
        $lblStatus.Text = "Đã lưu cấu hình bảo mật vào .env."
        Refresh-UI
    }
})

# --- Server Start / Stop + 2-Way Sync ---
function Run-RcloneSync([string]$ArgsStr) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $RcloneExe
    $psi.Arguments = "--config `"$RcloneConf`" $ArgsStr"
    $psi.WorkingDirectory = $WebDir
    $psi.CreateNoWindow = $true
    $psi.UseShellExecute = $false
    $p = [System.Diagnostics.Process]::Start($psi)
    $p.WaitForExit()
    return $p.ExitCode
}

function Run-RcloneCapture([string]$ArgsStr) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $RcloneExe
    $psi.Arguments = "--config `"$RcloneConf`" $ArgsStr"
    $psi.WorkingDirectory = $WebDir
    $psi.CreateNoWindow = $true
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    try {
        $p = [System.Diagnostics.Process]::Start($psi)
        $stdout = $p.StandardOutput.ReadToEnd()
        $stderr = $p.StandardError.ReadToEnd()
        $p.WaitForExit()
        return [pscustomobject]@{ ExitCode = $p.ExitCode; StdOut = $stdout; StdErr = $stderr }
    } catch {
        return [pscustomobject]@{ ExitCode = -1; StdOut = ""; StdErr = $_.Exception.Message }
    }
}

function Push-DbToDrive {
    if ($script:StorageMode -eq 'local') {
        $dest = Join-Path $WebDir 'vact.db'
        $ofd = New-Object System.Windows.Forms.OpenFileDialog
        $ofd.Title = "Chọn file vact.db để nạp vào thư mục local"
        $ofd.Filter = "Cơ sở dữ liệu SQLite (*.db)|*.db|Tất cả file (*.*)|*.*"
        $ofd.InitialDirectory = [Environment]::GetFolderPath("MyDocuments")
        if ($ofd.ShowDialog($form) -ne [System.Windows.Forms.DialogResult]::OK) { return }
        $src = $ofd.FileName

        if (-not (Test-Path -LiteralPath $src)) {
            [System.Windows.Forms.MessageBox]::Show("Không tìm thấy file đã chọn.", "Lỗi", "OK", "Error") | Out-Null
            return
        }

        $srcFull = [System.IO.Path]::GetFullPath($src)
        $destFull = [System.IO.Path]::GetFullPath($dest)
        if ($srcFull -ieq $destFull) {
            [System.Windows.Forms.MessageBox]::Show("File đã nằm đúng thư mục local:`r`n$destFull", "Đã sẵn sàng", "OK", "Information") | Out-Null
            return
        }

        if (Test-Path -LiteralPath $dest) {
            $confirm = [System.Windows.Forms.MessageBox]::Show(
                "Thư mục local đã có vact.db.`r`n`r`nGhi đè bằng file:`r`n$src`r`n`r`nĐích: $dest",
                "Xác nhận nạp dữ liệu local", "YesNo", "Warning")
            if ($confirm -ne [System.Windows.Forms.DialogResult]::Yes) { return }
        }

        $script:IsBusy = $true
        $script:CancelRequested = $false
        Refresh-UI
        $lblStatus.Text = "Đang nạp vact.db vào thư mục local..."
        [System.Windows.Forms.Application]::DoEvents()
        try {
            if ($script:CancelRequested) { return }
            if (-not (Test-Path -LiteralPath $WebDir)) { New-Item -ItemType Directory -Force -Path $WebDir | Out-Null }
            Copy-Item -LiteralPath $src -Destination $dest -Force
            if ($script:CancelRequested) { return }
            $lblStatus.Text = "Đã nạp vact.db vào thư mục local."
            [System.Windows.Forms.MessageBox]::Show("Đã nạp dữ liệu vào:`r`n$dest`r`n`r`nBây giờ bấm 'Bật Web (Local)' để dùng dữ liệu này.", "Nạp dữ liệu thành công", "OK", "Information") | Out-Null
        } catch {
            $msg = $_.Exception.Message
            $lblStatus.Text = "Nạp vact.db vào local thất bại."
            [System.Windows.Forms.MessageBox]::Show("Không nạp được file vào thư mục local.`r`n`r`nChi tiết: $msg", "Lỗi nạp dữ liệu", "OK", "Error") | Out-Null
        } finally {
            $script:IsBusy = $false
            Refresh-UI
        }
        return
    }

    if (-not (Test-Path $RcloneExe)) {
        [System.Windows.Forms.MessageBox]::Show("Chưa có rclone. Hãy bấm '1. Tải Python, Web & Rclone' trước.", "Thiếu Rclone", "OK", "Warning") | Out-Null
        return
    }
    if (-not (Test-DriveReady)) {
        $labelMissing = Get-StorageLabel $script:StorageMode
        [System.Windows.Forms.MessageBox]::Show("$labelMissing chưa được đăng nhập. Hãy bấm '2. Đăng nhập $labelMissing' trước.", "Chưa đăng nhập Cloud", "OK", "Warning") | Out-Null
        return
    }

    $label = Get-StorageLabel $script:StorageMode
    $remoteDb = Get-CloudRemotePath 'vact.db'

    $ofd = New-Object System.Windows.Forms.OpenFileDialog
    $ofd.Title = "Chọn file vact.db để tải lên $label"
    $ofd.Filter = "Cơ sở dữ liệu SQLite (*.db)|*.db|Tất cả file (*.*)|*.*"
    if (Test-Path $WebDir) {
        $ofd.InitialDirectory = $WebDir
    } else {
        $ofd.InitialDirectory = [Environment]::GetFolderPath("MyDocuments")
    }
    if ($ofd.ShowDialog($form) -ne [System.Windows.Forms.DialogResult]::OK) { return }
    $src = $ofd.FileName

    if (-not (Test-Path -LiteralPath $src)) {
        [System.Windows.Forms.MessageBox]::Show("Không tìm thấy file đã chọn.", "Lỗi", "OK", "Error") | Out-Null
        return
    }

    $confirm = [System.Windows.Forms.MessageBox]::Show(
        "Tải file này lên $label?`r`n`r`nNguồn: $src`r`nĐích:  $remoteDb`r`n`r`nThư mục $CloudFolderName sẽ được tạo nếu chưa có. File vact.db hiện có trong thư mục (nếu có) sẽ bị ghi đè.",
        "Xác nhận tải lên Cloud", "YesNo", "Question")
    if ($confirm -ne [System.Windows.Forms.DialogResult]::Yes) { return }

    $script:IsBusy = $true
    $script:CancelRequested = $false
    Refresh-UI
    $progress.Style = "Marquee"
    $lblStatus.Text = "Đang tải vact.db lên $label..."
    [System.Windows.Forms.Application]::DoEvents()
    if ($script:CancelRequested) { return }

    $res = Run-RcloneCapture "copyto `"$src`" `"$remoteDb`""

    if ($script:CancelRequested) { return }
    $progress.Style = "Continuous"
    $progress.Value = 0
    $script:IsBusy = $false

    if ($res.ExitCode -eq 0) {
        $check = Test-RemoteFilePresent $remoteDb
        if ($check.Exists) {
            $lblStatus.Text = "Đã tải vact.db lên $label thành công."
            [System.Windows.Forms.MessageBox]::Show("Đã tải vact.db lên $label.`r`nBây giờ bấm 'Bật Web & Kéo dữ liệu' để web dùng dữ liệu này.", "Tải lên thành công", "OK", "Information") | Out-Null
        } else {
            $detail = [string]$check.Detail
            if ($detail.Length -gt 600) { $detail = $detail.Substring(0, 600) + "..." }
            $lblStatus.Text = "Đã tải lên nhưng chưa xác minh được file trên Cloud."
            [System.Windows.Forms.MessageBox]::Show("rclone báo tải lên thành công nhưng chưa xác minh được file trên Cloud.`r`n`r`nChi tiết: $detail", "Cần kiểm tra", "OK", "Warning") | Out-Null
        }
    } else {
        $detail = ([string]$res.StdErr).Trim()
        if (-not $detail) { $detail = ([string]$res.StdOut).Trim() }
        if ($detail.Length -gt 600) { $detail = $detail.Substring(0, 600) + "..." }
        $lblStatus.Text = "Tải vact.db lên $label gặp lỗi (mã $($res.ExitCode))."
        [System.Windows.Forms.MessageBox]::Show("Không tải được vact.db lên $label (mã $($res.ExitCode)).`r`n`r`nChi tiết: $detail", "Lỗi tải lên Cloud", "OK", "Error") | Out-Null
    }
    Refresh-UI
}

function Test-RemoteFilePresent([string]$RemotePath) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $RcloneExe
    $psi.Arguments = "--config `"$RcloneConf`" lsjson --stat `"$RemotePath`""
    $psi.WorkingDirectory = $WebDir
    $psi.CreateNoWindow = $true
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    try {
        $p = [System.Diagnostics.Process]::Start($psi)
        $stdout = $p.StandardOutput.ReadToEnd()
        $stderr = $p.StandardError.ReadToEnd()
        $p.WaitForExit()
    } catch {
        return [pscustomobject]@{ Exists = $false; IsError = $true; ExitCode = -1; Detail = $_.Exception.Message; Path = $RemotePath }
    }

    $exists = $false
    if ($p.ExitCode -eq 0) {
        try {
            $info = $stdout | ConvertFrom-Json
            if ($info -and ($info.IsDir -ne $true)) { $exists = $true }
        } catch {}
    }

    $detail = $stderr.Trim()
    if (-not $detail) { $detail = $stdout.Trim() }
    $isError = (-not $exists) -and ($p.ExitCode -ne 3) -and ($p.ExitCode -ne 4) -and ($detail -notmatch 'not found|does not exist|doesn''t exist')

    return [pscustomobject]@{
        Exists   = $exists
        IsError  = $isError
        ExitCode = $p.ExitCode
        Detail   = $detail
        Path     = $RemotePath
    }
}

function Test-DriveDataPresent {
    $primary = Get-CloudRemotePath 'vact.db'
    $res = Test-RemoteFilePresent $primary
    if ($res.Exists) { return $res }
    if (-not $res.IsError) {
        $remote = Get-RcloneRemoteName $script:StorageMode
        $legacy = "${remote}:vact.db"
        if ($legacy -ne $primary) {
            $legacyRes = Test-RemoteFilePresent $legacy
            if ($legacyRes.Exists) {
                $legacyRes.Detail = "Tìm thấy vact.db ở vị trí cũ: $legacy"
                return $legacyRes
            }
        }
    }
    return $res
}

function Show-DriveDataDialog {
    param([bool]$IsError, [string]$Detail)

    $label = Get-StorageLabel $script:StorageMode
    $remoteDb = Get-CloudRemotePath 'vact.db'

    $dlg = New-Object System.Windows.Forms.Form
    $dlg.Text = if ($IsError) { "Không kiểm tra được dữ liệu $label" } else { "Chưa có dữ liệu trên $label" }
    $dlg.ClientSize = New-Object System.Drawing.Size(540, 290)
    $dlg.StartPosition = "CenterParent"
    $dlg.FormBorderStyle = "FixedDialog"
    $dlg.MaximizeBox = $false
    $dlg.MinimizeBox = $false
    $dlg.Font = $form.Font
    $dlg.BackColor = [System.Drawing.Color]::FromArgb(243, 247, 243)

    $lblHead = New-Object System.Windows.Forms.Label
    $lblHead.Text = if ($IsError) { "Không kiểm tra được dữ liệu Cloud" } else { "Chưa có dữ liệu trên Cloud" }
    $lblHead.Font = New-Object System.Drawing.Font($uiFontName, 11.5, [System.Drawing.FontStyle]::Bold)
    $lblHead.ForeColor = [System.Drawing.Color]::FromArgb(15, 23, 42)
    $lblHead.Location = New-Object System.Drawing.Point(16, 14)
    $lblHead.Size = New-Object System.Drawing.Size(500, 28)
    $dlg.Controls.Add($lblHead)

    $lblMsg = New-Object System.Windows.Forms.Label
    if ($IsError) {
        $lblMsg.Text = "Không thể kiểm tra file vact.db trên $label.`r`n`r`nBạn có thể chạy tiếp (web sẽ dùng hoặc tạo database local) hoặc dừng lại để kiểm tra kết nối / tài khoản $label."
    } else {
        $lblMsg.Text = "Chưa tìm thấy $remoteDb.`r`n`r`nChạy tiếp: web khởi động và tự tạo database mới nếu chưa có.`r`nDừng lại: để kiểm tra Cloud. Nếu bạn đã có file vact.db trên máy, hãy dừng lại rồi bấm 'Đẩy vact.db lên Cloud'."
    }
    $lblMsg.Location = New-Object System.Drawing.Point(16, 46)
    $lblMsg.Size = New-Object System.Drawing.Size(500, 88)
    $dlg.Controls.Add($lblMsg)

    if ($Detail) {
        $lblDetail = New-Object System.Windows.Forms.Label
        $lblDetail.Text = "Chi tiết: $Detail"
        $lblDetail.ForeColor = [System.Drawing.Color]::FromArgb(185, 28, 28)
        $lblDetail.Location = New-Object System.Drawing.Point(16, 138)
        $lblDetail.Size = New-Object System.Drawing.Size(500, 60)
        $dlg.Controls.Add($lblDetail)
    }

    $btnContinue = New-Object System.Windows.Forms.Button
    $btnContinue.Text = "Chạy tiếp (dùng/tạo DB trên máy)"
    $btnContinue.Location = New-Object System.Drawing.Point(16, 218)
    $btnContinue.Size = New-Object System.Drawing.Size(250, 40)
    $btnContinue.Font = New-Object System.Drawing.Font($uiFontName, 9.5, [System.Drawing.FontStyle]::Bold)
    Set-FlatButton $btnContinue ([System.Drawing.Color]::FromArgb(40, 118, 75)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::FromArgb(31, 95, 60)) ([System.Drawing.Color]::FromArgb(23, 75, 47))
    $btnContinue.DialogResult = [System.Windows.Forms.DialogResult]::Yes
    $dlg.Controls.Add($btnContinue)

    $btnStop = New-Object System.Windows.Forms.Button
    $btnStop.Text = "Dừng lại để kiểm tra"
    $btnStop.Location = New-Object System.Drawing.Point(274, 218)
    $btnStop.Size = New-Object System.Drawing.Size(250, 40)
    $btnStop.Font = New-Object System.Drawing.Font($uiFontName, 9.5, [System.Drawing.FontStyle]::Bold)
    Set-FlatButton $btnStop ([System.Drawing.Color]::FromArgb(245, 248, 245)) ([System.Drawing.Color]::FromArgb(51, 65, 85)) ([System.Drawing.Color]::FromArgb(217, 227, 219)) ([System.Drawing.Color]::FromArgb(189, 207, 193))
    $btnStop.DialogResult = [System.Windows.Forms.DialogResult]::No
    $dlg.Controls.Add($btnStop)

    $dlg.AcceptButton = $btnStop
    $dlg.CancelButton = $btnStop
    $result = $dlg.ShowDialog($form)
    $dlg.Dispose()
    return ($result -eq [System.Windows.Forms.DialogResult]::Yes)
}

function Invoke-SqliteCheckpoint([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return $false }
    $py = Get-PythonExe
    if (-not $py) { return $false }
    $code = "import sqlite3,sys;c=sqlite3.connect(sys.argv[1],timeout=10);c.execute('PRAGMA wal_checkpoint(TRUNCATE)');c.close()"
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $py
    $psi.Arguments = "-c `"$code`" `"$Path`""
    $psi.WorkingDirectory = $WebDir
    $psi.CreateNoWindow = $true
    $psi.UseShellExecute = $false
    try {
        $p = [System.Diagnostics.Process]::Start($psi)
        $p.WaitForExit()
        return ($p.ExitCode -eq 0)
    } catch {
        return $false
    }
}

function Remove-SqliteWalFiles([string]$Path) {
    foreach ($suffix in @('-wal', '-shm')) {
        $f = "$Path$suffix"
        if (Test-Path -LiteralPath $f) {
            Remove-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue
        }
    }
}

function Get-LogTail([int]$MaxChars = 2200) {
    if (-not (Test-Path -LiteralPath $LogFile)) { return "" }
    try {
        $txt = [string](Get-Content -LiteralPath $LogFile -Raw -Encoding UTF8 -ErrorAction SilentlyContinue)
        $txt = $txt.Trim()
        if (-not $txt) { return "" }
        if ($txt.Length -gt $MaxChars) { $txt = "..." + $txt.Substring($txt.Length - $MaxChars) }
        return $txt
    } catch {
        return ""
    }
}

function Show-ServerFailure([int]$Code) {
    $tail = Get-LogTail 2200
    $msg = "Máy chủ Web thoát ngay sau khi khởi động (mã $Code).`r`n`r`n"
    if ($tail) {
        $msg += "Chi tiết cuối file log:`r`n$tail`r`n`r`n"
    } else {
        $msg += "Không đọc được nội dung log.`r`n`r`n"
    }
    $msg += "File log đầy đủ: $LogFile"
    [System.Windows.Forms.MessageBox]::Show($msg, "Máy chủ Web không khởi động được", "OK", "Error") | Out-Null
}

function Test-ServerResponding {
    try {
        $req = [System.Net.HttpWebRequest]::Create('http://127.0.0.1:8000/')
        $req.Timeout = 1200
        $req.ReadWriteTimeout = 1200
        $req.AllowAutoRedirect = $false
        $req.Proxy = $null
        $resp = $req.GetResponse()
        $resp.Close()
        return $true
    } catch [System.Net.WebException] {
        if ($_.Exception.Response) { return $true }
        return $false
    } catch {
        return $false
    }
}

function Wait-ServerReady([int]$TimeoutSec = 60) {
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $nextLabel = 0
    while ($sw.Elapsed.TotalSeconds -lt $TimeoutSec) {
        if ($script:CancelRequested) { return 'cancelled' }
        if ($null -eq $script:ServerProc) { return 'stopped' }
        if ($script:ServerProc.HasExited) { return 'exited' }
        if (Test-ServerResponding) { return 'ready' }
        if ($sw.Elapsed.TotalSeconds -ge $nextLabel) {
            $lblStatus.Text = "Đang đợi máy chủ Web sẵn sàng... ($([int]$sw.Elapsed.TotalSeconds)s)"
            $nextLabel = [int]$sw.Elapsed.TotalSeconds + 1
        }
        [System.Windows.Forms.Application]::DoEvents()
        Start-Sleep -Milliseconds 250
    }
    return 'timeout'
}

$btnStart.Add_Click({
    $py = Get-PythonExe
    if (-not $py) { return }
    $script:IsBusy = $true
    $script:CancelRequested = $false
    Refresh-UI
    $progress.Style = "Marquee"

    $mode = $script:StorageMode
    $label = Get-StorageLabel $mode

    if (($mode -ne 'local') -and (-not (Test-DriveReady))) {
        $go = [System.Windows.Forms.MessageBox]::Show(
            "Chưa đăng nhập $label.`r`n`r`nTiếp tục chỉ lưu dữ liệu trên máy này (không đồng bộ Cloud)?",
            "Chưa đăng nhập Cloud", "YesNo", "Warning")
        if ($go -ne [System.Windows.Forms.DialogResult]::Yes) {
            $progress.Style = "Continuous"
            $progress.Value = 0
            $script:IsBusy = $false
            $lblStatus.Text = "Đã hủy khởi động. Hãy đăng nhập $label trước."
            Refresh-UI
            return
        }
    }

    if (Test-DriveReady) {
        $remoteDb = Get-CloudRemotePath 'vact.db'
        $lblStatus.Text = "Đang kiểm tra dữ liệu trên $label..."
        [System.Windows.Forms.Application]::DoEvents()
        $driveData = Test-DriveDataPresent
        if (-not $driveData.Exists) {
            if (-not (Show-DriveDataDialog $driveData.IsError $driveData.Detail)) {
                $progress.Style = "Continuous"
                $progress.Value = 0
                $script:IsBusy = $false
                $lblStatus.Text = "Đã dừng khởi động để kiểm tra $label."
                Refresh-UI
                return
            }
            $lblStatus.Text = "Bỏ qua dữ liệu Cloud. Web sẽ tự tạo database mới nếu chưa có..."
            [System.Windows.Forms.Application]::DoEvents()
        } else {
            if (Test-Path $DbFile) { $null = Invoke-SqliteCheckpoint $DbFile }
            $pullSource = [string]$driveData.Path
            if (-not $pullSource) { $pullSource = $remoteDb }
            if ($pullSource -ne $remoteDb) {
                $lblStatus.Text = "Đang kéo vact.db từ vị trí cũ ($pullSource)..."
            } else {
                $lblStatus.Text = "Đang kéo vact.db mới nhất từ $label..."
            }
            [System.Windows.Forms.Application]::DoEvents()
            $tmpDb = "$DbFile.pull"
            if (Test-Path -LiteralPath $tmpDb) { Remove-Item -LiteralPath $tmpDb -Force -ErrorAction SilentlyContinue }
            $pullCode = Run-RcloneSync "copyto `"$pullSource`" `"$tmpDb`""
            $pullOk = $false
            if (($pullCode -eq 0) -and (Test-Path -LiteralPath $tmpDb) -and ((Get-Item -LiteralPath $tmpDb).Length -gt 0)) {
                Remove-SqliteWalFiles $DbFile
                try {
                    if (Test-Path -LiteralPath $DbFile) {
                        Copy-Item -LiteralPath $DbFile -Destination "$DbFile.prev" -Force -ErrorAction SilentlyContinue
                    }
                    Move-Item -LiteralPath $tmpDb -Destination $DbFile -Force
                    $pullOk = $true
                } catch {
                    $pullCode = -1
                }
            }
            if (-not $pullOk) {
                if (Test-Path -LiteralPath $tmpDb) { Remove-Item -LiteralPath $tmpDb -Force -ErrorAction SilentlyContinue }
                $lblStatus.Text = "Kéo dữ liệu $label gặp lỗi (mã $pullCode), vẫn tiếp tục khởi động với dữ liệu trên máy..."
                [System.Windows.Forms.Application]::DoEvents()
            }
        }
    }

    if ($script:CancelRequested) { return }
    $lblStatus.Text = "Đang khởi động máy chủ Web..."
    [System.Windows.Forms.Application]::DoEvents()
    if ($script:CancelRequested) { return }

    $runCode = "import os,sys;sys.path.insert(0,os.getcwd());log=open(sys.argv[1],'w',encoding='utf-8',errors='replace',buffering=1);sys.stdout=log;sys.stderr=log;import uvicorn;uvicorn.run('app:app',host='0.0.0.0',port=8000)"
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $py
    $psi.Arguments = "-c `"$runCode`" `"$LogFile`""
    $psi.WorkingDirectory = $WebDir
    $psi.CreateNoWindow = $true
    $psi.UseShellExecute = $false
    $script:ServerProc = [System.Diagnostics.Process]::Start($psi)

    $lblStatus.Text = "Đang đợi máy chủ Web sẵn sàng..."
    [System.Windows.Forms.Application]::DoEvents()
    $ready = Wait-ServerReady 60

    if ($form.IsDisposed) { return }
    if ($ready -eq 'cancelled' -or $script:CancelRequested) { return }
    if ($ready -eq 'stopped') {
        $script:IsBusy = $false
        return
    }

    $progress.Style = "Continuous"
    $progress.Value = 100
    $script:IsBusy = $false

    if ($ready -eq 'exited') {
        $code = 0
        if ($null -ne $script:ServerProc) { $code = $script:ServerProc.ExitCode }
        $lblStatus.Text = "Máy chủ Web thoát bất thường (mã $code).`r`nXem log: $LogFile"
        $script:ServerProc = $null
        Refresh-UI
        Show-ServerFailure $code
        return
    }

    if ($ready -ne 'ready') {
        $lblStatus.Text = "Máy chủ chưa phản hồi sau 60 giây. Xem log: $LogFile"
        Refresh-UI
        [System.Windows.Forms.MessageBox]::Show("Máy chủ Web chưa phản hồi sau 60 giây.`r`n`r`nBạn có thể bấm 'Mở Web' để thử lại, hoặc xem log:`r`n$LogFile", "Máy chủ chưa sẵn sàng", "OK", "Warning") | Out-Null
        return
    }

    Update-AddressDisplay $true
    if ($script:StorageMode -eq 'local') {
        $lblStatus.Text = "Máy chủ Web đang chạy (Local)! Bấm 'Tắt Web' khi dùng xong."
    } else {
        $lblStatus.Text = "Máy chủ Web đang chạy! Bấm 'Tắt Web & Lưu lên Cloud' khi dùng xong."
    }
    Start-Process "http://127.0.0.1:8000"
    Refresh-UI
})

function Stop-ServerAndPush {
    if ($null -ne $script:ServerProc -and (-not $script:ServerProc.HasExited)) {
        $lblStatus.Text = "Đang dừng máy chủ Web..."
        [System.Windows.Forms.Application]::DoEvents()
        $stopped = $false
        try {
            Start-Process -FilePath "taskkill.exe" -ArgumentList "/PID $($script:ServerProc.Id) /T /F" -WindowStyle Hidden -Wait | Out-Null
            $stopped = $script:ServerProc.WaitForExit(5000)
        } catch {}
        if (-not $stopped -and -not $script:ServerProc.HasExited) {
            # Still running: pushing now would upload a stale/inconsistent DB.
            $lblStatus.Text = "Chưa dừng được máy chủ Web, chưa đẩy dữ liệu lên Cloud."
            [System.Windows.Forms.MessageBox]::Show("Chưa dừng được máy chủ Web nên chưa đẩy vact.db lên Cloud.`r`n`r`nHãy bấm 'Tắt Web' lại để thử tiếp. Dữ liệu vẫn còn trên máy này.", "Chưa tắt được Web", "OK", "Warning") | Out-Null
            Refresh-UI
            return
        }
        $script:ServerProc = $null
    }

    $label = Get-StorageLabel $script:StorageMode
    if ($script:StorageMode -eq 'local') {
        $progress.Style = "Continuous"
        $progress.Value = 0
        $lblStatus.Text = "Đã tắt máy chủ Web."
    } elseif (-not (Test-DriveReady)) {
        # Never silently skip the upload: say so, and how to push afterwards.
        $progress.Style = "Continuous"
        $progress.Value = 0
        $lblStatus.Text = "Đã tắt máy chủ Web nhưng CHƯA đẩy lên Cloud (chưa đăng nhập $label)."
        [System.Windows.Forms.MessageBox]::Show("Đã tắt Web nhưng chưa đẩy vact.db lên $label vì chưa đăng nhập Cloud.`r`n`r`nHãy đăng nhập ở bước 2 rồi bấm 'Đẩy vact.db lên Cloud'. Dữ liệu vẫn còn trên máy này.", "Chưa đẩy lên Cloud", "OK", "Warning") | Out-Null
    } elseif (-not (Test-Path -LiteralPath $DbFile)) {
        $progress.Style = "Continuous"
        $progress.Value = 0
        $lblStatus.Text = "Đã tắt máy chủ Web nhưng không tìm thấy vact.db để đẩy lên Cloud."
        [System.Windows.Forms.MessageBox]::Show("Đã tắt Web nhưng không tìm thấy file:`r`n$DbFile`r`n`r`nNên chưa đẩy được lên $label. Hãy kiểm tra lại thư mục cài đặt.", "Không tìm thấy vact.db", "OK", "Error") | Out-Null
    } else {
        $remoteDb = Get-CloudRemotePath 'vact.db'
        $progress.Style = "Marquee"
        $lblStatus.Text = "Đang gộp dữ liệu (SQLite WAL) trước khi tải lên $label..."
        [System.Windows.Forms.Application]::DoEvents()

        $checkpointOk = Invoke-SqliteCheckpoint $DbFile
        $walPath = "$DbFile-wal"
        $walLeft = (Test-Path -LiteralPath $walPath) -and ((Get-Item -LiteralPath $walPath).Length -gt 0)

        $lblStatus.Text = "Đang đẩy vact.db lên $label..."
        [System.Windows.Forms.Application]::DoEvents()
        $res = Run-RcloneCapture "copyto `"$DbFile`" `"$remoteDb`""
        $progress.Style = "Continuous"
        $progress.Value = 0

        if ($res.ExitCode -ne 0) {
            $detail = ([string]$res.StdErr).Trim()
            if (-not $detail) { $detail = ([string]$res.StdOut).Trim() }
            if ($detail.Length -gt 600) { $detail = $detail.Substring(0, 600) + "..." }
            $lblStatus.Text = "Đã tắt máy chủ nhưng đồng bộ $label gặp lỗi (mã $($res.ExitCode)). Dữ liệu vẫn còn trên máy."
            [System.Windows.Forms.MessageBox]::Show("Không đẩy được vact.db lên $label (mã $($res.ExitCode)).`r`n`r`nChi tiết: $detail`r`n`r`nDữ liệu vẫn còn trên máy. Hãy kiểm tra đăng nhập Cloud rồi bấm 'Đẩy vact.db lên Cloud' để thử lại.", "Lỗi đẩy lên Cloud", "OK", "Error") | Out-Null
        } else {
            $check = Test-RemoteFilePresent $remoteDb
            if (-not $check.Exists) {
                $detail = [string]$check.Detail
                if ($detail.Length -gt 600) { $detail = $detail.Substring(0, 600) + "..." }
                $lblStatus.Text = "Đã tắt máy chủ, rclone báo đã đẩy nhưng chưa xác minh được file trên $label."
                [System.Windows.Forms.MessageBox]::Show("rclone báo đã tải vact.db lên $label nhưng chưa xác minh được file trên Cloud.`r`n`r`nChi tiết: $detail`r`n`r`nHãy kiểm tra lại trên $label trước khi dùng dữ liệu ở máy khác.", "Cần kiểm tra", "OK", "Warning") | Out-Null
            } elseif ($walLeft) {
                $lblStatus.Text = "Đã đẩy vact.db lên $label, nhưng WAL còn dữ liệu chưa gộp - nên kiểm tra lại."
            } elseif (-not $checkpointOk) {
                $lblStatus.Text = "Đã đẩy vact.db lên $label, nhưng không gộp được WAL - hãy kiểm tra lại dữ liệu."
            } else {
                $lblStatus.Text = "Đã tắt máy chủ và đồng bộ vact.db lên $label!"
            }
        }
    }
    Update-AddressDisplay $false
    Refresh-UI
}

$btnStop.Add_Click({ Stop-ServerAndPush })
$btnOpenBrowser.Add_Click({ Start-Process "http://127.0.0.1:8000" })
$btnUpload.Add_Click({ Push-DbToDrive })

$form.Add_FormClosing({
    if ($null -ne $script:ServerProc -and (-not $script:ServerProc.HasExited)) {
        Stop-ServerAndPush
    }
    if ($null -ne $script:OAuthProc -and (-not $script:OAuthProc.HasExited)) {
        try { $script:OAuthProc.Kill() } catch {}
    }
})

$form.AutoScroll = $false

Update-AddressDisplay $false
Refresh-UI
Ensure-DesktopShortcut
[void]$form.ShowDialog()