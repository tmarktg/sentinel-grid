import { useCallback, useEffect, useState } from "react";
import "./App.css";
import { ackAlert, getAlerts, getFleet } from "./api";
import AlertsPanel from "./components/AlertsPanel";
import FleetGrid from "./components/FleetGrid";
import SensorDetail from "./components/SensorDetail";

const POLL_INTERVAL_MS = 5000;

function healthTier(score) {
  if (score == null) return "unknown";
  if (score >= 90) return "good";
  if (score >= 70) return "warning";
  return "critical";
}

function App() {
  const [fleet, setFleet] = useState({ sensors: [], health_score: null });
  const [alerts, setAlerts] = useState([]);
  const [selectedSensorId, setSelectedSensorId] = useState(null);
  const [error, setError] = useState(null);

  const refresh = useCallback(async () => {
    try {
      const [fleetData, alertsData] = await Promise.all([getFleet(), getAlerts("open")]);
      setFleet(fleetData);
      setAlerts(alertsData);
      setError(null);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, POLL_INTERVAL_MS);
    return () => clearInterval(id);
  }, [refresh]);

  const handleAck = async (alertId) => {
    await ackAlert(alertId);
    refresh();
  };

  const tier = healthTier(fleet.health_score);

  return (
    <div className="app">
      <header className="app-header">
        <h1>Sentinel-Grid</h1>
        <div className={`health-badge health-${tier}`}>
          <span className="health-dot" aria-hidden="true" />
          Fleet health: {fleet.health_score != null ? `${fleet.health_score.toFixed(0)}%` : "—"}
        </div>
      </header>

      {error && <div className="error-banner">API error: {error}</div>}

      <main className="app-main">
        <section className="fleet-section">
          <h2>Fleet</h2>
          <FleetGrid
            sensors={fleet.sensors}
            selectedSensorId={selectedSensorId}
            onSelect={setSelectedSensorId}
          />
        </section>

        <aside className="side-panel">
          <AlertsPanel alerts={alerts} onAck={handleAck} />
          {selectedSensorId && (
            <SensorDetail sensorId={selectedSensorId} onClose={() => setSelectedSensorId(null)} />
          )}
        </aside>
      </main>
    </div>
  );
}

export default App;
