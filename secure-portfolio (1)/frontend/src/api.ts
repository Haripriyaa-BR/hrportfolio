export class ApiError extends Error {
  status: number;
  fieldErrors: Record<string, string>;
  constructor(status: number, message: string, fieldErrors: Record<string, string> = {}) {
    super(message);
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

export type User = { id: string; display_name: string; email: string; username: string; created_at: string };
export type SessionInfo = {
  id: string; created_at: string; last_seen_at: string; expires_at: string; ip: string; user_agent: string; current: boolean;
};
export type Me = { user: User; login_at: string; sessions: SessionInfo[] };
export type LoginResult = { user: User; login_at: string; expires_at: string };
export type FileInfo = { id: string; original_name: string; content_type: string; size_bytes: number; created_at: string };

let csrfToken: string | null = null;

async function ensureCsrf(force = false): Promise<string> {
  if (!csrfToken || force) {
    const r = await fetch("/api/auth/csrf", { credentials: "same-origin" });
    if (!r.ok) throw new ApiError(r.status, "Could not start a secure session. Please reload the page.");
    csrfToken = ((await r.json()) as { csrf_token: string }).csrf_token;
  }
  return csrfToken;
}

async function parse(r: Response): Promise<unknown> {
  const text = await r.text();
  try {
    return text ? JSON.parse(text) : null;
  } catch {
    return null;
  }
}

function toError(r: Response, body: unknown): ApiError {
  const b = (body ?? {}) as { detail?: string; errors?: { field: string; message: string }[] };
  const fields: Record<string, string> = {};
  (b.errors ?? []).forEach((e) => {
    if (e.field && !fields[e.field]) fields[e.field] = e.message;
  });
  let msg = b.detail ?? "Something went wrong. Please try again.";
  if (r.status === 429) {
    const wait = r.headers.get("Retry-After");
    msg = `Too many attempts.${wait ? ` Try again in about ${wait} seconds.` : " Please wait a moment."}`;
  } else if (r.status === 403 && !b.detail) {
    msg = "The request was blocked. Reload the page and try again.";
  }
  return new ApiError(r.status, msg, fields);
}

export async function api<T>(path: string, opts: { method?: string; json?: unknown; form?: FormData } = {}): Promise<T> {
  const method = opts.method ?? (opts.json || opts.form ? "POST" : "GET");
  const headers: Record<string, string> = {};
  let body: BodyInit | undefined;
  if (method !== "GET") headers["X-CSRF-Token"] = await ensureCsrf();
  if (opts.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.json);
  } else if (opts.form) body = opts.form;

  let r = await fetch(`/api${path}`, { method, headers, body, credentials: "same-origin" });
  if (r.status === 403 && method !== "GET") {
    // CSRF token may be stale (cookie rotated or expired): fetch a fresh one and retry once.
    headers["X-CSRF-Token"] = await ensureCsrf(true);
    r = await fetch(`/api${path}`, { method, headers, body, credentials: "same-origin" });
  }
  const data = await parse(r);
  if (!r.ok) throw toError(r, data);
  return data as T;
}
