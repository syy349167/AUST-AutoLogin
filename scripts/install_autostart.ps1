# 注册「开机自启」：登录 Windows 后自动在后台运行 autologin.py --quiet
#
# 用法：右键本文件 ->「使用 PowerShell 运行」
#      或在 PowerShell 里执行： powershell -ExecutionPolicy Bypass -File .\install_autostart.ps1
#
# 会依次尝试两种方案：
#   方案 A（首选）：任务计划程序（schtasks），需要管理员权限
#   方案 B（保底）：当前用户的「启动」文件夹放一个快捷方式，不需要管理员权限
# 两种方案效果一样：登录后自动后台运行，没有窗口。

$ErrorActionPreference = 'Continue'
$taskName = 'AUST-AutoLogin'

$projectDir = Split-Path -Parent $PSScriptRoot
$scriptPath = Join-Path $projectDir 'autologin.py'
$configPath = Join-Path $projectDir 'config.json'

if (-not (Test-Path $scriptPath)) {
    Write-Host "[错误] 找不到 $scriptPath" -ForegroundColor Red
    exit 1
}
if (-not (Test-Path $configPath)) {
    Write-Host "[错误] 找不到 config.json，请先双击 run.bat 生成并填写配置。" -ForegroundColor Red
    exit 1
}

$python = (Get-Command python -ErrorAction SilentlyContinue)
if (-not $python) {
    Write-Host "[错误] 没有检测到 Python，请先安装并勾选 Add Python to PATH。" -ForegroundColor Red
    exit 1
}

# 优先用 pythonw.exe，这样开机后不会弹出黑色控制台窗口
$pythonExe = $python.Source
$pythonw = Join-Path (Split-Path $pythonExe) 'pythonw.exe'
if (Test-Path $pythonw) { $pythonExe = $pythonw }

Write-Host "程序 : $pythonExe" -ForegroundColor Cyan
Write-Host "参数 : `"$scriptPath`" --quiet" -ForegroundColor Cyan
Write-Host "目录 : $projectDir" -ForegroundColor Cyan
Write-Host ""

$installedBy = $null

# ---------------- 方案 A：任务计划程序 ----------------
$action = "`"$pythonExe`" `"$scriptPath`" --quiet"
schtasks /Create /TN $taskName /TR $action /SC ONLOGON /RL LIMITED /F 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) {
    $installedBy = 'task'
    Write-Host "[方案 A] 任务计划程序注册成功。" -ForegroundColor Green
} else {
    Write-Host "[方案 A] 任务计划程序需要管理员权限，跳过。" -ForegroundColor Yellow
}

# ---------------- 方案 B：启动文件夹 ----------------
if (-not $installedBy) {
    $startup = [Environment]::GetFolderPath('Startup')
    $lnkPath = Join-Path $startup "$taskName.lnk"
    try {
        $ws  = New-Object -ComObject WScript.Shell
        $lnk = $ws.CreateShortcut($lnkPath)
        $lnk.TargetPath       = $pythonExe
        $lnk.Arguments        = "`"$scriptPath`" --quiet"
        $lnk.WorkingDirectory = $projectDir
        $lnk.Description      = 'AUST 校园网自动登录（后台运行）'
        $lnk.Save()
        if (Test-Path $lnkPath) {
            $installedBy = 'startup'
            Write-Host "[方案 B] 已放入启动文件夹：$lnkPath" -ForegroundColor Green
        }
    } catch {
        Write-Host "[方案 B] 创建快捷方式失败：$($_.Exception.Message)" -ForegroundColor Red
    }
}

Write-Host ""
if ($installedBy) {
    Write-Host "✅ 开机自启安装成功（方式：$installedBy）。" -ForegroundColor Green
    Write-Host "   下次登录 Windows 时会自动在后台运行，不会出现任何窗口。"
    Write-Host "   想马上试一次：直接运行下面的命令" -ForegroundColor Gray
    Write-Host "   Start-Process `"$(Join-Path ([Environment]::GetFolderPath('Startup')) "$taskName.lnk")`"" -ForegroundColor DarkGray
    Write-Host ""
    Write-Host "   取消自启：运行 scripts\uninstall_autostart.ps1" -ForegroundColor Gray
} else {
    Write-Host "❌ 两种方式都失败了。" -ForegroundColor Red
    Write-Host "   可以尝试：以管理员身份打开 PowerShell，再运行本脚本。" -ForegroundColor Yellow
}

Write-Host ""
Read-Host "按回车退出"
