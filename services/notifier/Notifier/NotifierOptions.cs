namespace Notifier;

public sealed class NotifierOptions
{
    public string ApiBaseUrl { get; set; } = "http://api:8000";
    public string RedisUrl { get; set; } = "redis://redis:6379/0";
    public string? WebhookUrl { get; set; }
    public int PollIntervalSeconds { get; set; } = 15;
}
