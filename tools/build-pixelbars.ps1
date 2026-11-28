# Pixel Rhythm appearance pack builder
# Produces plugin-community/dist/appearance-pixelbars-1.0.0.dopkg
#
# Layout of the sample: manifest\plugin.json + icon.png + preview-1/2.png + README.md + visualizers\*.json
# The .dopkg itself is a plain zip with plugin.json at the root.
param(
    [string]$Sample = 'appearance-pixelbars',
    [string]$PackageName = 'appearance-pixelbars-1.0.0.dopkg'
)

$root = Split-Path -Parent $PSScriptRoot
$sampleDir = Join-Path $root ('samples\' + $Sample)
$dist = Join-Path $root 'dist'

if (-not (Test-Path $sampleDir)) { throw ('sample not found: ' + $sampleDir) }
$manifest = Join-Path $sampleDir 'manifest\plugin.json'
$icon = Join-Path $sampleDir 'icon.png'
$visualizers = Join-Path $sampleDir 'visualizers'
if (-not (Test-Path $manifest)) { throw 'manifest/plugin.json is required' }
if (-not (Test-Path $icon)) { throw 'icon.png is required' }
if (-not (Test-Path $visualizers)) { throw 'visualizers/ is required' }
New-Item -ItemType Directory -Force -Path $dist | Out-Null

$stage = Join-Path $env:TEMP ('dopkg-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $stage | Out-Null
Copy-Item $manifest (Join-Path $stage 'plugin.json') -Force
Copy-Item $icon (Join-Path $stage 'icon.png') -Force
foreach ($name in 'preview-1.png', 'preview-2.png', 'README.md') {
    $path = Join-Path $sampleDir $name
    if (Test-Path $path) { Copy-Item $path (Join-Path $stage $name) -Force }
}
Copy-Item $visualizers (Join-Path $stage 'visualizers') -Recurse -Force

$target = Join-Path $dist $PackageName
if (Test-Path $target) { Remove-Item $target -Force }
$zip = $target + '.zip'
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zip -CompressionLevel Optimal
Move-Item $zip $target -Force
Remove-Item $stage -Recurse -Force
Write-Host ('built: ' + $target)
