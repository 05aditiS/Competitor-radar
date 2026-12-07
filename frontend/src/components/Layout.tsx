import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, Navigate, Outlet } from "react-router-dom";
import { useBusinessProfile, useUnreadCount } from "../lib/hooks";
import { isProfileComplete } from "../lib/profile";
import { LoadError, LoadingPage } from "./States";

export function AppLayout() {
  const profile = useBusinessProfile();
  if (profile.isPending) return <LoadingPage label="Loading business profile" />;
  if (profile.isError) return <LoadError error={profile.error} retry={() => void profile.refetch()} />;
  if (!isProfileComplete(profile.data)) return <Navigate to="/onboarding" replace />;
  return (
    <Shell>
      <Outlet />
    </Shell>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const unread = useUnreadCount();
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

export function ApiKeyNotice() {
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
