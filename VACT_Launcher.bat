@echo off
set "VACT_SELF=%~f0"
start "" powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "$c=(Get-Content -LiteralPath $env:VACT_SELF -Raw -Encoding UTF8) -split '(?m)^###PS_START###\r?\n',2; Invoke-Expression $c[1]"
exit /b
###PS_START###
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.IO.Compression.FileSystem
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
$EnvFile    = Join-Path $WebDir ".env"
$DbFile     = Join-Path $WebDir "vact.db"
$LogFile    = Join-Path $AppRoot "vact_server.log"

$script:ServerProc = $null
$script:OAuthProc  = $null
$script:IsBusy     = $false

function Get-PythonExe {
    $preferred = Join-Path $PyRoot "python-3.14.10-embed-amd64\python.exe"
    if (Test-Path $preferred) { return $preferred }
    $found = Get-ChildItem -Path $PyRoot -Filter "python.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { return $found.FullName }
    return $null
}

function Test-DriveReady {
    if (-not (Test-Path $RcloneExe) -or -not (Test-Path $RcloneConf)) { return $false }
    $txt = Get-Content -LiteralPath $RcloneConf -Raw -ErrorAction SilentlyContinue
    return ($txt -match '\[gdrive\]')
}

function Get-LanUrls {
    $urls = @("http://127.0.0.1:8000")
    try {
        $ips = [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
            Where-Object { $_.OperationalStatus -eq 'Up' -and $_.NetworkInterfaceType -ne 'Loopback' } |
            ForEach-Object { $_.GetIPProperties().UnicastAddresses } |
            Where-Object { $_.Address.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetwork } |
            Select-Object -ExpandProperty Address
        foreach ($ip in $ips) {
            $s = $ip.ToString()
            if ($s -notlike "169.254.*") {
                $urls += "http://${s}:8000"
            }
        }
    } catch {}
    return ($urls -join "  |  ")
}

# --- UI Setup ---
$form = New-Object System.Windows.Forms.Form
$form.Text = "V-ACT Portable Launcher"
$form.Size = New-Object System.Drawing.Size(540, 560)
$form.StartPosition = "CenterScreen"
$form.FormBorderStyle = "FixedDialog"
$form.MaximizeBox = $false
$form.BackColor = [System.Drawing.Color]::FromArgb(248, 250, 252)
$form.Font = New-Object System.Drawing.Font("Segoe UI", 9.5)

$lblTitle = New-Object System.Windows.Forms.Label
$lblTitle.Text = "V-ACT Web Portable & Google Drive Sync"
$lblTitle.Font = New-Object System.Drawing.Font("Segoe UI", 13, [System.Drawing.FontStyle]::Bold)
$lblTitle.ForeColor = [System.Drawing.Color]::FromArgb(15, 23, 42)
$lblTitle.Location = New-Object System.Drawing.Point(20, 16)
$lblTitle.Size = New-Object System.Drawing.Size(490, 28)
$form.Controls.Add($lblTitle)

$lblSub = New-Object System.Windows.Forms.Label
$lblSub.Text = "Thư mục cài đặt: $AppRoot"
$lblSub.ForeColor = [System.Drawing.Color]::FromArgb(100, 116, 139)
$lblSub.Font = New-Object System.Drawing.Font("Segoe UI", 8.5)
$lblSub.Location = New-Object System.Drawing.Point(20, 46)
$lblSub.Size = New-Object System.Drawing.Size(490, 20)
$form.Controls.Add($lblSub)

# Status Group
$grpStatus = New-Object System.Windows.Forms.GroupBox
$grpStatus.Text = "Trạng thái hệ thống"
$grpStatus.Location = New-Object System.Drawing.Point(20, 74)
$grpStatus.Size = New-Object System.Drawing.Size(485, 105)
$form.Controls.Add($grpStatus)

$lblEnvStat = New-Object System.Windows.Forms.Label
$lblEnvStat.Location = New-Object System.Drawing.Point(14, 24)
$lblEnvStat.Size = New-Object System.Drawing.Size(455, 22)
$grpStatus.Controls.Add($lblEnvStat)

$lblDriveStat = New-Object System.Windows.Forms.Label
$lblDriveStat.Location = New-Object System.Drawing.Point(14, 48)
$lblDriveStat.Size = New-Object System.Drawing.Size(455, 22)
$grpStatus.Controls.Add($lblDriveStat)

$lblPassStat = New-Object System.Windows.Forms.Label
$lblPassStat.Location = New-Object System.Drawing.Point(14, 72)
$lblPassStat.Size = New-Object System.Drawing.Size(455, 22)
$grpStatus.Controls.Add($lblPassStat)

# Setup Buttons
$grpSetup = New-Object System.Windows.Forms.GroupBox
$grpSetup.Text = "Thiết lập lần đầu"
$grpSetup.Location = New-Object System.Drawing.Point(20, 188)
$grpSetup.Size = New-Object System.Drawing.Size(485, 128)
$form.Controls.Add($grpSetup)

$btnInstall = New-Object System.Windows.Forms.Button
$btnInstall.Text = "1. Tải Python, Web & Rclone"
$btnInstall.Location = New-Object System.Drawing.Point(14, 26)
$btnInstall.Size = New-Object System.Drawing.Size(222, 38)
$btnInstall.FlatStyle = "Flat"
$btnInstall.BackColor = [System.Drawing.Color]::White
$grpSetup.Controls.Add($btnInstall)

$btnDrive = New-Object System.Windows.Forms.Button
$btnDrive.Text = "2. Đăng nhập Google Drive"
$btnDrive.Location = New-Object System.Drawing.Point(248, 26)
$btnDrive.Size = New-Object System.Drawing.Size(222, 38)
$btnDrive.FlatStyle = "Flat"
$btnDrive.BackColor = [System.Drawing.Color]::White
$grpSetup.Controls.Add($btnDrive)

$btnPass = New-Object System.Windows.Forms.Button
$btnPass.Text = "3. Đặt mật khẩu Web (.env)"
$btnPass.Location = New-Object System.Drawing.Point(14, 74)
$btnPass.Size = New-Object System.Drawing.Size(456, 38)
$btnPass.FlatStyle = "Flat"
$btnPass.BackColor = [System.Drawing.Color]::White
$grpSetup.Controls.Add($btnPass)

# Control Group
$grpRun = New-Object System.Windows.Forms.GroupBox
$grpRun.Text = "Điều khiển Web & Đồng bộ Drive"
$grpRun.Location = New-Object System.Drawing.Point(20, 326)
$grpRun.Size = New-Object System.Drawing.Size(485, 132)
$form.Controls.Add($grpRun)

$btnStart = New-Object System.Windows.Forms.Button
$btnStart.Text = "Bật Web & Kéo dữ liệu Drive"
$btnStart.Location = New-Object System.Drawing.Point(14, 26)
$btnStart.Size = New-Object System.Drawing.Size(222, 42)
$btnStart.FlatStyle = "Flat"
$btnStart.BackColor = [System.Drawing.Color]::FromArgb(37, 99, 235)
$btnStart.ForeColor = [System.Drawing.Color]::White
$btnStart.Font = New-Object System.Drawing.Font("Segoe UI", 9.5, [System.Drawing.FontStyle]::Bold)
$grpRun.Controls.Add($btnStart)

$btnStop = New-Object System.Windows.Forms.Button
$btnStop.Text = "Tắt Web & Lưu lên Drive"
$btnStop.Location = New-Object System.Drawing.Point(248, 26)
$btnStop.Size = New-Object System.Drawing.Size(145, 42)
$btnStop.FlatStyle = "Flat"
$btnStop.BackColor = [System.Drawing.Color]::FromArgb(220, 38, 38)
$btnStop.ForeColor = [System.Drawing.Color]::White
$btnStop.Font = New-Object System.Drawing.Font("Segoe UI", 9, [System.Drawing.FontStyle]::Bold)
$btnStop.Enabled = $false
$grpRun.Controls.Add($btnStop)

$btnOpenBrowser = New-Object System.Windows.Forms.Button
$btnOpenBrowser.Text = "Mở Web"
$btnOpenBrowser.Location = New-Object System.Drawing.Point(400, 26)
$btnOpenBrowser.Size = New-Object System.Drawing.Size(70, 42)
$btnOpenBrowser.FlatStyle = "Flat"
$btnOpenBrowser.BackColor = [System.Drawing.Color]::White
$btnOpenBrowser.Enabled = $false
$grpRun.Controls.Add($btnOpenBrowser)

$txtUrls = New-Object System.Windows.Forms.TextBox
$txtUrls.ReadOnly = $true
$txtUrls.Text = "Địa chỉ LAN sẽ hiện ở đây khi bật server..."
$txtUrls.Location = New-Object System.Drawing.Point(14, 82)
$txtUrls.Size = New-Object System.Drawing.Size(456, 26)
$txtUrls.BackColor = [System.Drawing.Color]::FromArgb(241, 245, 249)
$grpRun.Controls.Add($txtUrls)

# Progress & Log Footer
$progress = New-Object System.Windows.Forms.ProgressBar
$progress.Location = New-Object System.Drawing.Point(20, 468)
$progress.Size = New-Object System.Drawing.Size(485, 14)
$progress.Style = "Continuous"
$form.Controls.Add($progress)

$lblStatus = New-Object System.Windows.Forms.Label
$lblStatus.Text = "Sẵn sàng."
$lblStatus.ForeColor = [System.Drawing.Color]::FromArgb(51, 65, 85)
$lblStatus.Location = New-Object System.Drawing.Point(20, 488)
$lblStatus.Size = New-Object System.Drawing.Size(485, 24)
$form.Controls.Add($lblStatus)

function Refresh-UI {
    $envOk   = ($null -ne (Get-PythonExe)) -and (Test-Path (Join-Path $WebDir "app.py")) -and (Test-Path $RcloneExe)
    $driveOk = Test-DriveReady
    $passOk  = Test-Path $EnvFile
    $running = ($null -ne $script:ServerProc) -and (-not $script:ServerProc.HasExited)

    if ($envOk) {
        $lblEnvStat.Text = "● Môi trường (Python, Web, Rclone): Đã sẵn sàng"
        $lblEnvStat.ForeColor = [System.Drawing.Color]::FromArgb(22, 163, 74)
        $btnInstall.Text = "1. Cập nhật / Tải lại từ Repo"
    } else {
        $lblEnvStat.Text = "○ Môi trường (Python, Web, Rclone): Chưa cài đặt"
        $lblEnvStat.ForeColor = [System.Drawing.Color]::FromArgb(217, 119, 6)
        $btnInstall.Text = "1. Tải Python, Web & Rclone"
    }

    if ($driveOk) {
        $lblDriveStat.Text = "● Google Drive: Đã kết nối (scope: drive.file)"
        $lblDriveStat.ForeColor = [System.Drawing.Color]::FromArgb(22, 163, 74)
        $btnDrive.Text = "2. Đổi tài khoản Google Drive"
    } else {
        $lblDriveStat.Text = "○ Google Drive: Chưa đăng nhập"
        $lblDriveStat.ForeColor = [System.Drawing.Color]::FromArgb(217, 119, 6)
        $btnDrive.Text = "2. Đăng nhập Google Drive"
    }

    if ($passOk) {
        $lblPassStat.Text = "● Cấu hình mật khẩu (.env): Đã thiết lập"
        $lblPassStat.ForeColor = [System.Drawing.Color]::FromArgb(22, 163, 74)
        $btnPass.Text = "3. Đổi mật khẩu Web (.env)"
    } else {
        $lblPassStat.Text = "○ Cấu hình mật khẩu (.env): Chưa thiết lập"
        $lblPassStat.ForeColor = [System.Drawing.Color]::FromArgb(217, 119, 6)
        $btnPass.Text = "3. Đặt mật khẩu Web (.env)"
    }

    $btnInstall.Enabled     = (-not $script:IsBusy) -and (-not $running)
    $btnDrive.Enabled       = (-not $script:IsBusy) -and (-not $running) -and (Test-Path $RcloneExe)
    $btnPass.Enabled        = (-not $script:IsBusy) -and (-not $running) -and (Test-Path $WebDir)
    $btnStart.Enabled       = (-not $script:IsBusy) -and (-not $running) -and $envOk -and $passOk
    $btnStop.Enabled        = (-not $script:IsBusy) -and $running
    $btnOpenBrowser.Enabled = $running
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
    $dlg.Size = New-Object System.Drawing.Size(380, 230)
    $dlg.StartPosition = "CenterParent"
    $dlg.FormBorderStyle = "FixedDialog"
    $dlg.MaximizeBox = $false
    $dlg.MinimizeBox = $false
    $dlg.Font = $form.Font

    $l1 = New-Object System.Windows.Forms.Label
    $l1.Text = "Mật khẩu cổng Web (tối thiểu 5 ký tự):"
    $l1.Location = New-Object System.Drawing.Point(16, 16)
    $l1.Size = New-Object System.Drawing.Size(330, 20)
    $dlg.Controls.Add($l1)

    $t1 = New-Object System.Windows.Forms.TextBox
    $t1.UseSystemPasswordChar = $true
    $t1.Location = New-Object System.Drawing.Point(16, 38)
    $t1.Size = New-Object System.Drawing.Size(330, 26)
    $dlg.Controls.Add($t1)

    $l2 = New-Object System.Windows.Forms.Label
    $l2.Text = "Mật khẩu Admin (tối thiểu 5 ký tự):"
    $l2.Location = New-Object System.Drawing.Point(16, 76)
    $l2.Size = New-Object System.Drawing.Size(330, 20)
    $dlg.Controls.Add($l2)

    $t2 = New-Object System.Windows.Forms.TextBox
    $t2.UseSystemPasswordChar = $true
    $t2.Location = New-Object System.Drawing.Point(16, 98)
    $t2.Size = New-Object System.Drawing.Size(330, 26)
    $dlg.Controls.Add($t2)

    $btnOk = New-Object System.Windows.Forms.Button
    $btnOk.Text = "Lưu cấu hình"
    $btnOk.Location = New-Object System.Drawing.Point(16, 140)
    $btnOk.Size = New-Object System.Drawing.Size(330, 36)
    $btnOk.BackColor = [System.Drawing.Color]::FromArgb(37, 99, 235)
    $btnOk.ForeColor = [System.Drawing.Color]::White
    $btnOk.FlatStyle = "Flat"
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

        # Copy self into AppRoot & create Desktop shortcut if running outside AppRoot
        $selfInRoot = Join-Path $AppRoot "VACT_Launcher.bat"
        if ($SelfPath -ne $selfInRoot) {
            Copy-Item -LiteralPath $SelfPath -Destination $selfInRoot -Force
        }
        try {
            $ws = New-Object -ComObject WScript.Shell
            $lnk = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "V-ACT Web.lnk"))
            $lnk.TargetPath = $selfInRoot
            $lnk.WorkingDirectory = $AppRoot
            $lnk.Description = "V-ACT Web Portable & Google Drive Sync"
            $lnk.Save()
        } catch {}
    } finally {
        Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

# --- Button 1: Download & Install ---
$btnInstall.Add_Click({
    $script:IsBusy = $true
    Refresh-UI
    $progress.Style = "Continuous"
    $progress.Value = 0
    $lblStatus.Text = "Đang tải mã nguồn & Python Embeddable từ GitHub..."

    # Dung scope script de cac event handler long nhau (DownloadFileCompleted)
    # van doc duoc duong dan tam; bien local cua Add_Click khong duoc truyen vao.
    $script:tmpRepo = Join-Path ([System.IO.Path]::GetTempPath()) "vact_repo.zip"
    $script:tmpRc   = Join-Path ([System.IO.Path]::GetTempPath()) "vact_rclone.zip"

    $wc = New-Object System.Net.WebClient
    $wc.Headers.Add("User-Agent", "VACT-Launcher/1.0")
    $wc.Add_DownloadProgressChanged({
        param($s, $e)
        if ($e.ProgressPercentage -gt 0 -and $e.ProgressPercentage -le 100) {
            $progress.Value = [int]($e.ProgressPercentage * 0.7)
        } else {
            $mb = [math]::Round($e.BytesReceived / 1MB, 1)
            $lblStatus.Text = "Đang tải gói GitHub... ($mb MB)"
        }
    })
    $wc.Add_DownloadFileCompleted({
        param($s, $e)
        if ($e.Error) {
            $script:IsBusy = $false
            $progress.Value = 0
            $lblStatus.Text = "Lỗi tải GitHub: $($e.Error.Message)"
            [System.Windows.Forms.MessageBox]::Show($e.Error.Message, "Lỗi tải file", "OK", "Error") | Out-Null
            Refresh-UI
            return
        }
        $lblStatus.Text = "Đang tải Rclone từ GitHub..."
        $rcUrl = Get-RcloneDownloadUrl
        $wc2 = New-Object System.Net.WebClient
        $wc2.Headers.Add("User-Agent", "VACT-Launcher/1.0")
        $wc2.Add_DownloadProgressChanged({
            param($s2, $e2)
            if ($e2.ProgressPercentage -gt 0 -and $e2.ProgressPercentage -le 100) {
                $progress.Value = 70 + [int]($e2.ProgressPercentage * 0.2)
            }
        })
        $wc2.Add_DownloadFileCompleted({
            param($s2, $e2)
            if ($e2.Error) {
                $script:IsBusy = $false
                $progress.Value = 0
                $errMsg = if ($e2.Error.InnerException) { $e2.Error.InnerException.Message } else { $e2.Error.Message }
                $lblStatus.Text = "Lỗi tải Rclone: $errMsg"
                [System.Windows.Forms.MessageBox]::Show($errMsg, "Lỗi tải Rclone", "OK", "Error") | Out-Null
                Refresh-UI
                return
            }
            try {
                $lblStatus.Text = "Đang giải nén và cài đặt (vui lòng đợi)..."
                $progress.Value = 95
                [System.Windows.Forms.Application]::DoEvents()
                Install-FromZip $script:tmpRepo $script:tmpRc
                $progress.Value = 100
                $lblStatus.Text = "Cài đặt hoàn tất! Đã tạo shortcut 'V-ACT Web' ngoài Desktop."
            } catch {
                $lblStatus.Text = "Lỗi giải nén: $($_.Exception.Message)"
                [System.Windows.Forms.MessageBox]::Show($_.Exception.Message, "Lỗi cài đặt", "OK", "Error") | Out-Null
            } finally {
                Remove-Item $script:tmpRepo, $script:tmpRc -Force -ErrorAction SilentlyContinue
                $script:IsBusy = $false
                Refresh-UI
            }
        })
        $wc2.DownloadFileAsync([Uri]$rcUrl, $script:tmpRc)
    })
    $wc.DownloadFileAsync([Uri]$RepoZipUrl, $script:tmpRepo)
})

# --- Button 2: Google Drive Browser Login ---
$oauthTimer = New-Object System.Windows.Forms.Timer
$oauthTimer.Interval = 500
$oauthTimer.Add_Tick({
    if ($null -eq $script:OAuthProc) { $oauthTimer.Stop(); return }
    if ($script:OAuthProc.HasExited) {
        $oauthTimer.Stop()
        $code = $script:OAuthProc.ExitCode
        $script:OAuthProc = $null
        $script:IsBusy = $false
        $progress.Style = "Continuous"
        $progress.Value = 0
        if ($code -eq 0 -and (Test-DriveReady)) {
            $lblStatus.Text = "Đăng nhập Google Drive thành công! (scope: drive.file)"
        } else {
            $lblStatus.Text = "Đăng nhập Google Drive chưa hoàn tất hoặc bị hủy."
        }
        Refresh-UI
    }
})

$btnDrive.Add_Click({
    if (-not (Test-Path $RcloneExe)) { return }
    $script:IsBusy = $true
    Refresh-UI
    $progress.Style = "Marquee"
    $lblStatus.Text = "Đang mở trình duyệt... Vui lòng chọn tài khoản Google và bấm Cho phép."

    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $RcloneExe
    $psi.Arguments = "--config `"$RcloneConf`" config create gdrive drive scope=drive.file config_is_local=true"
    $psi.WorkingDirectory = $RcloneDir
    $psi.CreateNoWindow = $true
    $psi.UseShellExecute = $false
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

$btnStart.Add_Click({
    $py = Get-PythonExe
    if (-not $py) { return }
    $script:IsBusy = $true
    Refresh-UI
    $progress.Style = "Marquee"

    if (Test-DriveReady) {
        $lblStatus.Text = "Đang kéo vact.db mới nhất từ Google Drive..."
        [System.Windows.Forms.Application]::DoEvents()
        Run-RcloneSync "copy `"gdrive:VACT-Data/vact.db`" `"$WebDir`"" | Out-Null
    }

    $lblStatus.Text = "Đang khởi động Web Server..."
    [System.Windows.Forms.Application]::DoEvents()

    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $py
    $psi.Arguments = "-m uvicorn app:app --host 0.0.0.0 --port 8000"
    $psi.WorkingDirectory = $WebDir
    $psi.CreateNoWindow = $true
    $psi.UseShellExecute = $false
    $script:ServerProc = [System.Diagnostics.Process]::Start($psi)

    Start-Sleep -Milliseconds 1500
    $progress.Style = "Continuous"
    $progress.Value = 100
    $script:IsBusy = $false

    if ($script:ServerProc.HasExited) {
        $lblStatus.Text = "Server thoát bất thường (mã $($script:ServerProc.ExitCode))."
        $script:ServerProc = $null
        Refresh-UI
        return
    }

    $txtUrls.Text = Get-LanUrls
    $lblStatus.Text = "Web Server đang chạy! Bấm 'Tắt Web & Lưu lên Drive' khi dùng xong."
    Start-Process "http://127.0.0.1:8000"
    Refresh-UI
})

