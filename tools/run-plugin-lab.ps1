# 跑 P0 插件自测台：隔离数据目录 → 复制示例包 → 启动 DeskOrder --plugin-lab → 汇总报告。
# 用法：powershell -NoProfile -ExecutionPolicy Bypass -File plugin-community\tools\run-plugin-lab.ps1 [-Case all]
param([string]$Case = 'all')

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$repo = Split-Path -Parent $root
$labBase = Join-Path $repo '_scratch'
New-Item -ItemType Directory -Force -Path $labBase | Out-Null
$lab = Join-Path $labBase ('plugin-lab-' + [guid]::NewGuid().ToString('N'))
$data = Join-Path $lab 'data'
New-Item -ItemType Directory -Force -Path $lab, $data | Out-Null

& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'build-labs.ps1')
$dist = Join-Path $root 'dist'
Copy-Item (Join-Path $dist '*.dopkg') $lab -Force
if (Test-Path (Join-Path $root 'registry.example.json')) {
    Copy-Item (Join-Path $root 'registry.example.json') (Join-Path $lab 'registry.json') -Force
}

$exe = Join-Path $repo 'DeskOrder\bin\Debug\net10.0-windows10.0.19041.0\DeskOrder.exe'
if (-not (Test-Path $exe)) { throw "DeskOrder.exe not found: $exe" }

$env:DESKORDER_MUTEX = 'DeskOrder_PluginLab_' + [guid]::NewGuid().ToString('N')
$psi = New-Object System.Diagnostics.ProcessStartInfo $exe
$psi.UseShellExecute = $false
$psi.WorkingDirectory = Split-Path $exe
$psi.Arguments = "--plugin-lab=`"$lab`" --plugin-case=$Case --data-root=`"$data`" --no-plugins"
$proc = [System.Diagnostics.Process]::Start($psi)
$proc.WaitForExit()
Write-Host "lab dir : $lab"
Write-Host "exit    : $($proc.ExitCode)"
if (Test-Path (Join-Path $lab 'plugin-lab.log')) {
    Get-Content (Join-Path $lab 'plugin-lab.log') -Encoding UTF8
} else {
    Write-Host 'NO REPORT — check plugin-lab-error.txt'
    if (Test-Path (Join-Path $lab 'plugin-lab-error.txt')) {
        Get-Content (Join-Path $lab 'plugin-lab-error.txt') -Encoding UTF8
    }
}
