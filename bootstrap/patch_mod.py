#!/usr/bin/env python3
"""Adds optional SingleOriginBaseUrl handling to the Zeneon client mod."""
import pathlib, sys

p = pathlib.Path('DorkNet.ClientMod/Mod.cs')
s = p.read_text(encoding='utf-8-sig')

def must_replace(old, new):
    global s
    if old not in s:
        sys.exit(f'patch_mod: missing text: {old[:90]!r}')
    s = s.replace(old, new, 1)

must_replace(
'''        public static string ServerHost          = "localhost";
''',
'''        public static string ServerHost          = "localhost";
        // Optional single-origin base URL (Codespaces / tunnel), e.g.
        // "https://name-8080.app.github.dev". When set, every *.rec.net
        // request is rewritten to <base>/__dn/<service>/... so no wildcard
        // DNS or local port 80 listener is needed.
        public static string SingleOriginBaseUrl = "";
''')

must_replace(
'''            if (TryGetConfigValue(r, "ServerHost", out var v))           Cfg.ServerHost = v.GetString() ?? Cfg.ServerHost;
''',
'''            if (TryGetConfigValue(r, "ServerHost", out var v))           Cfg.ServerHost = v.GetString() ?? Cfg.ServerHost;
            if (TryGetConfigValue(r, "SingleOriginBaseUrl", out v))       Cfg.SingleOriginBaseUrl = v.GetString() ?? Cfg.SingleOriginBaseUrl;
''')

must_replace(
'''            Log.Msg($"[config] loaded from {path}: ServerHost={Cfg.ServerHost}, PhotonAppId={(string.IsNullOrEmpty(Cfg.PhotonAppId) ? "<unset>" : "<set>")}, " +
                    $"EnableTlsTrustBypass={Cfg.EnableTlsTrustBypass}");
''',
'''            Log.Msg($"[config] loaded from {path}: ServerHost={Cfg.ServerHost}, PhotonAppId={(string.IsNullOrEmpty(Cfg.PhotonAppId) ? "<unset>" : "<set>")}, " +
                    $"EnableTlsTrustBypass={Cfg.EnableTlsTrustBypass}");
            if (!string.IsNullOrEmpty(Cfg.SingleOriginBaseUrl))
                Log.Msg($"[config] single-origin base: {Cfg.SingleOriginBaseUrl}");
''')

old_rewrite = '''    private static void RewriteString(ref string uriString, string label)
    {
        if (string.IsNullOrEmpty(uriString)) return;
        var host = Mod.Cfg.ServerHost;
        if (string.IsNullOrEmpty(host)) return;
        if (uriString.IndexOf(".rec.net", StringComparison.OrdinalIgnoreCase) < 0) return;
        var rewritten = uriString.Replace(".rec.net", "." + host);
        if (rewritten == uriString) return;
        Mod.Log.Msg($"[{label}] {uriString} → {rewritten}");
        uriString = rewritten;
    }

    private static Uri? RewriteUri(Uri uri)
    {
        var host = Mod.Cfg.ServerHost;
        if (string.IsNullOrEmpty(host)) return null;
        if (!uri.Host.EndsWith(".rec.net", StringComparison.OrdinalIgnoreCase)) return null;

        var service = uri.Host[..^".rec.net".Length];
        if (string.IsNullOrWhiteSpace(service)) return null;

        return new UriBuilder(uri)
        {
            Host = service + "." + host,
        }.Uri;
    }
'''
new_rewrite = '''    private static void RewriteString(ref string uriString, string label)
    {
        if (string.IsNullOrEmpty(uriString)) return;
        if (uriString.IndexOf(".rec.net", StringComparison.OrdinalIgnoreCase) >= 0 &&
            Uri.TryCreate(uriString, UriKind.Absolute, out var absolute))
        {
            var rewrittenUri = RewriteUri(absolute);
            if (rewrittenUri is not null)
            {
                var rewrittenText = rewrittenUri.ToString();
                if (rewrittenText != uriString)
                {
                    Mod.Log.Msg($"[{label}] {uriString} → {rewrittenText}");
                    uriString = rewrittenText;
                }
                return;
            }
        }

        var host = Mod.Cfg.ServerHost;
        if (string.IsNullOrEmpty(host)) return;
        if (uriString.IndexOf(".rec.net", StringComparison.OrdinalIgnoreCase) < 0) return;
        var rewritten = uriString.Replace(".rec.net", "." + host);
        if (rewritten == uriString) return;
        Mod.Log.Msg($"[{label}] {uriString} → {rewritten}");
        uriString = rewritten;
    }

    private static Uri? RewriteUri(Uri uri)
    {
        if (!uri.Host.EndsWith(".rec.net", StringComparison.OrdinalIgnoreCase)) return null;
        var service = uri.Host[..^".rec.net".Length];
        if (string.IsNullOrWhiteSpace(service)) return null;

        var singleOrigin = Mod.Cfg.SingleOriginBaseUrl?.Trim().TrimEnd('/');
        if (!string.IsNullOrEmpty(singleOrigin) && Uri.TryCreate(singleOrigin, UriKind.Absolute, out var soBase))
        {
            var basePath = soBase.AbsolutePath.TrimEnd('/');
            var pathAndQuery = uri.PathAndQuery.StartsWith("/") ? uri.PathAndQuery : "/" + uri.PathAndQuery;
            return new Uri($"{soBase.Scheme}://{soBase.Authority}{basePath}/__dn/{service}{pathAndQuery}");
        }

        var host = Mod.Cfg.ServerHost;
        if (string.IsNullOrEmpty(host)) return null;

        return new UriBuilder(uri)
        {
            Host = service + "." + host,
        }.Uri;
    }
'''
must_replace(old_rewrite, new_rewrite)
p.write_text(s, encoding='utf-8')
print('patched', p)
