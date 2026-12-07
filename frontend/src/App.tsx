import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  BrowserRouter,
  Link,
  NavLink,
  Navigate,
  Outlet,
  Route,
  Routes,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router-dom";
import { ChangeCard } from "./components/ChangeCard";
import {
  ApiError,
  api,
  getApiKey,
  saveApiKey,
  type BusinessProfile,
  type ChangeCategory,
  type Competitor,
  type CompetitorListItem,
} from "./lib/api";

const emptyProfile: BusinessProfile = {
  company_name: "",
  product: "",
  customers: "",
  price_point: "",
  differentiators: "",
};

function isProfileComplete(profile: BusinessProfile): boolean {
  return Boolean(
    profile.company_name.trim() &&
      profile.product.trim() &&
      profile.customers.trim() &&
      profile.price_point.trim() &&
      profile.differentiators.trim(),
  );
}

function LoadingPage({ label = "Loading" }: { label?: string }) {
  return (
    <main className="page-content" aria-label={label}>
      <div className="skeleton skeleton-heading" />
      <div className="skeleton skeleton-line" />
      <div className="skeleton-grid">
        <div className="skeleton skeleton-tile" />
        <div className="skeleton skeleton-tile" />
        <div className="skeleton skeleton-tile" />
      </div>
      <div className="skeleton skeleton-panel" />
    </main>
  );
}

function LoadError({ error, retry }: { error: Error; retry: () => void }) {
  return (
    <div className="state-card error-state" role="alert">
      <h2>We couldn’t load this page</h2>
      <p>{error.message}</p>
      <button className="button button-secondary" onClick={retry}>Try again</button>
    </div>
  );
}

function EmptyState({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="state-card empty-state">
      <span className="empty-mark" aria-hidden="true">↗</span>
      <h2>{title}</h2>
      <p>{children}</p>
    </div>
  );
}

function AppLayout() {
  const profile = useQuery({ queryKey: ["profile"], queryFn: api.getProfile });
  if (profile.isPending) return <LoadingPage label="Loading business profile" />;
  if (profile.isError) return <LoadError error={profile.error} retry={() => void profile.refetch()} />;
  if (!isProfileComplete(profile.data)) return <Navigate to="/onboarding" replace />;
  return (
    <Shell>
      <Outlet />
    </Shell>
  );
}

function Shell({ children }: { children: ReactNode }) {
  const unread = useQuery({ queryKey: ["unread-count"], queryFn: api.getUnreadCount });
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Link className="brand" to="/" aria-label="Competitor Radar home">
          <span className="brand-mark">R</span>
          <span>Competitor <b>Radar</b></span>
        </Link>
        <nav className="main-nav" aria-label="Main navigation">
          <NavLink end to="/" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <span className="nav-icon" aria-hidden="true">⌂</span> Dashboard
          </NavLink>
          <NavLink to="/feed" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <span className="nav-icon" aria-hidden="true">◉</span> Feed
            {unread.data && unread.data.count > 0 && (
              <span className="nav-count" aria-label={`${unread.data.count} unread changes`}>
                {unread.data.count > 99 ? "99+" : unread.data.count}
              </span>
            )}
          </NavLink>
          <NavLink to="/competitors" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <span className="nav-icon" aria-hidden="true">◎</span> Competitors
          </NavLink>
          <NavLink to="/settings" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <span className="nav-icon" aria-hidden="true">⚙</span> Settings
          </NavLink>
        </nav>
        <div className="sidebar-note">
          <span className="status-live" /> Monitoring your market
        </div>
      </aside>
      <div className="mobile-header">
        <Link className="brand" to="/">
          <span className="brand-mark">R</span> Competitor Radar
        </Link>
      </div>
      <div className="mobile-nav" aria-label="Main navigation">
        <NavLink end to="/">Home</NavLink>
        <NavLink to="/feed">Feed{unread.data?.count ? ` (${unread.data.count})` : ""}</NavLink>
        <NavLink to="/competitors">Competitors</NavLink>
        <NavLink to="/settings">Settings</NavLink>
      </div>
      <main className="main-area">{children}</main>
    </div>
  );
}

