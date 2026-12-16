#!/usr/bin/env python3
"""Apply Zeneon config-path and CI diagnostic fixes to the repo."""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def patch(rel_path, replacements):
    p = ROOT / rel_path
    s = p.read_text(encoding="utf-8-sig")
    for old, new in replacements:
        if old not in s:
            sys.exit(f"patch_fixes: text not found in {rel_path}: {old[:110]!r}")
        s = s.replace(old, new, 1)
    p.write_text(s, encoding="utf-8")
    print("patched", rel_path)


# 1. Client mod: read config from MelonLoader 0.6.6 UserData (or legacy
#    MelonLoader/UserData), and log HTTP/Uri targets for the smoke test.
patch("DorkNet.ClientMod/Mod.cs", [
    (
'''            var userData = ResolveUserDataDirectory();
            Directory.CreateDirectory(userData);
            DiagnosticsLogPath = Path.Combine(userData, "zeneon-diagnostics.log");
            var path = Path.Combine(userData, "zeneon-clientmod.json");
            if (!File.Exists(path))
            {
                Log.Msg($"[config] no file at {path}; using defaults (ServerHost={Cfg.ServerHost})");
                return;
            }
''',
'''            var userData = ResolveUserDataDirectory();
            Directory.CreateDirectory(userData);
            DiagnosticsLogPath = Path.Combine(userData, "zeneon-diagnostics.log");
            var candidates = new[]
            {
                Path.Combine(userData, "zeneon-clientmod.json"),
                Path.Combine(AppContext.BaseDirectory, "MelonLoader", "UserData", "zeneon-clientmod.json"),
            };
            var path = candidates[0];
            foreach (var candidate in candidates)
            {
                if (File.Exists(candidate))
                {
                    path = candidate;
                    break;
                }
            }
            if (!File.Exists(path))
            {
                Log.Msg($"[config] no file at {string.Join(" or ", candidates)}; using defaults (ServerHost={Cfg.ServerHost})");
                return;
            }
'''
    ),
    (
'''    public static void HttpManagerSendRequestString_Prefix(ref string url)
    {
        RewriteString(ref url, "httpmanager-rewrite");
    }

    public static void HttpManagerSendRequestObject_Prefix(object request)
    {
        RewriteRequestUri(request, "httpmanager-request-rewrite");
    }

    public static void UriStringCtor_Prefix(ref string uriString)
    {
        RewriteString(ref uriString, "uri-rewrite");
    }

    public static void HttpRequestSend_Prefix(object __instance)
    {
        RewriteRequestUri(__instance, "http-rewrite");
    }
''',
'''    public static void HttpManagerSendRequestString_Prefix(ref string url)
    {
        var before = url;
        RewriteString(ref url, "httpmanager-rewrite");
        if (!string.IsNullOrEmpty(before) &&
            (before.IndexOf(".rec.net", StringComparison.OrdinalIgnoreCase) >= 0 ||
             before.IndexOf("127.0.0.1", StringComparison.Ordinal) >= 0 ||
             before.IndexOf("localhost", StringComparison.OrdinalIgnoreCase) >= 0))
        {
            Mod.Log.Msg($"[http-string] {before} => {url}");
        }
    }

    public static void HttpManagerSendRequestObject_Prefix(object request)
    {
        RewriteRequestUri(request, "httpmanager-request-rewrite");
    }

    public static void UriStringCtor_Prefix(ref string uriString)
    {
        if (!string.IsNullOrEmpty(uriString) &&
            (uriString.IndexOf("rec.net", StringComparison.OrdinalIgnoreCase) >= 0 ||
             uriString.IndexOf("127.0.0.1", StringComparison.Ordinal) >= 0 ||
             uriString.IndexOf("localhost", StringComparison.OrdinalIgnoreCase) >= 0))
        {
            Mod.Log.Msg($"[uri-ctor] {uriString}");
        }
        RewriteString(ref uriString, "uri-rewrite");
    }

    public static void HttpRequestSend_Prefix(object __instance)
    {
        try
        {
            var uriProp = __instance?.GetType().GetProperty("Uri", BindingFlags.Public | BindingFlags.Instance);
            if (uriProp?.GetValue(__instance) is Uri dbgUri &&
                (dbgUri.Host.IndexOf("rec.net", StringComparison.OrdinalIgnoreCase) >= 0 ||
                 dbgUri.Host.IndexOf("localhost", StringComparison.OrdinalIgnoreCase) >= 0 ||
                 dbgUri.Host == "127.0.0.1"))
            {
                Mod.Log.Msg($"[http-send] {dbgUri}");
            }
        }
        catch { }
        RewriteRequestUri(__instance, "http-rewrite");
    }
'''
    ),
])

