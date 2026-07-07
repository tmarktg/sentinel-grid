using System.Text.Json.Serialization;

namespace Notifier.Models;

// Mirrors services/api/app/schemas.py's AlertOut -- the documented public
// contract this service integrates through, nothing internal to the
// Python services. JsonPropertyName maps the API's snake_case field names
// onto normal C# PascalCase properties.
public sealed class Alert
{
    [JsonPropertyName("id")]
    public required int Id { get; init; }

    [JsonPropertyName("sensor_id")]
    public required string SensorId { get; init; }

    [JsonPropertyName("alert_type")]
    public required string AlertType { get; init; }

    [JsonPropertyName("severity")]
    public required string Severity { get; init; }

    [JsonPropertyName("message")]
    public required string Message { get; init; }

    [JsonPropertyName("metric_value")]
    public required double MetricValue { get; init; }

    [JsonPropertyName("threshold_value")]
    public double? ThresholdValue { get; init; }

    [JsonPropertyName("status")]
    public required string Status { get; init; }

    [JsonPropertyName("opened_at")]
    public required DateTimeOffset OpenedAt { get; init; }

    [JsonPropertyName("acknowledged_at")]
    public DateTimeOffset? AcknowledgedAt { get; init; }
}