function ApiKeyNotice() {
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const show = () => setVisible(true);
    window.addEventListener("api-key-required", show);
    return () => window.removeEventListener("api-key-required", show);
  }, []);
  if (!visible) return null;
  return (
    <div className="api-key-notice" role="alert">
      <span>API key required</span>
      <Link to="/settings" onClick={() => setVisible(false)}>Add your key in Settings</Link>
      <button aria-label="Dismiss API key notice" onClick={() => setVisible(false)}>×</button>
    </div>
  );
}

function PageHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <header className="page-heading">
      <div>
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h1>{title}</h1>
        {description && <p className="page-description">{description}</p>}
      </div>
      {action}
    </header>
  );
}

function OnboardingPage() {
  const queryClient = useQueryClient();
  const profile = useQuery({ queryKey: ["profile"], queryFn: api.getProfile });
  const [form, setForm] = useState<BusinessProfile>(emptyProfile);
  const [saved, setSaved] = useState(false);
  const navigate = useNavigate();
  useEffect(() => {
    if (profile.data) setForm(profile.data);
  }, [profile.data]);
  const mutation = useMutation({
    mutationFn: () => api.saveProfile(form),
    onSuccess: async (data) => {
      await queryClient.invalidateQueries({ queryKey: ["profile"] });
      setForm(data);
      setSaved(true);
      navigate("/");
    },
  });
  const update = (key: keyof BusinessProfile, value: string) =>
    setForm((current) => ({ ...current, [key]: value }));
  if (profile.isPending) return <LoadingPage label="Loading business profile" />;
  if (profile.isError) return <LoadError error={profile.error} retry={() => void profile.refetch()} />;
  return (
    <main className="onboarding-screen">
      <Link className="brand onboarding-brand" to="/">
        <span className="brand-mark">R</span> Competitor Radar
      </Link>
      <section className="onboarding-card">
        <p className="eyebrow">A useful signal starts with context</p>
        <h1>Tell Radar what you’re building</h1>
        <p className="page-description">
          Impact scores are relative to your business profile. A competitor move matters
          when it affects your product, customers, or position.
        </p>
        <form className="form-stack" onSubmit={(event) => {
          event.preventDefault();
          mutation.mutate();
        }}>
          <label>Company name
            <input required value={form.company_name} onChange={(event) => update("company_name", event.target.value)} />
          </label>
          <label>Product
            <textarea required rows={2} value={form.product} onChange={(event) => update("product", event.target.value)} />
          </label>
          <label>Customers
            <textarea required rows={2} value={form.customers} onChange={(event) => update("customers", event.target.value)} />
          </label>
          <label>Price point
            <input required value={form.price_point} onChange={(event) => update("price_point", event.target.value)} placeholder="e.g. $40 per month" />
          </label>
          <label>Differentiators
            <textarea required rows={2} value={form.differentiators} onChange={(event) => update("differentiators", event.target.value)} />
          </label>
          {mutation.isError && <p role="alert" className="inline-error">{mutation.error.message}</p>}
          {saved && <p className="success-message">Profile saved.</p>}
          <button className="button button-primary full-width" disabled={mutation.isPending}>
            {mutation.isPending ? "Saving…" : "Save business profile"}
          </button>
        </form>
      </section>
    </main>
  );
}

function DashboardPage() {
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
          <button className="button button-primary" disabled={run.isPending} onClick={() => run.mutate()}>
            {run.isPending && <span className="spinner" aria-hidden="true" />}
            {run.isPending ? "Running…" : "Run pipeline now"}
          </button>
        }
      />
      <p className="help-note">A pipeline run can take a few minutes when local LLM scoring is enabled.</p>
      {run.isError && <p className="inline-error" role="alert">{run.error.message}</p>}
      {toast && <div className="toast" role="status">{toast}<button onClick={() => setToast("")} aria-label="Dismiss">×</button></div>}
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

function StatTile({ label, value, tone }: { label: string; value: number; tone: string }) {
  return <article className={`stat-tile stat-${tone}`}><span>{label}</span><strong>{value}</strong></article>;
}

function relativeTime(value: string): string {
  const seconds = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 1000));
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  if (seconds < 30 * 86400) return `${Math.floor(seconds / 86400)}d ago`;
  return new Date(value).toLocaleDateString();
}

