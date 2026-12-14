import { useState, type FormEvent } from "react";
import { ApiError } from "../api";
import { useAuth } from "../auth";
import { EMAIL_RE, passwordChecks, USERNAME_RE } from "../validation";
import { AccountPanel } from "./AccountPanel";

function Field(props: {
  id: string; label: string; type?: string; value: string; onChange: (v: string) => void;
  error?: string; autoComplete?: string; hint?: string; maxLength?: number;
}) {
  const err = props.error ? `${props.id}-err` : undefined;
  return (
    <div className="field">
      <label htmlFor={props.id}>{props.label}</label>
      <input
        id={props.id}
        type={props.type ?? "text"}
        value={props.value}
        maxLength={props.maxLength ?? 256}
        autoComplete={props.autoComplete}
        aria-invalid={!!props.error}
        aria-describedby={err}
        onChange={(e) => props.onChange(e.target.value)}
      />
      {props.hint && !props.error && <small>{props.hint}</small>}
      {props.error && (
        <small id={err} className="err">
          {props.error}
        </small>
      )}
    </div>
  );
}

function SignupForm({ onDone }: { onDone: (msg: string) => void }) {
  const { signup } = useAuth();
  const [v, setV] = useState({ display_name: "", email: "", username: "", password: "", confirm_password: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof v) => (val: string) => setV((s) => ({ ...s, [k]: val }));
  const checks = passwordChecks(v.password, v.username);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const local: Record<string, string> = {};
    if (v.display_name.trim().length < 2) local.display_name = "Enter at least 2 characters.";
    if (!EMAIL_RE.test(v.email)) local.email = "Enter a valid email address.";
    if (!USERNAME_RE.test(v.username)) local.username = "Use 3 to 30 letters, numbers or underscores.";
    if (checks.some((c) => !c.ok)) local.password = "Your password does not meet all the rules yet.";
    if (v.password !== v.confirm_password) local.confirm_password = "Passwords do not match.";
    setErrors(local);
    setFormError("");
    if (Object.keys(local).length) return;
    setBusy(true);
    try {
      await signup(v);
      onDone("Account created. Log in with your email or username.");
    } catch (err) {
      if (err instanceof ApiError) {
        setErrors(err.fieldErrors);
        setFormError(Object.keys(err.fieldErrors).length ? "Please fix the fields below." : err.message);
      } else setFormError("Network problem. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate aria-label="Create an account">
      <Field id="su-name" label="Display name" value={v.display_name} onChange={set("display_name")} error={errors.display_name} autoComplete="name" maxLength={60} />
      <Field id="su-email" label="Email" type="email" value={v.email} onChange={set("email")} error={errors.email} autoComplete="email" maxLength={254} />
      <Field id="su-user" label="Username" value={v.username} onChange={set("username")} error={errors.username} autoComplete="username" hint="Letters, numbers and underscores." maxLength={30} />
      <Field id="su-pw" label="Password" type="password" value={v.password} onChange={set("password")} error={errors.password} autoComplete="new-password" />
      <ul className="rules" aria-label="Password rules">
        {checks.map((c) => (
          <li key={c.label} className={c.ok ? "ok" : ""}>
            <span aria-hidden="true">{c.ok ? "✓" : "○"}</span> {c.label}
            <span className="sr"> {c.ok ? "met" : "not met"}</span>
          </li>
        ))}
      </ul>
      <Field id="su-pw2" label="Confirm password" type="password" value={v.confirm_password} onChange={set("confirm_password")} error={errors.confirm_password} autoComplete="new-password" />
      {formError && <p className="banner error" role="alert">{formError}</p>}
      <button className="btn primary" disabled={busy}>{busy ? "Creating account…" : "Create account"}</button>
    </form>
  );
}

function LoginForm() {
  const { login } = useAuth();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!identifier.trim() || !password) return setError("Enter your email or username and your password.");
    setBusy(true);
    setError("");
    try {
      await login(identifier, password);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Network problem. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate aria-label="Log in">
      <Field id="li-id" label="Email or username" value={identifier} onChange={setIdentifier} autoComplete="username" maxLength={254} />
      <Field id="li-pw" label="Password" type="password" value={password} onChange={setPassword} autoComplete="current-password" />
      {error && <p className="banner error" role="alert">{error}</p>}
      <button className="btn primary" disabled={busy}>{busy ? "Logging in…" : "Log in"}</button>
    </form>
  );
}

export function MemberArea() {
  const { me, loading } = useAuth();
  const [tab, setTab] = useState<"login" | "signup">("login");
  const [notice, setNotice] = useState("");

  if (loading) return <p className="empty" role="status">Checking your session…</p>;
  if (me) return <AccountPanel />;

  return (
    <div className="member">
      <p className="prose">
        Browsing this site does not need an account. Create one to open the member area, where you can manage your own
        profile, sessions and private files.
      </p>
      <div className="tabs" role="tablist" aria-label="Account options">
        {(["login", "signup"] as const).map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} className={tab === t ? "on" : ""} onClick={() => { setTab(t); setNotice(""); }}>
            {t === "login" ? "Log in" : "Sign up"}
          </button>
        ))}
      </div>
      {notice && <p className="banner ok" role="status">{notice}</p>}
      <div role="tabpanel">
        {tab === "login" ? <LoginForm /> : <SignupForm onDone={(m) => { setNotice(m); setTab("login"); }} />}
      </div>
    </div>
  );
}
