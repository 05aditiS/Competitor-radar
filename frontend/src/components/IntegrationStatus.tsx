
export function IntegrationItem({ label, value }: { label: string; value: string | number }) {
  return <div className="integration-item"><span>{label}</span><strong>{value}</strong></div>;
}

export function HealthPill({ healthy, label }: { healthy: boolean; label?: string }) {
  return <span className={`health-pill ${healthy ? "healthy" : "unhealthy"}`}><span />{label ?? (healthy ? "Healthy" : "Unavailable")}</span>;
}
