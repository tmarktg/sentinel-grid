using System.Net;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

namespace Notifier.Tests;

public class WebhookNotifierTests
{
    [Fact]
    public async Task NoWebhookUrlConfigured_LogsOnlyAndSucceeds_WithoutMakingHttpCall()
    {
        var handler = new ThrowingHttpMessageHandler(); // would throw if ever invoked
        var httpClient = new HttpClient(handler);
        var options = Options.Create(new NotifierOptions { WebhookUrl = null });
        var notifier = new WebhookNotifier(httpClient, options, NullLogger<WebhookNotifier>.Instance);

        var result = await notifier.NotifyAsync(TestAlerts.Sample(), CancellationToken.None);

        Assert.True(result);
    }

    [Fact]
    public async Task WebhookConfigured_SuccessResponse_ReturnsTrue()
    {
        var handler = new FakeHttpMessageHandler(_ => new HttpResponseMessage(HttpStatusCode.OK));
        var httpClient = new HttpClient(handler);
        var options = Options.Create(new NotifierOptions { WebhookUrl = "https://example.test/webhook" });
        var notifier = new WebhookNotifier(httpClient, options, NullLogger<WebhookNotifier>.Instance);

        var result = await notifier.NotifyAsync(TestAlerts.Sample(), CancellationToken.None);

        Assert.True(result);
        Assert.Equal("https://example.test/webhook", handler.LastRequest?.RequestUri?.ToString());
    }

    [Fact]
    public async Task WebhookConfigured_ErrorResponse_ReturnsFalse()
    {
        var handler = new FakeHttpMessageHandler(_ => new HttpResponseMessage(HttpStatusCode.InternalServerError));
        var httpClient = new HttpClient(handler);
        var options = Options.Create(new NotifierOptions { WebhookUrl = "https://example.test/webhook" });
        var notifier = new WebhookNotifier(httpClient, options, NullLogger<WebhookNotifier>.Instance);

        var result = await notifier.NotifyAsync(TestAlerts.Sample(), CancellationToken.None);

        Assert.False(result);
    }

    [Fact]
    public async Task WebhookConfigured_HttpClientThrows_ReturnsFalseWithoutThrowing()
    {
        var httpClient = new HttpClient(new ThrowingHttpMessageHandler());
        var options = Options.Create(new NotifierOptions { WebhookUrl = "https://example.test/webhook" });
        var notifier = new WebhookNotifier(httpClient, options, NullLogger<WebhookNotifier>.Instance);

        var result = await notifier.NotifyAsync(TestAlerts.Sample(), CancellationToken.None);

        Assert.False(result);
    }
}
