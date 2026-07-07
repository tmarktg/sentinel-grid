using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

namespace Notifier.Tests;

public class AlertPollingServiceTests
{
    private static AlertPollingService CreateService(
        FakeAlertsApiClient apiClient, InMemoryAlertDedupStore dedupStore, FakeWebhookNotifier notifier) =>
        new(
            apiClient,
            dedupStore,
            notifier,
            Options.Create(new NotifierOptions()),
            NullLogger<AlertPollingService>.Instance);

    [Fact]
    public async Task NewAlert_IsNotifiedAndMarked()
    {
        var apiClient = new FakeAlertsApiClient { Alerts = [TestAlerts.Sample(1)] };
        var dedupStore = new InMemoryAlertDedupStore();
        var notifier = new FakeWebhookNotifier();
        var service = CreateService(apiClient, dedupStore, notifier);

        await service.PollOnceAsync(CancellationToken.None);

        Assert.Contains(1, notifier.NotifiedAlertIds);
        Assert.True(dedupStore.Contains(1));
    }

    [Fact]
    public async Task AlreadyNotifiedAlert_IsSkipped()
    {
        var apiClient = new FakeAlertsApiClient { Alerts = [TestAlerts.Sample(1)] };
        var dedupStore = new InMemoryAlertDedupStore();
        await dedupStore.MarkNotifiedAsync(1);
        var notifier = new FakeWebhookNotifier();
        var service = CreateService(apiClient, dedupStore, notifier);

        await service.PollOnceAsync(CancellationToken.None);

        Assert.DoesNotContain(1, notifier.NotifiedAlertIds);
    }

    [Fact]
    public async Task FailedDelivery_IsNotMarkedNotified_SoItRetriesNextPoll()
    {
        var apiClient = new FakeAlertsApiClient { Alerts = [TestAlerts.Sample(1)] };
        var dedupStore = new InMemoryAlertDedupStore();
        var notifier = new FakeWebhookNotifier { ShouldSucceed = false };
        var service = CreateService(apiClient, dedupStore, notifier);

        await service.PollOnceAsync(CancellationToken.None);

        Assert.Contains(1, notifier.NotifiedAlertIds);
        Assert.False(dedupStore.Contains(1));

        // A second poll cycle retries the still-unmarked alert.
        await service.PollOnceAsync(CancellationToken.None);
        Assert.Equal(2, notifier.NotifiedAlertIds.Count(id => id == 1));
    }

    [Fact]
    public async Task MixOfNewAndAlreadyNotifiedAlerts_OnlyNotifiesNewOnes()
    {
        var apiClient = new FakeAlertsApiClient { Alerts = [TestAlerts.Sample(1), TestAlerts.Sample(2)] };
        var dedupStore = new InMemoryAlertDedupStore();
        await dedupStore.MarkNotifiedAsync(1);
        var notifier = new FakeWebhookNotifier();
        var service = CreateService(apiClient, dedupStore, notifier);

        await service.PollOnceAsync(CancellationToken.None);

        Assert.DoesNotContain(1, notifier.NotifiedAlertIds);
        Assert.Contains(2, notifier.NotifiedAlertIds);
    }
}