function StatusBadge({ competitor }: { competitor: Pick<Competitor, "status" | "last_error"> }) {
  return (
    <span className={`status-badge status-${competitor.status}`} title={competitor.last_error ?? undefined}>
      <span />{competitor.status}
    </span>
  );
}

function FeedPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const competitors = useQuery({ queryKey: ["competitors"], queryFn: api.listCompetitors });
  const filters = useMemo(() => ({
    competitor_id: searchParams.get("competitor") || undefined,
    category: (searchParams.get("category") || undefined) as ChangeCategory | undefined,
    min_impact: searchParams.has("minImpact") ? Number(searchParams.get("minImpact")) : undefined,
    unread_only: searchParams.get("unread") === "true",
    sort: (searchParams.get("sort") === "impact" ? "impact" : "newest") as "newest" | "impact",
  }), [searchParams]);
  const changes = useInfiniteQuery({
    queryKey: ["feed", filters],
    initialPageParam: 0,
    queryFn: ({ pageParam }) => api.listChanges({ ...filters, limit: 20, offset: pageParam }),
    getNextPageParam: (lastPage, pages) => lastPage.length === 20 ? pages.length * 20 : undefined,
  });
  const queryClient = useQueryClient();
  const markAll = useMutation({
    mutationFn: api.markAllRead,
    onSuccess: () => void queryClient.invalidateQueries(),
  });
  const updateFilter = (key: string, value: string) => {
    const next = new URLSearchParams(searchParams);
    if (value) next.set(key, value);
    else next.delete(key);
    setSearchParams(next);
  };
  if (competitors.isPending || changes.isPending) return <LoadingPage />;
  if (competitors.isError) return <LoadError error={competitors.error} retry={() => void competitors.refetch()} />;
  if (changes.isError) return <LoadError error={changes.error} retry={() => void changes.refetch()} />;
  const items = changes.data.pages.flat();
  return (
    <div className="page-content">
      <PageHeading eyebrow="Intelligence" title="Change feed" description="The latest competitor moves, scored against your business." action={
        <button className="button button-secondary" onClick={() => markAll.mutate()} disabled={markAll.isPending}>
          {markAll.isPending ? "Marking…" : "Mark all as read"}
        </button>
      } />
      {markAll.isError && <p role="alert" className="inline-error">{markAll.error.message}</p>}
      <section className="filter-bar" aria-label="Feed filters">
        <label>Competitor
          <select aria-label="Filter by competitor" value={filters.competitor_id ?? ""} onChange={(event) => updateFilter("competitor", event.target.value)}>
            <option value="">All competitors</option>
            {competitors.data.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}
          </select>
        </label>
        <label>Category
          <select aria-label="Filter by category" value={filters.category ?? ""} onChange={(event) => updateFilter("category", event.target.value)}>
            <option value="">All categories</option>
            {["pricing", "product", "hiring", "messaging", "leadership", "other"].map((item) => <option key={item}>{item}</option>)}
          </select>
        </label>
        <label>Minimum impact
          <select aria-label="Minimum impact" value={filters.min_impact ?? ""} onChange={(event) => updateFilter("minImpact", event.target.value)}>
            <option value="">Any score</option>
            {[5, 6, 7, 8, 9, 10].map((score) => <option value={score} key={score}>{score}+</option>)}
          </select>
        </label>
        <label>Sort
          <select aria-label="Sort changes" value={filters.sort} onChange={(event) => updateFilter("sort", event.target.value)}>
            <option value="newest">Newest</option><option value="impact">Highest impact</option>
          </select>
        </label>
        <label className="checkbox-label"><input type="checkbox" checked={filters.unread_only} onChange={(event) => updateFilter("unread", event.target.checked ? "true" : "")} /> Unread only</label>
      </section>
      {items.length ? (
        <div className="card-list">
          {items.map((change) => <ChangeCard key={change.id} change={change} />)}
          {changes.hasNextPage && (
            <button className="button button-secondary load-more" onClick={() => void changes.fetchNextPage()} disabled={changes.isFetchingNextPage}>
              {changes.isFetchingNextPage ? "Loading…" : "Load more"}
            </button>
          )}
        </div>
      ) : (
        <EmptyState title="No changes match these filters">
          Try widening the filters, or run the pipeline to check your competitors again.
        </EmptyState>
      )}
    </div>
  );
}

