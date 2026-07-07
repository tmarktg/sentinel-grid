using StackExchange.Redis;

namespace Notifier;

public interface IAlertDedupStore
{
    Task<bool> IsNotifiedAsync(int alertId);
    Task MarkNotifiedAsync(int alertId);
}

// Backed by the same Redis instance ingestion/api/analytics already use --
// a new-language consumer reusing shared infra rather than standing up its
// own, and surviving restarts unlike an in-memory set would.
public sealed class RedisAlertDedupStore(IConnectionMultiplexer redis) : IAlertDedupStore
{
    private const string Key = "notifier:notified_alert_ids";

    public async Task<bool> IsNotifiedAsync(int alertId)
    {
        var db = redis.GetDatabase();
        return await db.SetContainsAsync(Key, alertId);
    }

    public async Task MarkNotifiedAsync(int alertId)
    {
        var db = redis.GetDatabase();
        await db.SetAddAsync(Key, alertId);
    }
}
