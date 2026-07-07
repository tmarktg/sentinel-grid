const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

async function request(path, options) {
  const resp = await fetch(`${API_BASE_URL}${path}`, options);
  if (!resp.ok) {
    throw new Error(`${options?.method || "GET"} ${path} failed: ${resp.status}`);
  }
  return resp.json();
}

export function getFleet() {
  return request("/api/v1/fleet");
}

export function getSensorHistory(sensorId, minutes = 60) {
  const params = new URLSearchParams({ minutes: String(minutes) });
  return request(`/api/v1/sensors/${encodeURIComponent(sensorId)}/history?${params}`);
}

export function getAlerts(status = "open") {
  const params = new URLSearchParams({ status });
  return request(`/api/v1/alerts?${params}`);
}

export function ackAlert(alertId) {
  return request(`/api/v1/alerts/${alertId}/ack`, { method: "PATCH" });
}
