import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { api, ApiError, type FileInfo } from "../api";
import { useAuth } from "../auth";
import { formatDateTime, formatShort } from "../validation";

function Files() {
  const [files, setFiles] = useState<FileInfo[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    try {
      setFiles(await api<FileInfo[]>("/account/files"));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not load files.");
      setFiles([]);
    }
  }, []);
  useEffect(() => void load(), [load]);

  async function upload(e: FormEvent) {
    e.preventDefault();
    const f = input.current?.files?.[0];
    if (!f) return setError("Choose a file first.");
    const form = new FormData();
    form.append("file", f);
    setBusy(true);
    setError("");
    try {
      await api("/account/files", { form });
      if (input.current) input.current.value = "";
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed.");
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    setError("");
    try {
      await api(`/account/files/${id}/delete`, { method: "POST", json: {} });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Delete failed.");
    }
  }

  return (
    <div className="card">
      <h3>My private files</h3>
      <p className="hint">PNG, JPEG or PDF, up to 2 MB. Only you can download these. Files are not scanned for viruses.</p>
      <form onSubmit={upload} className="inline">
        <label htmlFor="file" className="sr">Choose a file</label>
        <input id="file" ref={input} type="file" accept=".png,.jpg,.jpeg,.pdf" />
        <button className="btn" disabled={busy}>{busy ? "Uploading…" : "Upload"}</button>
      </form>
      {error && <p className="banner error" role="alert">{error}</p>}
      {files === null ? (
        <p className="empty" role="status">Loading files…</p>
      ) : files.length === 0 ? (
        <p className="empty">No files yet. Upload one to see it here.</p>
      ) : (
        <ul className="rows">
          {files.map((f) => (
            <li key={f.id}>
              <span>
                <a href={`/api/account/files/${f.id}`}>{f.original_name}</a>
                <small> {(f.size_bytes / 1024).toFixed(1)} KB, {formatShort(f.created_at)}</small>
              </span>
              <button className="link" onClick={() => remove(f.id)} aria-label={`Delete ${f.original_name}`}>Delete</button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function AccountPanel() {
  const { me, refresh, logout } = useAuth();
  const [name, setName] = useState(me?.user.display_name ?? "");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  if (!me) return null;

  async function save(e: FormEvent) {
    e.preventDefault();
    try {
      await api("/account/profile", { json: { display_name: name } });
      await refresh();
      setMsg({ ok: true, text: "Display name saved." });
    } catch (err) {
      setMsg({ ok: false, text: err instanceof ApiError ? (err.fieldErrors.display_name ?? err.message) : "Could not save." });
    }
  }

  async function revoke(id: string, current: boolean) {
    try {
      await api(`/account/sessions/${id}/revoke`, { method: "POST", json: {} });
      if (current) await logout();
      else await refresh();
    } catch (err) {
      setMsg({ ok: false, text: err instanceof ApiError ? err.message : "Could not end that session." });
    }
  }

  return (
    <div className="account">
      <div className="card">
        <h3>Your profile</h3>
        <dl>
          <dt>Username</dt><dd>{me.user.username}</dd>
          <dt>Email</dt><dd>{me.user.email}</dd>
          <dt>Member since</dt><dd>{formatShort(me.user.created_at)}</dd>
          <dt>This session started</dt><dd>{formatDateTime(me.login_at)}</dd>
        </dl>
        <form onSubmit={save} className="inline">
          <label htmlFor="dn">Display name</label>
          <input id="dn" value={name} maxLength={60} onChange={(e) => setName(e.target.value)} />
          <button className="btn">Save</button>
        </form>
        {msg && <p className={`banner ${msg.ok ? "ok" : "error"}`} role={msg.ok ? "status" : "alert"}>{msg.text}</p>}
        <button className="btn" onClick={() => void logout()}>Log out</button>
      </div>

      <div className="card">
        <h3>Your active sessions</h3>
        <ul className="rows">
          {me.sessions.map((s) => (
            <li key={s.id}>
              <span>
                {s.current ? "This device" : "Another session"}
                <small> started {formatShort(s.created_at)}, from {s.ip}</small>
              </span>
              <button className="link" onClick={() => revoke(s.id, s.current)}>{s.current ? "Log out here" : "End session"}</button>
            </li>
          ))}
        </ul>
      </div>
      <Files />
    </div>
  );
}
