import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, api, type ChangeFeedItem } from "../lib/api";
import { WriteButton } from "./WriteButton";

export function impactClass(score: number | null): string {
  if (score === null) return "impact impact-unknown";
  if (score <= 4) return "impact impact-low";
  if (score <= 6) return "impact impact-mid";
  return "impact impact-high";
}

function relativeTime(value: string): string {
  const seconds = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 1000));
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  return `${Math.floor(seconds / 86400)}d ago`;
}

function categoryName(category: string | null): string {
  return category ? category.replaceAll("_", " ") : "Uncategorized";
}

export function ChangeCard({
  change,
  showCompetitor = true,
}: {
  change: ChangeFeedItem;
  showCompetitor?: boolean;
}) {
  const [expanded, setExpanded] = useState(false);
  const [actionError, setActionError] = useState("");
  const queryClient = useQueryClient();
  const detail = useQuery({
    queryKey: ["change", change.id],
    queryFn: () => api.getChange(change.id),
    enabled: expanded,
  });
  const readMutation = useMutation({
    mutationFn: () => api.markChangeRead(change.id),
    onSuccess: () => {
      void queryClient.invalidateQueries();
      setActionError("");
    },
    onError: (error) => setActionError(error.message),
  });
  const scoreMutation = useMutation({
    mutationFn: () => api.enrichChange(change.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["change", change.id] });
      void queryClient.invalidateQueries({ queryKey: ["feed"] });
      setActionError("");
    },
    onError: (error) => {
      setActionError(
        error instanceof ApiError && error.status === 503
          ? `${error.message}. Check that the local LLM is enabled and reachable in Settings.`
          : error.message,
      );
    },
  });
  const scored = change.impact_score !== null;

  return (
    <article className={`change-card ${change.is_read ? "" : "change-unread"}`}>
      <div className="change-main">
        <button
          className="change-expand"
          aria-expanded={expanded}
          onClick={() => setExpanded((open) => !open)}
        >
          <span className="change-title-row">
            {!change.is_read && <span aria-label="Unread" className="unread-dot" />}
            {showCompetitor && <strong>{change.competitor_name}</strong>}
            <span className="category-badge">{categoryName(change.category)}</span>
            <span className={impactClass(change.impact_score)}>
              {scored ? `${change.impact_score}/10` : "Not scored yet"}
            </span>
          </span>
          <span className="change-summary">
            {change.summary || `Not scored yet · ${change.llm_status}`}
          </span>
          <span className="change-meta">{relativeTime(change.detected_at)}</span>
        </button>
        {change.formatted_diff_lines.length > 0 && (
          <ul className="price-diffs" aria-label="Price changes">
            {change.formatted_diff_lines.map((line) => {
              const parts = line.match(/^(.*?)([−+-]?\d+(?:\.\d+)?%)(.*)$/);
              return (
                <li key={line}>
                  {parts ? <>{parts[1]}<span className={parts[2].startsWith("-") || parts[2].startsWith("−") ? "price-down" : "price-up"}>{parts[2]}</span>{parts[3]}</> : line}
                </li>
              );
            })}
          </ul>
        )}
        {change.recommended_action && (
          <p className="recommended-action">
            <span>Recommended</span> {change.recommended_action}
          </p>
        )}
        {change.signals.length > 0 && (
          <div className="signal-list" aria-label="Signals">
            {change.signals.map((signal) => (
              <span className="signal-chip" key={signal}>{signal.replaceAll("_", " ")}</span>
            ))}
          </div>
        )}
        {!change.is_read && (
          <WriteButton
            className="text-button read-button"
            disabled={readMutation.isPending}
            onClick={() => readMutation.mutate()}
          >
            Mark read
          </WriteButton>
        )}
        {actionError && <p className="inline-error" role="alert">{actionError}</p>}
      </div>
      {expanded && (
        <div className="change-detail">
          {detail.isPending && <div className="skeleton skeleton-line" aria-label="Loading details" />}
          {detail.isError && (
            <div className="inline-error" role="alert">
              {detail.error.message}{" "}
              <button className="text-button" onClick={() => void detail.refetch()}>Retry</button>
            </div>
          )}
          {detail.data && (
            <>
              <section>
                <h3>Why it matters</h3>
                <p>{detail.data.impact_justification || "No impact justification yet."}</p>
              </section>
              <div className="text-diff-grid">
                <section className="added-copy">
                  <h3>Added</h3>
                  <p>{detail.data.added_text || "No added text."}</p>
                </section>
                <section className="removed-copy">
                  <h3>Removed</h3>
                  <p>{detail.data.removed_text || "No removed text."}</p>
                </section>
              </div>
              <div className="detail-footer">
                <span>CRM: <strong>{detail.data.crm_status}</strong></span>
                <WriteButton
                  className="button button-secondary"
                  disabled={scoreMutation.isPending}
                  onClick={() => scoreMutation.mutate()}
                >
                  {scoreMutation.isPending ? "Scoring…" : "Re-score"}
                </WriteButton>
              </div>
            </>
          )}
        </div>
      )}
    </article>
  );
}
