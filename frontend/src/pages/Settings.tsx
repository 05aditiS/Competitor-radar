import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { IntegrationItem, HealthPill } from "../components/IntegrationStatus";
import { LoadError, PageHeading } from "../components/States";
import { api, getApiKey, saveApiKey } from "../lib/api";
import { WriteButton } from "../components/WriteButton";

export function SettingsPage() {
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
      await queryClient.invalidateQueries({ queryKey: ["auth-config"] });
      const authConfig = await api.getAuthConfig();
      if (authConfig.auth_mode === "writes") {
        setKeyMessage("API key saved. Its access will be checked when you make a change.");
        return;
      }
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
          <WriteButton className="button button-secondary" disabled={!crm.data.configured || sync.isPending} onClick={() => sync.mutate()}>
            {sync.isPending ? "Syncing…" : "Sync now"}
          </WriteButton>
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
          <WriteButton className="button button-primary" disabled={digest.isPending} onClick={() => digest.mutate()}>
            {digest.isPending ? "Sending…" : "Send now"}
          </WriteButton>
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
