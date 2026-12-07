
import { WriteButton } from "./WriteButton";

export function ConfirmDialog({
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
          <WriteButton className="button button-danger" onClick={onConfirm} disabled={busy}>{busy ? "Deleting…" : "Delete competitor"}</WriteButton>
        </div>
      </section>
    </div>
  );
}
