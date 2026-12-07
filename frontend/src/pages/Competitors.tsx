import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { StatusBadge } from "../components/Badges";
import { ConfirmDialog } from "../components/Modal";
import { EmptyState, PageHeading, LoadingPage, LoadError } from "../components/States";
import { Toast } from "../components/Toast";
import { WriteButton } from "../components/WriteButton";
import { api, type CompetitorListItem } from "../lib/api";
import { relativeTime } from "../lib/format";

export function CompetitorsPage() {
  const queryClient = useQueryClient();
  const competitors = useQuery({ queryKey: ["competitors"], queryFn: api.listCompetitors });
  const [form, setForm] = useState({ name: "", url: "", css_selector: "" });
  const [formError, setFormError] = useState("");
  const [toast, setToast] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<CompetitorListItem | null>(null);
  const add = useMutation({
    mutationFn: () => api.addCompetitor({
      name: form.name.trim(),
      url: form.url.trim(),
      css_selector: form.css_selector.trim() || null,
    }),
    onSuccess: async () => {
      setForm({ name: "", url: "", css_selector: "" });
      setFormError("");
      await queryClient.invalidateQueries({ queryKey: ["competitors"] });
    },
    onError: (error) => setFormError(error.message),
  });
  const statusChange = useMutation({
    mutationFn: ({ competitor }: { competitor: CompetitorListItem }) =>
      api.updateCompetitor(competitor.id, { status: competitor.status === "paused" ? "active" : "paused" }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["competitors"] }),
  });
  const scrape = useMutation({
    mutationFn: (id: string) => api.scrapeCompetitor(id),
    onSuccess: async (result) => {
      setToast(result.change ? (result.change.is_meaningful ? "Scrape complete — a meaningful change was detected." : "Scrape complete — a change was detected.") : "Scrape complete — no change detected.");
      await queryClient.invalidateQueries();
    },
    onError: (error) => setToast(error.message),
  });
  const remove = useMutation({
    mutationFn: (id: string) => api.deleteCompetitor(id),
    onSuccess: async () => {
      setDeleteTarget(null);
      await queryClient.invalidateQueries();
    },
  });
  if (competitors.isPending) return <LoadingPage />;
  if (competitors.isError) return <LoadError error={competitors.error} retry={() => void competitors.refetch()} />;
  return (
    <div className="page-content">
      <PageHeading eyebrow="Your market" title="Competitors" description="Choose the companies and pages Radar should keep an eye on." />
      <section className="panel add-panel">
        <h2>Add competitor</h2>
        <form className="competitor-form" onSubmit={(event: FormEvent) => {
          event.preventDefault();
          setFormError("");
          add.mutate();
        }}>
          <label>Name<input required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
          <label>Website URL<input type="url" required placeholder="https://example.com" value={form.url} onChange={(event) => setForm({ ...form, url: event.target.value })} /></label>
          <label>CSS selector <span className="optional">(optional)</span><input value={form.css_selector} placeholder="main, article, .pricing" onChange={(event) => setForm({ ...form, css_selector: event.target.value })} /></label>
          <p className="form-help">Use a CSS selector to monitor only a specific part of the page, such as a pricing section. Leave blank to monitor the whole page.</p>
          {formError && <p role="alert" className="inline-error form-full">{formError}</p>}
          <WriteButton className="button button-primary form-full" wrapperClassName="form-full" disabled={add.isPending}>{add.isPending ? "Adding…" : "Add competitor"}</WriteButton>
        </form>
      </section>
      {toast && <Toast message={toast} onDismiss={() => setToast("")} />}
      {statusChange.isError && <p role="alert" className="inline-error">{statusChange.error.message}</p>}
      {remove.isError && <p role="alert" className="inline-error">{remove.error.message}</p>}
      <section className="section-block">
        <div className="section-heading"><div><h2>Monitoring list</h2><p>{competitors.data.length} competitors</p></div></div>
        {competitors.data.length ? (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Competitor</th><th>Status</th><th>Last checked</th><th>Changes</th><th><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>{competitors.data.map((item) => (
                <tr key={item.id}>
                  <td><Link className="table-primary" to={`/competitors/${item.id}`}>{item.name}</Link><span className="table-secondary">{item.url}</span></td>
                  <td><StatusBadge competitor={item} /></td>
                  <td>{item.last_checked_at ? relativeTime(item.last_checked_at) : "Not checked yet"}</td>
                  <td>{item.change_count}</td>
                  <td><div className="row-actions">
                    <WriteButton className="text-button" disabled={scrape.isPending} onClick={() => scrape.mutate(item.id)}>Scrape now</WriteButton>
                    <WriteButton className="text-button" disabled={statusChange.isPending} onClick={() => statusChange.mutate({ competitor: item })}>{item.status === "paused" ? "Resume" : "Pause"}</WriteButton>
                    <WriteButton className="text-button danger-text" onClick={() => setDeleteTarget(item)}>Delete</WriteButton>
                  </div></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ) : (
          <EmptyState title="Your watchlist is empty">
            Add a competitor above. You can monitor an entire site or a specific section with a CSS selector.
          </EmptyState>
        )}
      </section>
      {deleteTarget && (
        <ConfirmDialog
          title={`Delete ${deleteTarget.name}?`}
          description="This removes the competitor and its stored snapshots, changes, and thesis. This cannot be undone."
          busy={remove.isPending}
          onCancel={() => setDeleteTarget(null)}
          onConfirm={() => remove.mutate(deleteTarget.id)}
        />
      )}
    </div>
  );
}
