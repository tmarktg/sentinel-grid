using Microsoft.Extensions.Options;
using Notifier;
using StackExchange.Redis;

var builder = WebApplication.CreateBuilder(args);

builder.Logging.ClearProviders();
builder.Logging.AddJsonConsole();
// HttpClientFactory's built-in per-request logging is noisy at a 15s poll
// cadence; keep this project's own log lines (alert notified/skipped,
// poll failures) as the signal instead.
builder.Logging.AddFilter("System.Net.Http.HttpClient", LogLevel.Warning);

var notifierOptions = new NotifierOptions
{
    ApiBaseUrl = builder.Configuration["API_BASE_URL"] ?? "http://api:8000",
    RedisUrl = builder.Configuration["REDIS_URL"] ?? "redis://redis:6379/0",
    WebhookUrl = builder.Configuration["WEBHOOK_URL"],
    PollIntervalSeconds = int.TryParse(builder.Configuration["POLL_INTERVAL_SECONDS"], out var seconds)
        ? seconds
        : 15,
};
builder.Services.AddSingleton(Options.Create(notifierOptions));

builder.Services.AddSingleton<IConnectionMultiplexer>(_ =>
    ConnectionMultiplexer.Connect(RedisConnection.ParseToConfigurationOptions(notifierOptions.RedisUrl)));
builder.Services.AddSingleton<IAlertDedupStore, RedisAlertDedupStore>();

builder.Services.AddHttpClient<IAlertsApiClient, AlertsApiClient>(client =>
{
    client.BaseAddress = new Uri(notifierOptions.ApiBaseUrl);
});
builder.Services.AddHttpClient<IWebhookNotifier, WebhookNotifier>();

builder.Services.AddHostedService<AlertPollingService>();

var app = builder.Build();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

app.Run();
