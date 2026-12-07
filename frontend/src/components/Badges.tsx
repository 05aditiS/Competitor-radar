import type { Competitor } from "../lib/api";

export function StatusBadge({ competitor }: { competitor: Pick<Competitor, "status" | "last_error"> }) {
  return (
    <span className={`status-badge status-${competitor.status}`} title={competitor.last_error ?? undefined}>
      <span />{competitor.status}
    </span>
  );
}
