using StackExchange.Redis;

namespace Notifier;

public static class RedisConnection
{
    // Parses redis://host:port/db -- the format the Python services already
    // use for REDIS_URL -- into StackExchange.Redis's ConfigurationOptions.
    public static ConfigurationOptions ParseToConfigurationOptions(string redisUrl)
    {
        var uri = new Uri(redisUrl);
        var options = new ConfigurationOptions
        {
            EndPoints = { { uri.Host, uri.Port } },
        };

        if (uri.AbsolutePath.Length > 1 && int.TryParse(uri.AbsolutePath.TrimStart('/'), out var db))
        {
            options.DefaultDatabase = db;
        }

        return options;
    }
}
