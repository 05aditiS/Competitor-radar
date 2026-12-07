export function cleanPageTitle(title) {
  return String(title ?? "")
    .replace(/\s+(?:\||[-–—])\s+.*$/, "")
    .trim();
}

export function extractCompetitorName({ ogSiteName, title, hostname } = {}) {
  const siteName = String(ogSiteName ?? "").trim();
  if (siteName) return siteName;

  const cleanedTitle = cleanPageTitle(title);
  if (cleanedTitle) return cleanedTitle;

  const cleanHost = String(hostname ?? "")
    .trim()
    .replace(/^www\./i, "");
  return cleanHost || "Competitor";
}
