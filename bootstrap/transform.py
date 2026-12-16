import re, pathlib, sys
root = pathlib.Path('.')

def edit(path, subs, must=True):
    p = root / path
    s = p.read_text(encoding='utf-8-sig')
    for old, new in subs:
        if old not in s:
            if must:
                print('MISSING in', path, ':', old[:80].replace('\n','\\n')); sys.exit(1)
            continue
        s = s.replace(old, new)
    p.write_text(s, encoding='utf-8')
    print('edited', path)

# ---------- DomainConfig ----------
edit('DorkNet.Server/Services/DomainConfig.cs', [(
'''public sealed class DomainConfig
{
    public string Apex { get; }
    public string Scheme { get; }

    public DomainConfig(string apex, string scheme = "https")
    {
        Apex = apex;
        Scheme = NormalizeScheme(scheme);
    }

    public string Sub(string prefix) => $"{prefix}.{Apex}";
    public string Url(string prefix, string path = "")
    {
        var host = string.IsNullOrEmpty(prefix) ? Apex : Sub(prefix);
        if (string.IsNullOrEmpty(path)) return $"{Scheme}://{host}";
        return $"{Scheme}://{host}{(path.StartsWith('/') ? path : "/" + path)}";
    }
''',
'''public sealed class DomainConfig
{
    public string Apex { get; }
    public string Scheme { get; }
    public string? Port { get; }
    public string? SingleOriginBaseUrl { get; }
    public bool SingleOriginEnabled => !string.IsNullOrWhiteSpace(SingleOriginBaseUrl);

    public DomainConfig(string apex, string scheme = "https", string? port = null, string? singleOriginBaseUrl = null)
    {
        Apex = apex;
        Scheme = NormalizeScheme(scheme);
        Port = string.IsNullOrWhiteSpace(port) ? null : port.Trim().TrimStart(':');
        SingleOriginBaseUrl = string.IsNullOrWhiteSpace(singleOriginBaseUrl)
            ? null
            : singleOriginBaseUrl.Trim().TrimEnd('/');
    }

    public string Sub(string prefix) => $"{prefix}.{Apex}";

    /// <summary>URL for a service subdomain, with an optional path suffix.
    /// Empty/null prefix means the apex itself (WWW).</summary>
    public string Url(string prefix, string path = "")
    {
        var host = string.IsNullOrEmpty(prefix) ? Apex : Sub(prefix);
        var authority = Port is null ? host : $"{host}:{Port}";
        var baseUrl = $"{Scheme}://{authority}";
        if (string.IsNullOrEmpty(path)) return baseUrl;
        return baseUrl + (path.StartsWith('/') ? path : "/" + path);
    }

    public string SubUrl(string prefix) => Url(prefix);
    public string AuthIssuer => SubUrl("auth");

    /// <summary>Public URL for a service. Single-origin (tunnel / Codespaces)
    /// deployments expose every service under one origin at
    /// <c>/__dn/{service}</c>, so clients that read this URL never need
    /// wildcard DNS.</summary>
    public string ServiceUrl(string prefix, string path = "")
    {
        if (SingleOriginEnabled)
        {
            var service = string.IsNullOrEmpty(prefix) ? "www" : prefix;
            var baseUrl = $"{SingleOriginBaseUrl}/__dn/{service}";
            if (string.IsNullOrEmpty(path)) return baseUrl;
            return baseUrl + (path.StartsWith('/') ? path : "/" + path);
        }
        return Url(prefix, path);
    }
''')])

