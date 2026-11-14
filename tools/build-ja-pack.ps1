# Build the official Japanese language pack (.dopkg), validate it, sign it with the
# official minisign key, and report size / sha256 / coverage.
#
# Usage:
#   pwsh -File plugin-community\tools\build-ja-pack.ps1
#   pwsh -File plugin-community\tools\build-ja-pack.ps1 -Key "D:\path\official.key.json"
#
# The private key is NOT in the repository. Without -Key the pack is built unsigned.
param(
    [string]$Key = '',
    [string]$OutDir = '',
    [string]$Source = ''
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$repo = Split-Path -Parent $root
$src = if ($Source) { $Source } else { Join-Path $repo 'DeskOrder-Plugin-Japanese' }
$dist = if ($OutDir) { $OutDir } else { Join-Path $root 'dist' }
$version = (& python -c "import json,sys;print(json.load(open(sys.argv[1],encoding='utf-8-sig'))['version'])" (Join-Path $src 'manifest\plugin.json')).Trim()
$name = "lang-ja-full-$version.dopkg"

if (-not (Test-Path (Join-Path $src 'i18n\ja.json'))) { throw "missing payload: $src\i18n\ja.json" }
if (-not (Test-Path (Join-Path $src 'icon.png'))) { throw "missing icon: $src\icon.png" }

# 1. validate payload against the host key table (keys / placeholders / declared coverage)
& python (Join-Path $PSScriptRoot 'validate_language.py') `
    (Join-Path $src 'i18n\ja.json') `
    --source (Join-Path $repo 'DeskOrder\i18n\source.zh.json') `
    --manifest (Join-Path $src 'manifest\plugin.json')
if ($LASTEXITCODE -ne 0) { throw 'language payload validation failed' }

# 2. validate manifest against the JSON schema
& python (Join-Path $PSScriptRoot 'validate_schema.py') (Join-Path $src 'manifest\plugin.json')
if ($LASTEXITCODE -ne 0) { throw 'manifest schema validation failed' }

# 3. stage + zip
New-Item -ItemType Directory -Force -Path $dist | Out-Null
$stage = Join-Path $env:TEMP ('dopkg-ja-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path (Join-Path $stage 'i18n') | Out-Null
Copy-Item (Join-Path $src 'manifest\plugin.json') (Join-Path $stage 'plugin.json') -Force
Copy-Item (Join-Path $src 'icon.png') (Join-Path $stage 'icon.png') -Force
Copy-Item (Join-Path $src 'i18n\ja.json') (Join-Path $stage 'i18n\ja.json') -Force

$target = Join-Path $dist $name
if (Test-Path $target) { Remove-Item $target -Force }
$zip = $target + '.zip'
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zip -CompressionLevel Optimal
Move-Item $zip $target -Force
Remove-Item $stage -Recurse -Force

# 4. sign (official code plugins must be signed; declarative packs are optional but we sign anyway)
$sig = $null
if ($Key) {
    if (-not (Test-Path $Key)) { throw "signing key not found: $Key" }
    $sig = "$target.minisig"
    & python (Join-Path $PSScriptRoot 'minisign_lite.py') sign --key $Key --file $target --output $sig --prehashed
    if ($LASTEXITCODE -ne 0) { throw 'signing failed' }
    & python (Join-Path $PSScriptRoot 'minisign_lite.py') verify `
        --pub (Join-Path $PSScriptRoot 'official.pub') --file $target --sig $sig
    if ($LASTEXITCODE -ne 0) { throw 'signature verification failed' }
}

# 5. report
$sha = (Get-FileHash $target -Algorithm SHA256).Hash.ToLowerInvariant()
$size = (Get-Item $target).Length
Write-Host ''
Write-Host "package : $target"
Write-Host "size    : $size"
Write-Host "sha256  : $sha"
if ($sig) { Write-Host "minisig : $sig" }
