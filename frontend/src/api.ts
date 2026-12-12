import type { User } from "./types";

const SESSION_KEY = "relay-session";

export function getSession(): { access_token: string; user: User } | null {
  try {
    const session = JSON.parse(sessionStorage.getItem(SESSION_KEY) || "null");
    if (session && typeof session.access_token === "string" && session.user?.id)
      return session;
  } catch {
    /* A corrupt or blocked storage entry should show the sign-in screen. */
  }
  return null;
}
export function saveSession(value: { access_token: string; user: User }) {
  sessionStorage.setItem(SESSION_KEY, JSON.stringify(value));
}
export function clearSession() {
  sessionStorage.removeItem(SESSION_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getSession()?.access_token;
  const headers = new Headers(init.headers);
  if (init.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", "Bearer " + token);
  let response: Response;
  try {
    response = await fetch("/api" + path, { ...init, headers });
  } catch {
    throw new ApiError(
      "Cannot reach the server. Check the connection and try again.",
      0,
    );
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map((x: { msg: string }) => x.msg).join("; ")
          : "The request could not be completed.";
    throw new ApiError(message, response.status);
  }
  return body as T;
}

export const money = (paise: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: paise % 100 ? 2 : 0,
  }).format(paise / 100);

export function localDate(value: string, withTime = false) {
  const utc = /Z$|[+-]\d\d:\d\d$/.test(value) ? value : value + "Z";
  return new Date(utc).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
  });
}

export function makeRequestIdentity(payload: unknown) {
  return JSON.stringify(payload);
}