# 2. Patch script: write config for MelonLoader 0.6.6 (root UserData) and
#    keep a legacy copy under MelonLoader/UserData.
patch("tools/patch-zeneon-client.ps1", [
    (
r'''# 4. Mod config.
$userData = Join-Path $RecRoomDir 'MelonLoader§UserData'
New-Item -ItemType Directory -Path $userData -Force | Out-Null
$cfg = [ordered]@{
    ServerHost                 = $ServerHost
    PhotonAppId                = $PhotonAppId
    PhotonVoiceAppId           = if ($PhotonVoiceAppId) { $PhotonVoiceAppId } else { $PhotonAppId }
    PhotonCloudRegion          = $PhotonCloudRegion
    EnableTlsTrustBypass       = $true
    SingleOriginBaseUrl        = $SingleOriginBaseUrl
    QuestMaxTeamSize           = 0
    QuestMaxTeamSizeRooms      = @('CrimsonCauldron', 'Crescendo', 'GoldenTrophy', 'IsleOfLostSkulls', 'TheRiseofJumbotron')
}
$cfgPath = Join-Path $userData 'zeneon-clientmod.json'
$cfg | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $cfgPath -Encoding utf8
Write-OK "Wrote config $cfgPath"
''',
r'''# 4. Mod config. MelonLoader 0.6.6 resolves MelonEnvironment.UserDataDirectory
# to <install root>§UserData, so that is the primary location. A copy is
# also written under MelonLoader§UserData for older loaders and tooling.
$cfg = [ordered]@{
    ServerHost                 = $ServerHost
    PhotonAppId                = $PhotonAppId
    PhotonVoiceAppId           = if ($PhotonVoiceAppId) { $PhotonVoiceAppId } else { $PhotonAppId }
    PhotonCloudRegion          = $PhotonCloudRegion
    EnableTlsTrustBypass       = $true
    SingleOriginBaseUrl        = $SingleOriginBaseUrl
    QuestMaxTeamSize           = 0
    QuestMaxTeamSizeRooms      = @('CrimsonCauldron', 'Crescendo', 'GoldenTrophy', 'IsleOfLostSkulls', 'TheRiseofJumbotron')
}
$cfgJson = $cfg | ConvertTo-Json -Depth 5
foreach ($userData in @((Join-Path $RecRoomDir 'UserData'), (Join-Path $RecRoomDir 'MelonLoader§UserData'))) {
    New-Item -ItemType Directory -Path $userData -Force | Out-Null
    $cfgPath = Join-Path $userData 'zeneon-clientmod.json'
    Set-Content -LiteralPath $cfgPath -Value $cfgJson -Encoding utf8
    Write-OK "Wrote config $cfgPath"
}
'''
    ),
])

# 3. Launcher: default config destination matches MelonLoader 0.6.6.
patch("launcher/Backend/ClientPatcher.cs", [
    (
'''///   "config_dest": "MelonLoader/UserData/zeneon-clientmod.json",  // optional — defaults shown
''',
'''///   "config_dest": "UserData/zeneon-clientmod.json",  // optional — defaults shown
'''
    ),
    (
r'''    // MelonLoader 0.6.x scans <install root>§Mods§ for plugin DLLs —
    // NOT <install root>§MelonLoader§Mods§. UserData is correctly under
    // <install root>§MelonLoader§UserData§ though, since that's what
    // Mod.cs hardcodes when reading its config.
    private const string DefaultPluginDest = "Mods";
    private const string DefaultConfigDest = "MelonLoader/UserData/zeneon-clientmod.json";
''',
r'''    // MelonLoader 0.6.x scans <install root>§Mods§ for plugin DLLs —
    // NOT <install root>§MelonLoader§Mods§. MelonEnvironment.UserDataDirectory
    // resolves to <install root>§UserData§ in MelonLoader 0.6.6, which is
    // where the Zeneon client mod reads its config.
    private const string DefaultPluginDest = "Mods";
    private const string DefaultConfigDest = "UserData/zeneon-clientmod.json";
'''
    ),
])

# 4. Release workflow: client patch manifest config destination.
patch(".github/workflows/release.yml", [
    (
"            config_dest        = 'MelonLoader/UserData/zeneon-clientmod.json'§n",
"            config_dest        = 'UserData/zeneon-clientmod.json'§n",
    ),
])

