import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ChangeCard } from "../components/ChangeCard";
import { StatusBadge } from "../components/Badges";
import { StatTile } from "../components/StatTile";
import { EmptyState, LoadError, LoadingPage, PageHeading } from "../components/States";
import { Toast } from "../components/Toast";
import { WriteButton } from "../components/WriteButton";
import { api } from "../lib/api";
import { relativeTime } from "../lib/format";

export function DashboardPage() {
  const queryClient = useQueryClient();
  const [toast, setToast] = useState("");
  const fourteenDaysAgo = new Date(Date.now() - 14 * 24 * 60 * 60 * 1000).toISOString();
  const stats = useQuery({ queryKey: ["stats"], queryFn: api.getStats });
  const competitors = useQuery({ queryKey: ["competitors"], queryFn: api.listCompetitors });
  const changes = useQuery({
    queryKey: ["dashboard-changes"],
    queryFn: () => api.listChanges({ limit: 200, sort: "impact", since: fourteenDaysAgo }),
  });
  const run = useMutation({
    mutationFn: api.runPipeline,
    onSuccess: async (result) => {
      setToast(`Pipeline finished: ${result.scraped} scraped · ${result.changes} changes · ${result.errors} errors`);
      await queryClient.invalidateQueries();
    },
  });
  if (stats.isPending || competitors.isPending || changes.isPending) return <LoadingPage />;
  if (stats.isError) return <LoadError error={stats.error} retry={() => void stats.refetch()} />;
  if (competitors.isError) return <LoadError error={competitors.error} retry={() => void competitors.refetch()} />;
  if (changes.isError) return <LoadError error={changes.error} retry={() => void changes.refetch()} />;
  const threats = changes.data
    .filter((change) => change.impact_score !== null)
    .sort((a, b) => (b.impact_score ?? 0) - (a.impact_score ?? 0))
    .slice(0, 5);
  return (
    <div className="page-content">
      <PageHeading
        eyebrow="Market intelligence"
        title="Dashboard"
        description="A clear view of what’s moving in your competitive landscape."
        action={
          <WriteButton className="button button-primary" disabled={run.isPending} onClick={() => run.mutate()}>
            {run.isPending && <span className="spinner" aria-hidden="true" />}
            {run.isPending ? "Running…" : "Run pipeline now"}
          </WriteButton>
        }
      />
      <p className="help-note">A pipeline run can take a few minutes when local LLM scoring is enabled.</p>
      {run.isError && <p className="inline-error" role="alert">{run.error.message}</p>}
      {toast && <Toast message={toast} onDismiss={() => setToast("")} />}
      <section className="stats-grid" aria-label="Dashboard statistics">
        <StatTile label="Competitors monitored" value={stats.data.competitors} tone="blue" />
        <StatTile label="Meaningful changes · 7 days" value={stats.data.meaningful_7d} tone="teal" />
        <StatTile label="High impact · 7 days" value={stats.data.high_impact_7d} tone="red" />
        <StatTile label="Unread changes" value={stats.data.unread} tone="amber" />
      </section>
      <section className="section-block">
        <div className="section-heading">
          <div><h2>Top threats</h2><p>Highest-impact changes detected in the last 14 days.</p></div>
          <Link className="text-link" to="/feed?sort=impact">View all changes →</Link>
        </div>
        {threats.length ? (
          <div className="card-list">{threats.map((change) => <ChangeCard key={change.id} change={change} />)}</div>
        ) : (
          <EmptyState title="No high-impact changes yet">
            Add competitors and run the pipeline to start watching for meaningful moves.
          </EmptyState>
        )}
      </section>
      <section className="section-block">
        <div className="section-heading">
          <div><h2>Competitors</h2><p>Monitoring status and recent activity.</p></div>
          <Link className="text-link" to="/competitors">Manage competitors →</Link>
        </div>
        {competitors.data.length ? (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Competitor</th><th>Status</th><th>Last checked</th><th>Changes</th></tr></thead>
              <tbody>{competitors.data.map((item) => (
                <tr key={item.id}>
                  <td><Link className="table-primary" to={`/competitors/${item.id}`}>{item.name}</Link><span className="table-secondary">{item.url}</span></td>
                  <td><StatusBadge competitor={item} /></td>
                  <td>{item.last_checked_at ? relativeTime(item.last_checked_at) : "Not checked yet"}</td>
                  <td>{item.change_count}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ) : (
          <EmptyState title="No competitors monitored">
            <Link to="/competitors">Add your first competitor</Link> to get started.
          </EmptyState>
        )}
        {stats.data.last_pipeline_run_at && (
          <p className="last-run-note">Last pipeline run {relativeTime(stats.data.last_pipeline_run_at)}</p>
        )}
      </section>
    </div>
  );
}
