using System.Net.Http.Json;
using Microsoft.Extensions.Options;
using Notifier.Models;

namespace Notifier;

public interface IWebhookNotifier
{
    Task<bool> NotifyAsync(Alert alert, CancellationToken cancellationToken);
}

// POSTs the alert to WEBHOOK_URL if configured; otherwise logs it
// structurally and reports success -- so a fresh deploy with no webhook
// wired up yet still demonstrates the polling/dedup loop end to end.
public sealed class WebhookNotifier(
    HttpClient httpClient,
    IOptions<NotifierOptions> options,
    ILogger<WebhookNotifier> logger) : IWebhookNotifier
{
    public async Task<bool> NotifyAsync(Alert alert, CancellationToken cancellationToken)
    {
        var webhookUrl = options.Value.WebhookUrl;
        if (string.IsNullOrWhiteSpace(webhookUrl))
        {
            logger.LogInformation(
                "Alert notification (log-only, no WEBHOOK_URL configured): " +
                "AlertId={AlertId} SensorId={SensorId} AlertType={AlertType} Message={Message}",
                alert.Id, alert.SensorId, alert.AlertType, alert.Message);
            return true;
        }

        try
        {
            var response = await httpClient.PostAsJsonAsync(webhookUrl, alert, cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                logger.LogWarning(
                    "Webhook POST for alert {AlertId} failed with status {StatusCode}",
                    alert.Id, response.StatusCode);
                return false;
            }

            logger.LogInformation("Alert {AlertId} dispatched to webhook", alert.Id);
            return true;
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
        {
            logger.LogWarning(ex, "Webhook POST for alert {AlertId} threw", alert.Id);
            return false;
        }
    }
}
