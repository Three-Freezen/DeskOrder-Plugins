# 构建三个示例包（hello / crash / bad-ref）到 dist\，并把 hello 的 size/sha 写回 registry.json。
# 用法：powershell -NoProfile -ExecutionPolicy Bypass -File plugin-community\tools\build-labs.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$repo = Split-Path -Parent $root
$dist = Join-Path $root 'dist'
$icon = Join-Path $root 'assets\icon.png'

& dotnet build (Join-Path $repo 'DeskOrder\DesktopZones.csproj') -c Debug -v q | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'host build failed' }

function New-Dopkg {
    param([string]$Sample, [string]$AssemblyName, [string]$PackageName)
    $sampleDir = Join-Path $root "samples\$Sample"
    $stage = Join-Path $env:TEMP ('dopkg-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Force -Path $stage, (Join-Path $stage 'lib') | Out-Null
    Copy-Item (Join-Path $sampleDir 'manifest\plugin.json') (Join-Path $stage 'plugin.json') -Force
    Copy-Item $icon (Join-Path $stage 'icon.png') -Force
    $dll = Join-Path $sampleDir "bin\Release\net10.0-windows10.0.19041.0\$AssemblyName.dll"
    Copy-Item $dll (Join-Path $stage "lib\$AssemblyName.dll") -Force
    $target = Join-Path $dist $PackageName
    if (Test-Path $target) { Remove-Item $target -Force }
    $zip = $target + '.zip'
    if (Test-Path $zip) { Remove-Item $zip -Force }
    Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zip -CompressionLevel Optimal
    Move-Item $zip $target -Force
    Remove-Item $stage -Recurse -Force
    return $target
}

function New-DeclarativeDopkg {
    param([string]$Sample, [string]$PackageName, [string[]]$PayloadFolders = @('i18n'))
    $sampleDir = Join-Path $root "samples\$Sample"
    $stage = Join-Path $env:TEMP ('dopkg-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Force -Path $stage | Out-Null
    Copy-Item (Join-Path $sampleDir 'manifest\plugin.json') (Join-Path $stage 'plugin.json') -Force
    Copy-Item $icon (Join-Path $stage 'icon.png') -Force
    foreach ($folder in $PayloadFolders) {
        if (Test-Path (Join-Path $sampleDir $folder)) {
            Copy-Item (Join-Path $sampleDir $folder) (Join-Path $stage $folder) -Recurse -Force
        }
    }
    $target = Join-Path $dist $PackageName
    if (Test-Path $target) { Remove-Item $target -Force }
    $zip = $target + '.zip'
    if (Test-Path $zip) { Remove-Item $zip -Force }
    Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zip -CompressionLevel Optimal
    Move-Item $zip $target -Force
    Remove-Item $stage -Recurse -Force
    return $target
}

New-Item -ItemType Directory -Force -Path $dist | Out-Null

& dotnet build (Join-Path $root 'samples\hello-widget\HelloWidget.csproj') -c Release -v q | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'hello build failed' }
& dotnet build (Join-Path $root 'samples\crash-widget\CrashWidget.csproj') -c Release -v q | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'crash build failed' }
& dotnet build (Join-Path $root 'samples\bad-ref\BadRefWidget.csproj') -c Release -v q | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'bad-ref build failed' }

$hello = New-Dopkg -Sample 'hello-widget' -AssemblyName 'HelloWidget' -PackageName 'hello-widget-1.0.0.dopkg'
$null = New-Dopkg -Sample 'crash-widget' -AssemblyName 'CrashWidget' -PackageName 'crash-widget-1.0.0.dopkg'
$null = New-Dopkg -Sample 'bad-ref' -AssemblyName 'BadRefWidget' -PackageName 'bad-ref-1.0.0.dopkg'

# 声明式包（语言包）：不执行代码，payload 是 i18n\<code>.json。
$ja = New-DeclarativeDopkg -Sample 'lang-ja' -PackageName 'lang-ja-1.0.0.dopkg'
$null = New-DeclarativeDopkg -Sample 'lang-bad-placeholder' -PackageName 'lang-bad-placeholder-1.0.0.dopkg'
$null = New-DeclarativeDopkg -Sample 'lang-unknown-key' -PackageName 'lang-unknown-key-1.0.0.dopkg'

# 外观包：材质 JSON + 预设 JSON（不执行代码）。
$aurora = New-DeclarativeDopkg -Sample 'appearance-aurora' -PackageName 'appearance-aurora-1.0.0.dopkg' `
    -PayloadFolders @('materials', 'presets')
$null = New-DeclarativeDopkg -Sample 'appearance-bad' -PackageName 'appearance-bad-1.0.0.dopkg' `
    -PayloadFolders @('materials', 'presets')

$sha = (Get-FileHash $hello -Algorithm SHA256).Hash.ToLowerInvariant()
$size = (Get-Item $hello).Length
$jaSha = (Get-FileHash $ja -Algorithm SHA256).Hash.ToLowerInvariant()
$jaSize = (Get-Item $ja).Length
$apSha = (Get-FileHash $aurora -Algorithm SHA256).Hash.ToLowerInvariant()
$apSize = (Get-Item $aurora).Length

# 覆盖率 = 非空译文字典 key 数 / 宿主 key 数（与宿主 LanguagePackService 同一算法）。
$jaJson = Get-Content (Join-Path $root 'samples\lang-ja\i18n\ja.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$jaCount = ($jaJson.PSObject.Properties | Where-Object { $_.Name -notlike '_*' -and "$($_.Value)".Trim().Length -gt 0 }).Count
$hostZh = Get-Content (Join-Path $repo 'DeskOrder\i18n\source.zh.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$hostKeys = @{}
foreach ($p in $hostZh.PSObject.Properties) { if ($p.Name -notlike '_*') { $hostKeys[$p.Name] = 1 } }
$hostEn = Get-Content (Join-Path $repo 'DeskOrder\i18n\source.en.json') -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($p in $hostEn.PSObject.Properties) { if ($p.Name -notlike '_*') { $hostKeys[$p.Name] = 1 } }
$jaCoverage = [math]::Round($jaCount / $hostKeys.Count, 3)

$template = Get-Content (Join-Path $PSScriptRoot 'registry.template.json') -Raw -Encoding UTF8
$template = $template.Replace('__SHA__', $sha).Replace('__SIZE__', [string]$size)
$template = $template.Replace('__JA_SHA__', $jaSha).Replace('__JA_SIZE__', [string]$jaSize)
$template = $template.Replace('__AP_SHA__', $apSha).Replace('__AP_SIZE__', [string]$apSize)
$template = $template.Replace('__JA_COVERAGE__', [string]::Format([System.Globalization.CultureInfo]::InvariantCulture, '{0}', $jaCoverage))
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText((Join-Path $root 'registry.example.json'), $template, $utf8NoBom)

Write-Host "hello   : $hello ($size bytes, sha256 $sha)"
Write-Host "ja      : $ja ($jaSize bytes, sha256 $jaSha, coverage $jaCount/$($hostKeys.Count) = $jaCoverage)"
Write-Host "aurora  : $aurora ($apSize bytes, sha256 $apSha)"
Write-Host "dist    : $dist"
