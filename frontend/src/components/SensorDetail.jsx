import { useEffect, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getSensorHistory } from "../api";

function ChartTooltip({ active, payload, label }) {
  if (!active || !payload?.length) {
    return null;
  }
  return (
    <div className="chart-tooltip">
      <div className="chart-tooltip-label">{label}</div>
      <div className="chart-tooltip-value">{payload[0].value.toFixed(2)}</div>
    </div>
  );
}

export default function SensorDetail({ sensorId, onClose }) {
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getSensorHistory(sensorId, 60)
      .then((data) => {
        if (!cancelled) {
          setHistory(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err.message);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [sensorId]);

  const chartData = history.map((reading) => ({
    time: new Date(reading.reading_time).toLocaleTimeString(),
    value: reading.value,
  }));

  return (
    <div className="sensor-detail">
      <div className="sensor-detail-header">
        <h2>{sensorId}</h2>
        <button type="button" className="close-button" onClick={onClose} aria-label="Close">
          &times;
        </button>
      </div>

      {loading && <p className="empty-state">Loading history…</p>}
      {error && <p className="error-banner">{error}</p>}
      {!loading && !error && chartData.length === 0 && (
        <p className="empty-state">No history in the last 60 minutes.</p>
      )}
      {!loading && !error && chartData.length > 0 && (
        <ResponsiveContainer width="100%" height={220}>
          <LineChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid stroke="var(--gridline)" strokeDasharray="0" vertical={false} />
            <XAxis
              dataKey="time"
              tick={{ fontSize: 10, fill: "var(--text-muted)" }}
              stroke="var(--baseline)"
              minTickGap={24}
            />
            <YAxis
              tick={{ fontSize: 10, fill: "var(--text-muted)" }}
              stroke="var(--baseline)"
              width={40}
            />
            <Tooltip
              content={<ChartTooltip />}
              cursor={{ stroke: "var(--baseline)", strokeWidth: 1 }}
            />
            <Line
              type="monotone"
              dataKey="value"
              stroke="var(--series-1)"
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}
