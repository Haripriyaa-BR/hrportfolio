export type PasswordCheck = { label: string; ok: boolean };

export function passwordChecks(pw: string, username = ""): PasswordCheck[] {
  return [
    { label: "At least 12 characters", ok: pw.length >= 12 },
    { label: "Contains a letter", ok: /[A-Za-z]/.test(pw) },
    { label: "Contains a number", ok: /\d/.test(pw) },
    { label: "Does not contain your username", ok: !(username.length >= 3 && pw.toLowerCase().includes(username.toLowerCase())) },
  ];
}

export const USERNAME_RE = /^[A-Za-z0-9_]{3,30}$/;
export const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function formatDateTime(iso: string): string {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "full", timeStyle: "long" }).format(new Date(iso));
}

export function formatShort(iso: string): string {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));
}
