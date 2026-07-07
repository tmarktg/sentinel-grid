function SensorCard({ sensor, selected, onSelect }) {
  const statusClass = sensor.is_alerting ? "alerting" : "healthy";

  return (
    <button
      type="button"
      className={`sensor-card ${selected ? "selected" : ""}`}
      onClick={() => onSelect(sensor.sensor_id)}
    >
      <div className="sensor-card-header">
        <span className="sensor-id">{sensor.sensor_id}</span>
        <span className={`status-dot ${statusClass}`} aria-hidden="true" />
      </div>
      <div className="sensor-type">{sensor.sensor_type}</div>
      <div className="sensor-value">
        {sensor.value.toFixed(2)}
        <span className="unit">{sensor.unit}</span>
      </div>
      <div className="sensor-time">{new Date(sensor.reading_time).toLocaleTimeString()}</div>
      <div className={`sensor-status-label ${statusClass}`}>
        {sensor.is_alerting ? "Alerting" : "Healthy"}
      </div>
    </button>
  );
}

export default function FleetGrid({ sensors, selectedSensorId, onSelect }) {
  if (sensors.length === 0) {
    return <p className="empty-state">No sensors reporting yet.</p>;
  }

  return (
    <div className="fleet-grid">
      {sensors.map((sensor) => (
        <SensorCard
          key={sensor.sensor_id}
          sensor={sensor}
          selected={sensor.sensor_id === selectedSensorId}
          onSelect={onSelect}
        />
      ))}
    </div>
  );
}
