<#
.SYNOPSIS
  Patches a Rec Room 2021.01.15 (build 20210107) install for Zeneon.

.DESCRIPTION
  Installs MelonLoader, the Zeneon client mod, the Steam API stub and the
  Zeneon mod config into a Rec Room install folder. With -PatchNameServer it
  also points the client's hardcoded ns.rec.net bootstrap literal at the local
  name server (http://127.0.0.1:0080/#), which is what the Zeneon launcher
  and tools/zeneon-name-server.py answer.

  Nothing in this script adds game files. You must supply your own legally
  acquired Rec Room 2021.01.15 install.

.PARAMETER RecRoomDir
  Install root: the folder that contains RecRoom.exe and RecRoom_Data\.

.PARAMETER MelonLoaderZip
  MelonLoader.x64.zip (v0.6.6) from LavaGang/MelonLoader releases.

.PARAMETER ModDll
  Zeneon.ClientMod.dll built from DorkNet.ClientMod (Release).

.PARAMETER SteamStubDir
  Folder holding steam_api64.dll + steam_appid.txt. Defaults to the repo's
  DorkNet.ClientMod/steam-stub folder.

.PARAMETER ServerHost
  Host the mod rewrites *.rec.net URLs to (default: localhost).

.PARAMETER SingleOriginBaseUrl
  Optional. Base URL of a single-origin Zeneon deployment (for example a
  Codespaces forwarded URL). Written to the mod config so the client can
  rewrite *.rec.net calls to <base>/__dn/<service>/... directly.

.PARAMETER NameServerPort
  Local port that the name server listens on when -PatchNameServer is
  passed (default 80). The metadata bootstrap literal becomes
  http://127.0.0.1:<port>/#; the default canonical form uses 0080.

.EXAMPLE
  .\tools\patch-zeneon-client.ps1 -RecRoomDir 'C:\Games\RecRoom-2021' `
      -MelonLoaderZip '.\MelonLoader.x64.zip' `
      -ModDll '.\DorkNet.ClientMod\bin\Release\Zeneon.ClientMod.dll' `
      -PhotonAppId '<your-photon-app-id>' -PatchNameServer
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$RecRoomDir,
    [Parameter(Mandatory = $true)][string]$MelonLoaderZip,
    [Parameter(Mandatory = $true)][string]$ModDll,
    [string]$SteamStubDir = (Join-Path $PSScriptRoot '..\DorkNet.ClientMod\steam-stub'),
    [string]$ServerHost = 'localhost',
    [string]$PhotonAppId = '',
    [string]$PhotonVoiceAppId = '',
    [string]$PhotonCloudRegion = 'eu',
    [string]$SingleOriginBaseUrl = '',
    [int]$NameServerPort = 80,
    [switch]$PatchNameServer
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Write-Step($m) { Write-Host "> $m" -ForegroundColor Cyan }
function Write-OK($m)   { Write-Host "+ $m" -ForegroundColor Green }

if (-not (Test-Path -LiteralPath $RecRoomDir -PathType Container)) {
    throw "RecRoomDir does not exist: $RecRoomDir"
}
$RecRoomDir = (Resolve-Path -LiteralPath $RecRoomDir).Path
if (-not (Test-Path -LiteralPath (Join-Path $RecRoomDir 'RecRoom.exe'))) {
    throw "RecRoom.exe not found in $RecRoomDir (pass the install root, not RecRoom_Data)."
}
foreach ($required in @($MelonLoaderZip, $ModDll)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) { throw "Required file missing: $required" }
}
if (-not (Test-Path -LiteralPath (Join-Path $SteamStubDir 'steam_api64.dll'))) {
    throw "steam_api64.dll stub not found in $SteamStubDir"
}

# 1. MelonLoader over the install root.
Write-Step "Extracting MelonLoader -> $RecRoomDir"
Expand-Archive -LiteralPath $MelonLoaderZip -DestinationPath $RecRoomDir -Force
if (-not (Test-Path -LiteralPath (Join-Path $RecRoomDir 'version.dll'))) {
    throw 'MelonLoader extracted but version.dll is missing; wrong archive?'
}

# 2. Mod DLL.
$modsDir = Join-Path $RecRoomDir 'Mods'
New-Item -ItemType Directory -Path $modsDir -Force | Out-Null
$modDest = Join-Path $modsDir 'Zeneon.ClientMod.dll'
Copy-Item -LiteralPath $ModDll -Destination $modDest -Force
Write-OK "Installed $modDest"

# 3. Steam API stub (so the client does not need a running Steam client).
$steamDir = Join-Path $RecRoomDir 'RecRoom_Data\Plugins\x86_64'
if (-not (Test-Path -LiteralPath $steamDir -PathType Container)) {
    $alt = Get-ChildItem -LiteralPath $RecRoomDir -Directory -Filter '*_Data' | Select-Object -First 1
    if ($null -eq $alt) { throw "Could not find a *_Data folder in $RecRoomDir" }
    $steamDir = Join-Path $alt.FullName 'Plugins\x86_64'
}
New-Item -ItemType Directory -Path $steamDir -Force | Out-Null
$steamTarget = Join-Path $steamDir 'steam_api64.dll'
$steamBackup = $steamTarget + '.steam-original'
if ((Test-Path -LiteralPath $steamTarget) -and -not (Test-Path -LiteralPath $steamBackup)) {
    Copy-Item -LiteralPath $steamTarget -Destination $steamBackup -Force
}
Copy-Item -LiteralPath (Join-Path $SteamStubDir 'steam_api64.dll') -Destination $steamTarget -Force
$appId = '471710'
$appIdSrc = Join-Path $SteamStubDir 'steam_appid.txt'
if (Test-Path -LiteralPath $appIdSrc) { $appId = (Get-Content -LiteralPath $appIdSrc -Raw).Trim() }
Set-Content -LiteralPath (Join-Path $RecRoomDir 'steam_appid.txt') -Value $appId -NoNewline -Encoding ascii
Write-OK "Installed Steam stub into $steamDir (appid $appId)"

# 4. Mod config. MelonLoader 0.6.6 resolves MelonEnvironment.UserDataDirectory
# to <install root>\UserData, so that is the primary location. A copy is
# also written under MelonLoader\UserData for older loaders and tooling.
# GitHub Actions masks secrets in console logs but NOT in uploaded artifact
# files. In CI, keep the real AppId out of the on-disk config; the client
# smoke workflow passes it to the game process as Photon__AppId /
# Photon__VoiceAppId, which the mod applies at runtime (LoadConfig).
$cfgAppId = $PhotonAppId
$cfgVoiceAppId = if ($PhotonVoiceAppId) { $PhotonVoiceAppId } else { $PhotonAppId }
if ($env:CI -eq 'true') {
    if ($cfgAppId) { $cfgAppId = '' }
    if ($cfgVoiceAppId) { $cfgVoiceAppId = '' }
}
$cfg = [ordered]@{
    ServerHost                 = $ServerHost
    PhotonAppId                = $cfgAppId
    PhotonVoiceAppId           = $cfgVoiceAppId
    PhotonCloudRegion          = $PhotonCloudRegion
    EnableTlsTrustBypass       = $true
    SingleOriginBaseUrl        = $SingleOriginBaseUrl
    QuestMaxTeamSize           = 0
    QuestMaxTeamSizeRooms      = @('CrimsonCauldron', 'Crescendo', 'GoldenTrophy', 'IsleOfLostSkulls', 'TheRiseofJumbotron')
}
$cfgJson = $cfg | ConvertTo-Json -Depth 5
foreach ($userData in @((Join-Path $RecRoomDir 'UserData'), (Join-Path $RecRoomDir 'MelonLoader\UserData'))) {
    New-Item -ItemType Directory -Path $userData -Force | Out-Null
    $cfgPath = Join-Path $userData 'zeneon-clientmod.json'
    Set-Content -LiteralPath $cfgPath -Value $cfgJson -Encoding utf8
    Write-OK "Wrote config $cfgPath"
}

# 5. Optional: point the hardcoded name-server bootstrap URL at localhost:80.
function Find-Bytes([byte[]]$Haystack, [byte[]]$Needle) {
    $limit = $Haystack.Length - $Needle.Length
    for ($i = 0; $i -le $limit; $i++) {
        $ok = $true
        for ($j = 0; $j -lt $Needle.Length; $j++) {
            if ($Haystack[$i + $j] -ne $Needle[$j]) { $ok = $false; break }
        }
        if ($ok) { return $i }
    }
    return -1
}

if ($PatchNameServer) {
    $meta = $null
    foreach ($dataDir in @('RecRoom_Data', 'Recroom_Release_Data')) {
        $candidate = Join-Path $RecRoomDir "$dataDir\il2cpp_data\Metadata\global-metadata.dat"
        if (Test-Path -LiteralPath $candidate -PathType Leaf) { $meta = $candidate; break }
    }
    if ($null -eq $meta) {
        Write-Warning 'global-metadata.dat not found; namespace bootstrap patch skipped.'
    } else {
        $original = [System.Text.Encoding]::ASCII.GetBytes('https://ns.rec.net/?v=2')
        $nsUrl = if ($NameServerPort -eq 80) { 'http://127.0.0.1:0080/#' } else { "http://127.0.0.1:$NameServerPort/#" }
        $patched  = [System.Text.Encoding]::ASCII.GetBytes($nsUrl)
        if ($original.Length -ne $patched.Length) { throw 'bootstrap literal length mismatch' }
        $bytes = [System.IO.File]::ReadAllBytes($meta)
        $at = Find-Bytes $bytes $patched
        if ($at -ge 0) {
            Write-OK 'Name-server bootstrap already points at 127.0.0.1:80'
        } else {
            $at = Find-Bytes $bytes $original
            if ($at -lt 0) {
                Write-Warning 'Original ns.rec.net bootstrap literal not found; skipped.'
            } else {
                $backup = $meta + '.zeneon-original'
                if (-not (Test-Path -LiteralPath $backup)) { Copy-Item -LiteralPath $meta -Destination $backup -Force }
                [System.Buffer]::BlockCopy($patched, 0, $bytes, $at, $patched.Length)
                [System.IO.File]::WriteAllBytes($meta, $bytes)
                Write-OK "Patched name-server bootstrap in $meta"
            }
        }
    }
}

Write-OK 'Zeneon client patch complete. Launch RecRoom.exe directly (not Recroom_Release.exe).'
