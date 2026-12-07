
export function StatTile({ label, value, tone }: { label: string; value: number; tone: string }) {
  return <article className={`stat-tile stat-${tone}`}><span>{label}</span><strong>{value}</strong></article>;
}
