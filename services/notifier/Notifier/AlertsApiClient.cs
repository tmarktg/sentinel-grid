using System.Net.Http.Json;
using Notifier.Models;

namespace Notifier;

public interface IAlertsApiClient
{
    Task<IReadOnlyList<Alert>> GetOpenAlertsAsync(CancellationToken cancellationToken);
}

// Talks to the documented public API contract (services/api) only -- the
// same GET /api/v1/alerts?status=open any other consumer would use.
public sealed class AlertsApiClient(HttpClient httpClient, ILogger<AlertsApiClient> logger) : IAlertsApiClient
{
    public async Task<IReadOnlyList<Alert>> GetOpenAlertsAsync(CancellationToken cancellationToken)
    {
        try
        {
            var alerts = await httpClient.GetFromJsonAsync<List<Alert>>(
                "/api/v1/alerts?status=open", cancellationToken);
            return alerts ?? [];
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
        {
            logger.LogWarning(ex, "Failed to fetch open alerts from API");
            return [];
        }
    }
}
