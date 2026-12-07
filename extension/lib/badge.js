export function formatBadgeText(count) {
  const total = Number(count);
  if (!Number.isFinite(total) || total <= 0) return "";
  return total > 99 ? "99+" : String(Math.floor(total));
}