# ---------- ServiceCollectionExtensions.AddDomain ----------
edit('DorkNet.Server/Startup/ServiceCollectionExtensions.cs', [(
'''    private static void AddDomain(WebApplicationBuilder builder)
    {
        var apex =
            builder.Configuration["Domain:Apex"]
            ?? Environment.GetEnvironmentVariable("DORKNET_DOMAIN")
            ?? "localhost";
        var scheme = builder.Configuration["Domain:Scheme"] ?? "https";
        builder.Services.AddSingleton(new DomainConfig(apex, scheme));
        var allowedHosts = new[] { apex, "localhost", "127.0.0.1" }
            .Concat(DorkNetRouteOwnership.PublicSubdomains.Select(subdomain => $"{subdomain}.{apex}"))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToArray();
        builder.Services.Configure<Microsoft.AspNetCore.HostFiltering.HostFilteringOptions>(opt =>
        {
            opt.AllowedHosts = allowedHosts;
            opt.AllowEmptyHosts = true;
            opt.IncludeFailureMessage = true;
        });
        Console.WriteLine($"[domain] apex={apex}, allowedHosts=[{string.Join(", ", allowedHosts)}]");
    }
''',
'''    private static void AddDomain(WebApplicationBuilder builder)
    {
        var apex =
            builder.Configuration["Domain:Apex"]
            ?? Environment.GetEnvironmentVariable("DORKNET_DOMAIN")
            ?? "localhost";
        var scheme = builder.Configuration["Domain:Scheme"] ?? "https";
        var port = builder.Configuration["Domain:Port"];
        var singleOriginBaseUrl =
            builder.Configuration["Domain:SingleOriginBaseUrl"]
            ?? Environment.GetEnvironmentVariable("DORKNET_SINGLE_ORIGIN_BASE_URL");
        var domain = new DomainConfig(apex, scheme, port, singleOriginBaseUrl);
        builder.Services.AddSingleton(domain);

        var extraHosts = (builder.Configuration.GetSection("Domain:AllowedHosts").Get<string[]>()
                          ?? Array.Empty<string>())
            .Where(h => !string.IsNullOrWhiteSpace(h))
            .Select(h => h.Trim());
        if (domain.SingleOriginEnabled && Uri.TryCreate(domain.SingleOriginBaseUrl, UriKind.Absolute, out var soUri))
            extraHosts = extraHosts.Append(soUri.Authority).Append(soUri.Host);

        var allowedHosts = new[] { apex, "localhost", "127.0.0.1" }
            .Concat(DorkNetRouteOwnership.PublicSubdomains.Select(subdomain => $"{subdomain}.{apex}"))
            .Concat(extraHosts)
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToArray();
        builder.Services.Configure<Microsoft.AspNetCore.HostFiltering.HostFilteringOptions>(opt =>
        {
            opt.AllowedHosts = allowedHosts;
            opt.AllowEmptyHosts = true;
            opt.IncludeFailureMessage = true;
        });
        Console.WriteLine($"[domain] apex={apex}, scheme={domain.Scheme}, port={domain.Port}, singleOrigin={domain.SingleOriginBaseUrl}, allowedHosts=[{string.Join(", ", allowedHosts)}]");
    }
'''),
(
'''        var supported = (builder.Configuration.GetSection("DorkNet:SupportedVersions").Get<string[]>()
                         ?? new[] { "december_2020_12_18" })
                        .ToHashSet(StringComparer.OrdinalIgnoreCase);
        var defaultKey = builder.Configuration["DorkNet:DefaultClientVersion"]
                         ?? "december_2020_12_18";
''',
'''        var supported = (builder.Configuration.GetSection("DorkNet:SupportedVersions").Get<string[]>()
                         ?? new[] { "january_2021_01_15" })
                        .ToHashSet(StringComparer.OrdinalIgnoreCase);
        var defaultKey = builder.Configuration["DorkNet:DefaultClientVersion"]
                         ?? "january_2021_01_15";
''')])

# ---------- ConfigService ----------
p = root / 'DorkNet.Server/Services/ConfigService.cs'
s = p.read_text(encoding='utf-8-sig')
s = s.replace('''            CdnBaseUri = domain.Url("cdn"),''', '''            CdnBaseUri = domain.ServiceUrl("cdn"),''')
marker = '    public static Dictionary<string, string> BuildServiceUrlMap(DomainConfig domain)'
idx = s.index(marker)
new_tail = '''    public static Dictionary<string, string> BuildServiceUrlMap(DomainConfig domain)
    {
        var map = new Dictionary<string, string>(ServiceSubdomains.Length);
        foreach (var (service, sub) in ServiceSubdomains)
        {
            map[service] = domain.ServiceUrl(sub);
        }
        return map;
    }
}
'''
s = s[:idx] + new_tail
p.write_text(s, encoding='utf-8')
print('edited ConfigService.cs')

# ---------- MiddlewarePipelineExtensions ----------
edit('DorkNet.Server/Startup/MiddlewarePipelineExtensions.cs', [(
'''        var domainCfg = app.Services.GetRequiredService<DomainConfig>();

        if (app.Environment.IsDevelopment())
''',
'''        var domainCfg = app.Services.GetRequiredService<DomainConfig>();

        // Single-origin mode (tunnel / Codespaces): every service is exposed
        // under one host at /__dn/{service}/.... Rewrite those requests into
        // the internal subdomain + path shape BEFORE routing selects an
        // endpoint, so all controllers, static hosts and the SignalR hub work
        // unchanged.
        app.Use(async (ctx, next) =>
        {
            if (domainCfg.SingleOriginEnabled &&
                TryMapSingleOriginPath(ctx.Request.Path, out var service, out var rest))
            {
                ctx.Request.Host = new HostString(service == "www" ? domainCfg.Apex : domainCfg.Sub(service));
                ctx.Request.Path = string.IsNullOrEmpty(rest) ? "/" : rest;
            }

            await next();
        });

        app.UseRouting();

        if (app.Environment.IsDevelopment())
'''),
(
'''                ctx.Response.Redirect(domainCfg.Url("admin", "/"), permanent: false);''',
'''                ctx.Response.Redirect(domainCfg.ServiceUrl("admin", "/"), permanent: false);'''),
(
'''        }).RequireHost(domainCfg.Sub("notify"));
    }
}
''',
'''        }).RequireHost(domainCfg.Sub("notify"));
    }

    private static bool TryMapSingleOriginPath(PathString path, out string service, out PathString rest)
    {
        service = "";
        rest = PathString.Empty;
        if (!path.StartsWithSegments("/__dn", out var tail)) return false;

        var value = tail.Value ?? "";
        if (value.Length <= 1) return false;
        var slash = value.IndexOf('/', 1);
        service = slash < 0 ? value[1..] : value[1..slash];
        if (string.IsNullOrWhiteSpace(service)) return false;

        rest = slash < 0 ? "/" : value[slash..];
        return true;
    }
}
''')])

