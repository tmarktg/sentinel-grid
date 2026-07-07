using Notifier.Models;

namespace Notifier.Tests;

internal sealed class FakeAlertsApiClient : IAlertsApiClient
{
    public IReadOnlyList<Alert> Alerts { get; set; } = [];

    public Task<IReadOnlyList<Alert>> GetOpenAlertsAsync(CancellationToken cancellationToken) =>
        Task.FromResult(Alerts);
}

internal sealed class InMemoryAlertDedupStore : IAlertDedupStore
{
    private readonly HashSet<int> _notified = [];

    public Task<bool> IsNotifiedAsync(int alertId) => Task.FromResult(_notified.Contains(alertId));

    public Task MarkNotifiedAsync(int alertId)
    {
        _notified.Add(alertId);
        return Task.CompletedTask;
    }

    public bool Contains(int alertId) => _notified.Contains(alertId);
}

internal sealed class FakeWebhookNotifier : IWebhookNotifier
{
    public List<int> NotifiedAlertIds { get; } = [];
    public bool ShouldSucceed { get; set; } = true;

    public Task<bool> NotifyAsync(Alert alert, CancellationToken cancellationToken)
    {
        NotifiedAlertIds.Add(alert.Id);
        return Task.FromResult(ShouldSucceed);
    }
}

internal sealed class FakeHttpMessageHandler(Func<HttpRequestMessage, HttpResponseMessage> responder)
    : HttpMessageHandler
{
    public HttpRequestMessage? LastRequest { get; private set; }

    protected override Task<HttpResponseMessage> SendAsync(
        HttpRequestMessage request, CancellationToken cancellationToken)
    {
        LastRequest = request;
        return Task.FromResult(responder(request));
    }
}

internal sealed class ThrowingHttpMessageHandler : HttpMessageHandler
{
    protected override Task<HttpResponseMessage> SendAsync(
        HttpRequestMessage request, CancellationToken cancellationToken) =>
        throw new HttpRequestException("simulated network failure");
}

internal static class TestAlerts
{
    public static Alert Sample(int id = 1) => new()
    {
        Id = id,
        SensorId = "sensor-002",
        AlertType = "threshold",
        Severity = "critical",
        Message = "rf reading 25.00 is outside bounds [-100.0, -20.0]",
        MetricValue = 25.0,
        ThresholdValue = -20.0,
        Status = "open",
        OpenedAt = DateTimeOffset.UtcNow,
    };
}
