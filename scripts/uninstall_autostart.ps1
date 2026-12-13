# 取消「开机自启」
# 用法：右键本文件 ->「使用 PowerShell 运行」
#
# 会把「任务计划程序」里的任务和「启动」文件夹里的快捷方式都清理掉。

$ErrorActionPreference = 'Continue'
$taskName = 'AUST-AutoLogin'
$removed = $false

# 1. 任务计划程序
schtasks /Query /TN $taskName 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) {
    schtasks /Delete /TN $taskName /F 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "已删除计划任务 $taskName。" -ForegroundColor Green
        $removed = $true
    } else {
        Write-Host "删除计划任务失败（可能需要管理员权限）。" -ForegroundColor Yellow
    }
}

# 2. 启动文件夹
$lnkPath = Join-Path ([Environment]::GetFolderPath('Startup')) "$taskName.lnk"
if (Test-Path $lnkPath) {
    Remove-Item $lnkPath -Force
    Write-Host "已删除启动文件夹快捷方式：$lnkPath" -ForegroundColor Green
    $removed = $true
}

if (-not $removed) {
    Write-Host "没有找到任何自启配置，可能本来就没装。" -ForegroundColor Yellow
} else {
    Write-Host ""
    Write-Host "✅ 已取消开机自启。" -ForegroundColor Green
    Write-Host "   注意：当前已经在后台运行的那个进程不会被杀掉，重启后就没了。" -ForegroundColor Gray
}

Write-Host ""
Read-Host "按回车退出"
