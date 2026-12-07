﻿$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "  Ren'Py AI Companion - 一键环境检测与启动" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host ""

$PyCmd = $null
$PyArgs = @()
if (Get-Command python -ErrorAction SilentlyContinue) {
    $PyCmd = "python"
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $PyCmd = "py"
    $PyArgs = @("-3")
}

if (-not $PyCmd) {
    Write-Host "[错误] 未检测到 Python 3。" -ForegroundColor Red
    Write-Host "请选择以下任意一种方式：" -ForegroundColor Yellow
    Write-Host "  1) 前往 GitHub Releases 直接下载「免安装便携版 ZIP」（解压即用，无需 Python）"
    Write-Host "  2) 安装 Python 3.11+（安装时勾选 Add Python to PATH）后再双击本脚本"
    Read-Host "按回车键退出"
    exit 1
}

$VenvPy = Join-Path $Root ".venv\Scripts\python.exe"
$VenvPyW = Join-Path $Root ".venv\Scripts\pythonw.exe"

if (-not (Test-Path $VenvPy)) {
    Write-Host "[1/3] 正在创建独立虚拟环境 .venv ..." -ForegroundColor Green
    $ErrorActionPreference = "Continue"
    & $PyCmd @($PyArgs + @("-m", "venv", (Join-Path $Root ".venv")))
    $ErrorActionPreference = "Stop"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[错误] 创建虚拟环境失败。" -ForegroundColor Red
        Read-Host "按回车键退出"
        exit 1
    }
}

Write-Host "[2/3] 正在安装运行依赖 (PySide6, httpx, Markdown)..." -ForegroundColor Green
$ErrorActionPreference = "Continue"
& $VenvPy -m pip install --upgrade pip --disable-pip-version-check -q | Out-Null
& $VenvPy -m pip install -r (Join-Path $Root "requirements.txt") --disable-pip-version-check
if ($LASTEXITCODE -ne 0) {
    Write-Host "官方源较慢或失败，正在尝试清华镜像安装..." -ForegroundColor Yellow
    & $VenvPy -m pip install -r (Join-Path $Root "requirements.txt") -i https://pypi.tuna.tsinghua.edu.cn/simple --disable-pip-version-check
    if ($LASTEXITCODE -ne 0) {
        $ErrorActionPreference = "Stop"
        Write-Host "[错误] 依赖安装失败，请检查网络连接后重试。" -ForegroundColor Red
        Read-Host "按回车键退出"
        exit 1
    }
}
$ErrorActionPreference = "Stop"

Write-Host "[3/3] 环境就绪，正在启动 Ren'Py AI 伴读助手..." -ForegroundColor Green
Start-Process -FilePath $VenvPyW -ArgumentList (Join-Path $Root "app\main.py") -WorkingDirectory $Root
exit 0
