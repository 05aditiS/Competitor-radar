import { Link } from "react-router-dom";
import { EmptyState } from "../components/States";

export function NotFoundPage() {
  return <div className="page-content"><EmptyState title="Page not found"><Link to="/">Return to your dashboard</Link>.</EmptyState></div>;
}
