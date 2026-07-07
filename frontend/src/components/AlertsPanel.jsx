function AlertItem({ alert, onAck }) {
  return (
    <li className={`alert-item severity-${alert.severity}`}>
      <div className="alert-message">
        <span className="alert-sensor">{alert.sensor_id}</span> — {alert.message}
      </div>
      <div className="alert-meta">
        <span className={`alert-type-label severity-${alert.severity}`}>{alert.alert_type}</span>
        <span>{new Date(alert.opened_at).toLocaleTimeString()}</span>
      </div>
      <button type="button" className="ack-button" onClick={() => onAck(alert.id)}>
        Acknowledge
      </button>
    </li>
  );
}

export default function AlertsPanel({ alerts, onAck }) {
  return (
    <div className="alerts-panel">
      <div className="alerts-panel-header">
        <h2>Active Alerts</h2>
        {alerts.length > 0 && <span className="alert-count-badge">{alerts.length}</span>}
      </div>
      {alerts.length === 0 ? (
        <p className="empty-state">No open alerts.</p>
      ) : (
        <ul className="alerts-list">
          {alerts.map((alert) => (
            <AlertItem key={alert.id} alert={alert} onAck={onAck} />
          ))}
        </ul>
      )}
    </div>
  );
}
