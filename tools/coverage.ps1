# 计算语言包覆盖率并校验占位符（调 tools\validate_language.py）。
# 用法：
#   powershell -NoProfile -ExecutionPolicy Bypass -File plugin-community\tools\coverage.ps1 `
#       -Translation plugin-community\samples\lang-ja\i18n\ja.json `
#       -Manifest plugin-community\samples\lang-ja\manifest\plugin.json
param(
    [Parameter(Mandatory = $true)][string]$Translation,
    [string]$Manifest,
    [string]$Source
)

$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'validate_language.py'
$python = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $python) { $python = (Get-Command py -ErrorAction SilentlyContinue).Source }
if (-not $python) { throw 'python not found (install Python 3 or run validate_language.py directly)' }

if (-not $Source) {
    $candidate = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'DeskOrder\i18n\source.zh.json'
    if (Test-Path $candidate) { $Source = $candidate }
}

$argv = @($script, $Translation)
if ($Manifest) { $argv += @('--manifest', $Manifest) }
if ($Source) { $argv += @('--source', $Source) }
& $python @argv
exit $LASTEXITCODE
