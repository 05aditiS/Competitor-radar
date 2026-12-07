import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ChangeCard } from "../components/ChangeCard";
import { StatusBadge } from "../components/Badges";
import { EmptyState, LoadError, LoadingPage, PageHeading } from "../components/States";
import { ApiError, api } from "../lib/api";
import { relativeTime } from "../lib/format";
import { WriteButton } from "../components/WriteButton";

export function CompetitorDetailPage() {
  const { id = "" } = useParams();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [snapshotId, setSnapshotId] = useState("");
  const [toast, setToast] = useState("");
  const competitor = useQuery({ queryKey: ["competitor", id], queryFn: () => api.getCompetitor(id) });
  const changes = useQuery({ queryKey: ["competitor-changes", id], queryFn: () => api.listCompetitorChanges(id) });
  const snapshots = useQuery({ queryKey: ["snapshots", id], queryFn: () => api.listSnapshots(id) });
  const thesis = useQuery({ queryKey: ["thesis", id], queryFn: () => api.getThesis(id) });
  const [editForm, setEditForm] = useState({ name: "", url: "", css_selector: "" });
  useEffect(() => {
    if (competitor.data) setEditForm({
      name: competitor.data.name,
      url: competitor.data.url,
      css_selector: competitor.data.css_selector ?? "",
    });
  }, [competitor.data]);
  const update = useMutation({
    mutationFn: () => api.updateCompetitor(id, {
      name: editForm.name,
      url: editForm.url,
      css_selector: editForm.css_selector.trim() || null,
    }),
    onSuccess: async () => {
      setEditing(false);
      await queryClient.invalidateQueries();
    },
  });
  const refresh = useMutation({
    mutationFn: () => api.refreshThesis(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["thesis", id] });
      setToast("Strategic thesis refreshed.");
    },
  });
  const snapshot = useQuery({
    queryKey: ["snapshot", id, snapshotId],
    queryFn: () => api.getSnapshot(id, snapshotId),
    enabled: Boolean(snapshotId),
  });
  if (competitor.isPending) return <LoadingPage />;
  if (competitor.isError) return <LoadError error={competitor.error} retry={() => void competitor.refetch()} />;
  if (changes.isPending || snapshots.isPending) return <LoadingPage />;
  if (changes.isError) return <LoadError error={changes.error} retry={() => void changes.refetch()} />;
  if (snapshots.isError) return <LoadError error={snapshots.error} retry={() => void snapshots.refetch()} />;
  return (
    <div className="page-content">
      <Link className="back-link" to="/competitors">← All competitors</Link>
      <PageHeading
        eyebrow="Competitor profile"
        title={competitor.data.name}
        description={competitor.data.url}
        action={<StatusBadge competitor={competitor.data} />}
      />
      <a className="external-link" href={competitor.data.url} target="_blank" rel="noreferrer">Visit competitor website ↗</a>
      <section className="thesis-card">
        <div className="thesis-top">
          <div>
            <p className="eyebrow">Strategic thesis</p>
            {thesis.data ? <h2>{thesis.data.headline}</h2> : <h2>Reading their direction</h2>}
          </div>
          <WriteButton className="button button-secondary" onClick={() => refresh.mutate()} disabled={refresh.isPending}>
            {refresh.isPending ? "Refreshing…" : "Refresh thesis"}
          </WriteButton>
        </div>
        {thesis.data ? (
          <>
            <p>{thesis.data.narrative}</p>
            <div className="focus-box"><strong>Recommended focus</strong><p>{thesis.data.recommended_focus}</p></div>
            <p className="last-run-note">Based on {thesis.data.change_count} changes · generated {relativeTime(thesis.data.generated_at)}</p>
          </>
        ) : thesis.isError && thesis.error instanceof ApiError && thesis.error.status === 404 ? (
          <p>Radar needs 2 or more scored changes for this competitor before it can form a strategic thesis. Run a pipeline after monitoring enough changes.</p>
        ) : thesis.isError ? <p role="alert" className="inline-error">{thesis.error.message} <button className="text-button" onClick={() => void thesis.refetch()}>Retry</button></p> : null}
        {refresh.isError && <p role="alert" className="inline-error">{refresh.error.message}</p>}
      </section>
      {editing ? (
        <section className="panel edit-panel">
          <div className="section-heading"><h2>Edit competitor</h2><button className="text-button" onClick={() => setEditing(false)}>Cancel</button></div>
          <form className="form-grid" onSubmit={(event) => { event.preventDefault(); update.mutate(); }}>
            <label>Name<input required value={editForm.name} onChange={(event) => setEditForm({ ...editForm, name: event.target.value })} /></label>
            <label>Website URL<input type="url" required value={editForm.url} onChange={(event) => setEditForm({ ...editForm, url: event.target.value })} /></label>
            <label>CSS selector<input value={editForm.css_selector} onChange={(event) => setEditForm({ ...editForm, css_selector: event.target.value })} /></label>
            {update.isError && <p role="alert" className="inline-error">{update.error.message}</p>}
            <WriteButton className="button button-primary" disabled={update.isPending}>{update.isPending ? "Saving…" : "Save changes"}</WriteButton>
          </form>
        </section>
      ) : (
        <div className="detail-toolbar"><button className="button button-secondary" onClick={() => setEditing(true)}>Edit competitor</button></div>
      )}
      {toast && <p role="status" className="success-message">{toast}</p>}
      <section className="section-block">
        <div className="section-heading"><div><h2>Change history</h2><p>Changes detected on this competitor’s site.</p></div></div>
        {changes.data.length ? <div className="card-list">{changes.data.map((change) => <ChangeCard key={change.id} change={change} showCompetitor={false} />)}</div> : (
          <EmptyState title="No changes recorded">
            Run a scrape from the <Link to="/competitors">competitor list</Link> or wait for the next pipeline.
          </EmptyState>
        )}
      </section>
      <section className="section-block">
        <details className="snapshots-panel">
          <summary>Page snapshots <span>{snapshots.data.length}</span></summary>
          {snapshots.data.length ? (
            <div className="snapshot-list">{snapshots.data.map((item) => (
              <button className="snapshot-row" key={item.id} onClick={() => setSnapshotId(item.id)}>
                <span>{relativeTime(item.scraped_at)}</span><span>{item.char_count.toLocaleString()} characters</span><span>HTTP {item.http_status}</span><span aria-hidden="true">→</span>
              </button>
            ))}</div>
          ) : <p className="empty-inline">No snapshots yet. Scrape the competitor to save the first page capture.</p>}
        </details>
      </section>
      {snapshotId && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setSnapshotId("");
        }}>
          <section className="modal snapshot-modal" role="dialog" aria-modal="true" aria-labelledby="snapshot-title">
            <div className="modal-heading"><h2 id="snapshot-title">Clean page text</h2><button className="text-button" onClick={() => setSnapshotId("")}>Close</button></div>
            {snapshot.isPending && <div className="skeleton skeleton-panel" />}
            {snapshot.isError && <LoadError error={snapshot.error} retry={() => void snapshot.refetch()} />}
            {snapshot.data && <pre className="snapshot-text">{snapshot.data.clean_text}</pre>}
          </section>
        </div>
      )}
    </div>
  );
}
