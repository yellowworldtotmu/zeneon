namespace DorkNet.Server.Services;

/// <summary>Single source of truth for the deployment apex domain.
/// Read from <c>DORKNET_DOMAIN</c> env var (or config key
/// <c>Domain:Apex</c>) at startup. Defaults to <c>localhost</c>. Replaces
/// per-controller <c>[Host("api.rec.net","api.localhost")]</c> filters —
/// allowed hosts are derived as <c>{apex}</c> + <c>*.{apex}</c>, fed
/// into HostFilteringMiddleware. Subdomain-discriminating handlers
/// (Cdn vs Img on path "/{*path}") branch on
/// <c>Request.Host.Host.Split('.')[0]</c>.</summary>
public sealed class DomainConfig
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

    public static bool MatchesSubdomain(string host, string prefix)
        => host.StartsWith(prefix + ".", StringComparison.OrdinalIgnoreCase);

    private static string NormalizeScheme(string? value)
    {
        var scheme = string.IsNullOrWhiteSpace(value) ? "https" : value.Trim().TrimEnd(':', '/', '\\').ToLowerInvariant();
        return scheme is "http" or "https" ? scheme : "https";
    }
}