function CompetitorsPage() {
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
          <button className="button button-primary form-full" disabled={add.isPending}>{add.isPending ? "Adding…" : "Add competitor"}</button>
        </form>
      </section>
      {toast && <div className="toast" role="status">{toast}<button aria-label="Dismiss" onClick={() => setToast("")}>×</button></div>}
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
                    <button className="text-button" disabled={scrape.isPending} onClick={() => scrape.mutate(item.id)}>Scrape now</button>
                    <button className="text-button" disabled={statusChange.isPending} onClick={() => statusChange.mutate({ competitor: item })}>{item.status === "paused" ? "Resume" : "Pause"}</button>
                    <button className="text-button danger-text" onClick={() => setDeleteTarget(item)}>Delete</button>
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

function ConfirmDialog({
  title,
  description,
  busy,
  onCancel,
  onConfirm,
}: {
  title: string;
  description: string;
  busy: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onCancel();
    }}>
      <section className="modal dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title">
        <h2 id="dialog-title">{title}</h2><p>{description}</p>
        <div className="modal-actions">
          <button className="button button-secondary" onClick={onCancel} disabled={busy}>Cancel</button>
          <button className="button button-danger" onClick={onConfirm} disabled={busy}>{busy ? "Deleting…" : "Delete competitor"}</button>
        </div>
      </section>
    </div>
  );
}

