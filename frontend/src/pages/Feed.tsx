import { useMemo } from "react";
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { ChangeCard } from "../components/ChangeCard";
import { EmptyState, LoadError, LoadingPage, PageHeading } from "../components/States";
import { WriteButton } from "../components/WriteButton";
import { api, type ChangeCategory } from "../lib/api";

export function FeedPage() {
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
        <WriteButton className="button button-secondary" onClick={() => markAll.mutate()} disabled={markAll.isPending}>
          {markAll.isPending ? "Marking…" : "Mark all as read"}
        </WriteButton>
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