function Stop-ServerAndPush {
    if ($null -ne $script:ServerProc -and (-not $script:ServerProc.HasExited)) {
        $lblStatus.Text = "Đang dừng Web Server..."
        [System.Windows.Forms.Application]::DoEvents()
        try {
            Start-Process -FilePath "taskkill.exe" -ArgumentList "/PID $($script:ServerProc.Id) /T /F" -WindowStyle Hidden -Wait | Out-Null
        } catch {}
        $script:ServerProc = $null
    }
    if ((Test-DriveReady) -and (Test-Path $DbFile)) {
        $progress.Style = "Marquee"
        $lblStatus.Text = "Đang đẩy vact.db lên Google Drive..."
        [System.Windows.Forms.Application]::DoEvents()
        $rc = Run-RcloneSync "copy `"$DbFile`" `"gdrive:VACT-Data/`""
        $progress.Style = "Continuous"
        $progress.Value = 0
        if ($rc -eq 0) {
            $lblStatus.Text = "Đã tắt Server và đồng bộ vact.db lên Google Drive!"
        } else {
            $lblStatus.Text = "Đã tắt Server nhưng đồng bộ Drive gặp lỗi (mã $rc)."
        }
    } else {
        $progress.Style = "Continuous"
        $progress.Value = 0
        $lblStatus.Text = "Đã tắt Web Server."
    }
    $txtUrls.Text = "Server đã dừng."
    Refresh-UI
}

$btnStop.Add_Click({ Stop-ServerAndPush })
$btnOpenBrowser.Add_Click({ Start-Process "http://127.0.0.1:8000" })

$form.Add_FormClosing({
    if ($null -ne $script:ServerProc -and (-not $script:ServerProc.HasExited)) {
        Stop-ServerAndPush
    }
    if ($null -ne $script:OAuthProc -and (-not $script:OAuthProc.HasExited)) {
        try { $script:OAuthProc.Kill() } catch {}
    }
})

Refresh-UI
[void]$form.ShowDialog()