# ---------- NotificationController URLs ----------
edit('DorkNet.Server/Controllers/API/Notification/V2/NotificationController.cs', [
    ('domain.Url("notify", "/hub/v1")', 'domain.ServiceUrl("notify", "/hub/v1")'),
])

# ---------- Version plugin / versioncheck / appsettings ----------
edit('DorkNet.Server/Versions/Late2020/Late2020VersionPlugin.cs', [(
'''        // Verified working against this server. The canonical
        // private-deployment build the codebase has been developed
        // against since the move to localhost.
        "december_2020_12_18",
''',
'''        // Zeneon targets the January 15, 2021 client build
        // (build ID 20210107, IL2CPP metadata 24.3). The wire format is
        // the Late2020 generation, so the December key stays registered
        // for compatibility tooling; Zeneon's deployment allow-list only
        // accepts the January key.
        "january_2021_01_15",
        "december_2020_12_18",
''')])

edit('DorkNet.Server/Controllers/Auth/VersionCheckController.cs', [(
'''            ["20201210"] = "december_2020_12_18",
''',
'''            ["20210107"] = "january_2021_01_15",
            ["20201210"] = "december_2020_12_18",
'''),
(
'''/// reads from <c>KMJJGELKNAP.MCFMPCNNEBH</c> — for the December build
/// that's the literal string <c>"20201210"</c>. We map raw build IDs''',
'''/// reads from <c>KMJJGELKNAP.MCFMPCNNEBH</c> — for the January 15 2021
/// Zeneon build that's the literal string <c>"20210107"</c> (the
/// December build reports <c>"20201210"</c>). We map raw build IDs''')])

edit('DorkNet.Server/appsettings.json', [
    ('"MOTD": "Welcome to the Rec Room private server!"', '"MOTD": "Welcome to Zeneon!"'),
    ('"CommunityBoardMessage": "Bacon Stinks"', '"CommunityBoardMessage": "Welcome to Zeneon! The 2021 revival is live."'),
    ('"PhotonRoomPrefix": "DorkNet"', '"PhotonRoomPrefix": "Zeneon"'),
    ('"SupportedVersions": [ "december_2020_12_18" ]', '"SupportedVersions": [ "january_2021_01_15" ]'),
    ('"DefaultClientVersion": "december_2020_12_18"', '"DefaultClientVersion": "january_2021_01_15"'),
    ('''    "BuildIdToVersionKey": {
      "20201210": "december_2020_12_18"
    }''',
     '''    "BuildIdToVersionKey": {
      "20210107": "january_2021_01_15",
      "20201210": "december_2020_12_18"
    }'''),
    ('(read from KMJJGELKNAP.MCFMPCNNEBH, e.g. \'20201210\')', '(read from KMJJGELKNAP.MCFMPCNNEBH, e.g. \'20210107\' for the January 15 2021 build)'),
])

for rel in [
    'DorkNet.Server/Controllers/API/Rooms/V2/RoomsController.cs',
    'DorkNet.Server/Controllers/Match/PlayerPresenceController.cs',
    'DorkNet.Server/Controllers/Match/MatchPlayerController.cs',
    'DorkNet.Server/Services/NotificationService.cs',
]:
    p = root / rel
    s = p.read_text(encoding='utf-8-sig')
    n = s.count('20201210')
    s = s.replace('20201210', '20210107')
    p.write_text(s, encoding='utf-8')
    print('edited', rel, '20201210 count', n)

edit('DorkNet.Server/Compat/VersionDetectionMiddleware.cs', [
    ('Update your DorkNet client mod.', 'Update your Zeneon client mod.'),
])

