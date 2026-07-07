using Microsoft.Extensions.Options;

namespace Notifier;

// Polls open alerts on an interval, dedups via Redis, and dispatches
// (webhook or log) exactly-once per alert -- a webhook failure leaves the
// alert unmarked so the next poll retries it, matching the rest of this
// project's "never silently drop" resilience philosophy.
public sealed class AlertPollingService(
    IAlertsApiClient apiClient,
    IAlertDedupStore dedupStore,
    IWebhookNotifier notifier,
    IOptions<NotifierOptions> options,
    ILogger<AlertPollingService> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var interval = TimeSpan.FromSeconds(options.Value.PollIntervalSeconds);
        logger.LogInformation(
            "Notifier starting, poll interval {IntervalSeconds}s", options.Value.PollIntervalSeconds);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await PollOnceAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                logger.LogError(ex, "Poll cycle failed");
            }

            try
            {
                await Task.Delay(interval, stoppingToken);
            }
            catch (TaskCanceledException)
            {
                // Expected on shutdown.
            }
        }
    }

    internal async Task PollOnceAsync(CancellationToken cancellationToken)
    {
        var openAlerts = await apiClient.GetOpenAlertsAsync(cancellationToken);

        foreach (var alert in openAlerts)
        {
            if (await dedupStore.IsNotifiedAsync(alert.Id))
            {
                continue;
            }

            var delivered = await notifier.NotifyAsync(alert, cancellationToken);
            if (delivered)
            {
                await dedupStore.MarkNotifiedAsync(alert.Id);
            }
        }
    }
}