# 5. Smoke workflow: run server from its output directory (so appsettings.json
#    loads), add config/diagnostic collection paths, wait longer, and accept
#    an optional PHOTON_APP_ID Actions secret.
patch(".github/workflows/client-smoke.yml", [
    (
r'''          $rr = Join-Path $env:RUNNER_TEMP 'rr'
          & .§tools§patch-zeneon-client.ps1 `
            -RecRoomDir $rr `
            -MelonLoaderZip "$env:RUNNER_TEMP§MelonLoader.zip" `
            -ModDll 'DorkNet.ClientMod§bin§Release§Zeneon.ClientMod.dll' `
            -ServerHost 'localhost' `
            -PhotonAppId '00000000-0000-0000-0000-000000000000' `
''',
r'''          $rr = Join-Path $env:RUNNER_TEMP 'rr'
          $photonAppId = '${{ secrets.PHOTON_APP_ID }}'
          if ([string]::IsNullOrWhiteSpace($photonAppId)) { $photonAppId = '00000000-0000-0000-0000-000000000000' }
          & .§tools§patch-zeneon-client.ps1 `
            -RecRoomDir $rr `
            -MelonLoaderZip "$env:RUNNER_TEMP§MelonLoader.zip" `
            -ModDll 'DorkNet.ClientMod§bin§Release§Zeneon.ClientMod.dll' `
            -ServerHost 'localhost' `
            -PhotonAppId $photonAppId `
'''
    ),
    (
r'''          $env:Jwt__Secret = ('z' * 80)
          $env:Photon__AppId = '00000000-0000-0000-0000-000000000000'
          $env:Photon__VoiceAppId = '00000000-0000-0000-0000-000000000000'
''',
r'''          $env:Jwt__Secret = ('z' * 80)
          $photonAppId = '${{ secrets.PHOTON_APP_ID }}'
          if ([string]::IsNullOrWhiteSpace($photonAppId)) { $photonAppId = '00000000-0000-0000-0000-000000000000' }
          $env:Photon__AppId = $photonAppId
          $env:Photon__VoiceAppId = $photonAppId
'''
    ),
    (
r'''          $server = Start-Process -FilePath 'dotnet' -ArgumentList 'DorkNet.Server§bin§Release§net9.0§DorkNet.Server.dll' `
            -WorkingDirectory $PWD `
''',
r'''          $server = Start-Process -FilePath 'dotnet' -ArgumentList 'DorkNet.Server.dll' `
            -WorkingDirectory (Join-Path $PWD 'DorkNet.Server§bin§Release§net9.0') `
'''
    ),
    (
"          Start-Sleep -Seconds 45§n",
"          Start-Sleep -Seconds 60§n",
    ),
    (
"          Start-Sleep -Seconds 60§n          Get-Process | Where-Object { $_.ProcessName -match 'RecRoom|UnityCrash|Melon' } | Select-Object ProcessName,Id,MainWindowTitle | Format-Table -AutoSize§n",
"          Start-Sleep -Seconds 90§n          Get-Process | Where-Object { $_.ProcessName -match 'RecRoom|UnityCrash|Melon' } | Select-Object ProcessName,Id,MainWindowTitle | Format-Table -AutoSize§n",
    ),
    (
r'''            "$rr§MelonLoader§Latest.log",
            "$rr§MelonLoader§Logs§latest.log",
            "$rr§MelonLoader§UserData§zeneon-diagnostics.log",
            "$env:RUNNER_TEMP§server.log",
''',
r'''            "$rr§MelonLoader§Latest.log",
            "$rr§MelonLoader§Logs§latest.log",
            "$rr§UserData§zeneon-clientmod.json",
            "$rr§UserData§zeneon-diagnostics.log",
            "$rr§MelonLoader§UserData§zeneon-clientmod.json",
            "$rr§MelonLoader§UserData§zeneon-diagnostics.log",
            "$env:RUNNER_TEMP§server.log",
'''
    ),
    (
r'''            "$rr§MelonLoader§Latest.log",
            "$rr§MelonLoader§Logs§latest.log",
            "$rr§MelonLoader§UserData§zeneon-diagnostics.log"
''',
r'''            "$rr§MelonLoader§Latest.log",
            "$rr§MelonLoader§Logs§latest.log",
            "$rr§UserData§zeneon-clientmod.json",
            "$rr§UserData§zeneon-diagnostics.log",
            "$rr§MelonLoader§UserData§zeneon-clientmod.json",
            "$rr§MelonLoader§UserData§zeneon-diagnostics.log"
'''
    ),
])

print("all fixes applied")