function CompetitorDetailPage() {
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
          <button className="button button-secondary" onClick={() => refresh.mutate()} disabled={refresh.isPending}>
            {refresh.isPending ? "Refreshing…" : "Refresh thesis"}
          </button>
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
            <button className="button button-primary" disabled={update.isPending}>{update.isPending ? "Saving…" : "Save changes"}</button>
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

function SettingsPage() {
  const queryClient = useQueryClient();
  const [apiKey, setApiKey] = useState(getApiKey);
  const [keyMessage, setKeyMessage] = useState("");
  const [previewEnabled, setPreviewEnabled] = useState(true);
  const llm = useQuery({ queryKey: ["llm-status"], queryFn: api.getLlmStatus });
  const crm = useQuery({ queryKey: ["crm-status"], queryFn: api.getCrmStatus });
  const preview = useQuery({ queryKey: ["digest-preview"], queryFn: api.previewDigest, enabled: previewEnabled });
  const testKey = async (event: FormEvent) => {
    event.preventDefault();
    try {
      saveApiKey(apiKey.trim());
      await api.getLlmStatus();
      setKeyMessage("API key accepted. LLM status loaded successfully.");
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["llm-status"] }),
        queryClient.invalidateQueries({ queryKey: ["crm-status"] }),
        queryClient.invalidateQueries({ queryKey: ["digest-preview"] }),
      ]);
    } catch (error) {
      setKeyMessage(error instanceof Error ? error.message : "Could not test API key.");
    }
  };
  const sync = useMutation({
    mutationFn: api.syncCrm,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["crm-status"] }),
  });
  const digest = useMutation({ mutationFn: api.sendDigest });
  return (
    <div className="page-content">
      <PageHeading eyebrow="Workspace" title="Settings" description="Configure access and check your connected intelligence services." />
      <section className="panel settings-panel">
        <div className="settings-title"><div><h2>API key</h2><p>Stored in this browser only and sent with API requests.</p></div><span className="settings-icon">⌘</span></div>
        <form className="api-key-form" onSubmit={testKey}>
          <label htmlFor="api-key">X-API-Key</label>
          <div className="inline-form">
            <input id="api-key" type="password" autoComplete="off" value={apiKey} onChange={(event) => setApiKey(event.target.value)} placeholder="Enter your API key" />
            <button className="button button-primary">Save &amp; test</button>
          </div>
          {keyMessage && <p role="status" className={keyMessage.includes("accepted") ? "success-message" : "inline-error"}>{keyMessage}</p>}
        </form>
      </section>
      <section className="panel settings-panel">
        <div className="settings-title"><div><h2>Local LLM</h2><p>Used to score changes and write strategic theses.</p></div>{llm.data && <HealthPill healthy={llm.data.reachable && llm.data.model_available} />}</div>
        {llm.isPending && <div className="skeleton skeleton-line" />}
        {llm.isError && <LoadError error={llm.error} retry={() => void llm.refetch()} />}
        {llm.data && <div className="integration-grid">
          <IntegrationItem label="Enabled" value={llm.data.enabled ? "Yes" : "No"} />
          <IntegrationItem label="Model" value={llm.data.model} />
          <IntegrationItem label="Reachable" value={llm.data.reachable ? "Yes" : "No"} />
          <IntegrationItem label="Model available" value={llm.data.model_available ? "Yes" : "No"} />
        </div>}
      </section>
      <section className="panel settings-panel">
        <div className="settings-title"><div><h2>Notion CRM</h2><p>Changes that are ready to sync to your CRM.</p></div>{crm.data && <HealthPill healthy={crm.data.configured} label={crm.data.configured ? "Connected" : "Not configured"} />}</div>
        {crm.isPending && <div className="skeleton skeleton-line" />}
        {crm.isError && <LoadError error={crm.error} retry={() => void crm.refetch()} />}
        {crm.data && <>
          <div className="integration-grid">
            <IntegrationItem label="Pending" value={crm.data.pending} />
            <IntegrationItem label="Synced" value={crm.data.synced} />
            <IntegrationItem label="Failed" value={crm.data.failed} />
          </div>
          <button className="button button-secondary" disabled={!crm.data.configured || sync.isPending} onClick={() => sync.mutate()}>
            {sync.isPending ? "Syncing…" : "Sync now"}
          </button>
        </>}
        {sync.isError && <p role="alert" className="inline-error">{sync.error.message}</p>}
        {sync.data && <p role="status" className="success-message">{sync.data.synced} synced · {sync.data.crm_failed} failed</p>}
      </section>
      <section className="panel settings-panel">
        <div className="settings-title"><div><h2>Email digest</h2><p>Preview the next digest or send it to configured recipients.</p></div><span className="settings-icon">✉</span></div>
        <div className="digest-actions">
          <button className="button button-secondary" onClick={() => {
            setPreviewEnabled(true);
            void queryClient.invalidateQueries({ queryKey: ["digest-preview"] });
          }}>Refresh preview</button>
          <button className="button button-primary" disabled={digest.isPending} onClick={() => digest.mutate()}>
            {digest.isPending ? "Sending…" : "Send now"}
          </button>
        </div>
        {preview.isPending && <div className="skeleton skeleton-panel" aria-label="Loading digest preview" />}
        {preview.isError && <LoadError error={preview.error} retry={() => void preview.refetch()} />}
        {preview.data && <iframe className="digest-frame" title="Email digest preview" sandbox="" srcDoc={preview.data} />}
        {digest.isError && <p role="alert" className="inline-error">{digest.error.message}</p>}
        {digest.data && <p role="status" className="success-message">Digest {digest.data.status.replace("_", " ")} · {digest.data.count} changes.</p>}
      </section>
      <section className="profile-link-card">
        <div><h2>Business profile</h2><p>Change the context Radar uses for impact scoring.</p></div>
        <Link className="button button-secondary" to="/onboarding">Edit profile</Link>
      </section>
    </div>
  );
}

function IntegrationItem({ label, value }: { label: string; value: string | number }) {
  return <div className="integration-item"><span>{label}</span><strong>{value}</strong></div>;
}

function HealthPill({ healthy, label }: { healthy: boolean; label?: string }) {
  return <span className={`health-pill ${healthy ? "healthy" : "unhealthy"}`}><span />{label ?? (healthy ? "Healthy" : "Unavailable")}</span>;
}

function NotFoundPage() {
  return <div className="page-content"><EmptyState title="Page not found"><Link to="/">Return to your dashboard</Link>.</EmptyState></div>;
}

export function App() {
  return (
    <BrowserRouter>
      <ApiKeyNotice />
      <Routes>
        <Route path="/onboarding" element={<OnboardingPage />} />
        <Route path="/settings" element={<Shell><SettingsPage /></Shell>} />
        <Route element={<AppLayout />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/feed" element={<FeedPage />} />
          <Route path="/competitors" element={<CompetitorsPage />} />
          <Route path="/competitors/:id" element={<CompetitorDetailPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
