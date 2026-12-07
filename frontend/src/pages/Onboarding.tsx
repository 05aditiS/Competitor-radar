import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { api, type BusinessProfile } from "../lib/api";
import { emptyProfile } from "../lib/profile";
import { LoadError, LoadingPage } from "../components/States";
import { WriteButton } from "../components/WriteButton";

export function OnboardingPage() {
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
          <WriteButton className="button button-primary full-width" disabled={mutation.isPending}>
            {mutation.isPending ? "Saving…" : "Save business profile"}
          </WriteButton>
        </form>
      </section>
    </main>
  );
}
