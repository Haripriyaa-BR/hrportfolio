import { useEffect, useRef } from "react";
import { useAuth } from "../auth";
import { formatDateTime } from "../validation";

export function WelcomeModal() {
  const { welcome, dismissWelcome } = useAuth();
  const btn = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    btn.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && dismissWelcome();
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      prev?.focus?.();
    };
  }, [dismissWelcome]);

  if (!welcome) return null;
  return (
    <div className="overlay" onClick={dismissWelcome}>
      <div className="dialog" role="dialog" aria-modal="true" aria-labelledby="welcome-title" onClick={(e) => e.stopPropagation()}>
        <h2 id="welcome-title">Welcome back, {welcome.name}</h2>
        <p>You logged in on</p>
        <p className="when">{formatDateTime(welcome.loginAt)}</p>
        <p className="hint">Shown in your local time zone. The time is recorded by the server when your login succeeded.</p>
        <button ref={btn} className="btn primary" onClick={dismissWelcome}>
          Continue
        </button>
      </div>
    </div>
  );
}