# ---------- Client mod ----------
edit('DorkNet.ClientMod/Mod.cs', [
    ('[assembly: MelonInfo(typeof(DorkNet.ClientMod.Mod), "DorkNet ClientMod", "1.0.0", "Dork Squad")]',
     '[assembly: MelonInfo(typeof(Zeneon.ClientMod.Mod), "Zeneon ClientMod", "1.0.0", "Zeneon Revival")]'),
    ('namespace DorkNet.ClientMod;', 'namespace Zeneon.ClientMod;'),
    ('Log.Msg("=== DorkNet ClientMod loading ===");', 'Log.Msg("=== Zeneon ClientMod loading ===");'),
    ('// DorkNet client mod (MelonLoader IL2CPP). Applies the minimum set of',
     '// Zeneon client mod (MelonLoader IL2CPP). Applies the minimum set of'),
    ('dorknet-diagnostics.log', 'zeneon-diagnostics.log'),
    ('dorknet-clientmod.json', 'zeneon-clientmod.json'),
    ("""        TryPatchByName("RecRoom.Players.PlayerEmotes",
                       "RpcChatEmote",
                       args: new[] { typeof(string) },
                       prefix: nameof(ChatPatches.RpcChatEmote_Prefix));
""",
     """        TryPatchByName("RecRoom.Players.PlayerEmotes",
                       "RpcChatEmote",
                       args: new[] { typeof(string) },
                       prefix: nameof(ChatPatches.RpcChatEmote_Prefix));

        // January 2021 (build 20210107) renamed the chat methods:
        //   LocalSendChatMessage(string, bool)  - local send entry point
        //   RpcChatMessage(string)              - Photon RPC + receive path
        // Keep the 2020 names above for reference/trace and hook the 2021
        // names so chat is visible in the diagnostics log on Zeneon.
        TryPatchByName("RecRoom.Players.PlayerEmotes",
                       "LocalSendChatMessage",
                       args: new[] { typeof(string), typeof(bool) },
                       prefix: nameof(ChatPatches.LocalSendChatMessage_Prefix));
        TryPatchByName("RecRoom.Players.PlayerEmotes",
                       "RpcChatMessage",
                       args: new[] { typeof(string) },
                       prefix: nameof(ChatPatches.RpcChatMessage_Prefix));
"""),
    ("""    public static void RpcChatEmote_Prefix(string message)
    {
        Mod.Log.Msg($"[chat-trace] RpcChatEmote (RPC RECEIVED) msg=\\"{message}\\"");
    }
}""",
     """    public static void RpcChatEmote_Prefix(string message)
    {
        Mod.Log.Msg($"[chat-trace] RpcChatEmote (RPC RECEIVED) msg=\\"{message}\\"");
    }

    // January 2021 (20210107) chat methods - see registration in Mod.cs.
    public static void LocalSendChatMessage_Prefix(string message, bool playAudioForLocalPlayer)
    {
        Mod.Log.Msg($"[chat-trace] LocalSendChatMessage msg=\\"{message}\\" audio={playAudioForLocalPlayer}");
    }

    public static void RpcChatMessage_Prefix(string message)
    {
        Mod.Log.Msg($"[chat-trace] RpcChatMessage (RPC RECEIVED) msg=\\"{message}\\"");
    }
}"""),
])

p = root / 'DorkNet.ClientMod/QuestTeamSize.cs'
s = p.read_text(encoding='utf-8-sig')
s = s.replace('namespace DorkNet.ClientMod', 'namespace Zeneon.ClientMod').replace('using DorkNet.ClientMod', 'using Zeneon.ClientMod')
p.write_text(s, encoding='utf-8')
print('edited QuestTeamSize.cs')

edit('DorkNet.ClientMod/DorkNet.ClientMod.csproj', [
    ('<RootNamespace>DorkNet.ClientMod</RootNamespace>', '<RootNamespace>Zeneon.ClientMod</RootNamespace>'),
    ('<AssemblyName>DorkNet.ClientMod</AssemblyName>', '<AssemblyName>Zeneon.ClientMod</AssemblyName>'),
])

old_tpl = root / 'DorkNet.ClientMod/dorknet-clientmod.json.template'
if old_tpl.exists():
    old_tpl.unlink()
(root / 'DorkNet.ClientMod/zeneon-clientmod.json.template').write_text("""{
  "ServerHost": "{HOST}",
  "PhotonAppId": "{PHOTON_APPID}",
  "PhotonVoiceAppId": "{PHOTON_VOICE_APPID}",
  "PhotonCloudRegion": "{PHOTON_REGION}",
  "EnableTlsTrustBypass": {ENABLE_TLS_TRUST_BYPASS},
  "SingleOriginBaseUrl": "{SINGLE_ORIGIN_BASE_URL}",
  "QuestMaxTeamSize": 0,
  "QuestMaxTeamSizeRooms": [
    "CrimsonCauldron",
    "Crescendo",
    "GoldenTrophy",
    "IsleOfLostSkulls",
    "TheRiseofJumbotron"
  ]
}
""", encoding='utf-8')
print('wrote zeneon-clientmod.json.template')
print('transform complete')
