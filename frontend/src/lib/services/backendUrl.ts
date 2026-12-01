/**
 * Single source of truth for the FastAPI backend base URL.
 * Resolves Tauri dynamic port when running in the desktop shell.
 */

import { isTauriRuntime } from "./tauri";

let cachedBaseUrl: string | null = null;
let cachedToken: string | null = null;
let resolvePromise: Promise<string> | null = null;

const DEFAULT_URL = "http://127.0.0.1:8000";

function envDefault(): string {
  return (
    (import.meta.env.VITE_HTTP_BACKEND_ENDPOINT as string | undefined) ||
    (import.meta.env.VITE_API_URL as string | undefined) ||
    DEFAULT_URL
  );
}

/**
 * Per-instance capability token, delivered by the Tauri shell over IPC.
 * Returns null outside Tauri (browser-only dev requires PA_DEV=1 backend-side).
 */
export async function getBackendToken(): Promise<string | null> {
  if (cachedToken) return cachedToken;
  if (!isTauriRuntime()) return null;
  try {
    const { invoke } = await import("@tauri-apps/api/core");
    const token = await invoke<string>("get_backend_token");
    if (token) {
      cachedToken = token;
      return token;
    }
  } catch (err) {
    console.warn("[backendUrl] capability token discovery failed:", err);
  }
  return null;
}

export async function resolveBackendBaseUrl(force = false): Promise<string> {
  if (cachedBaseUrl && !force) return cachedBaseUrl;
  if (resolvePromise && !force) return resolvePromise;

  resolvePromise = (async () => {
    // Prefer Tauri-discovered sidecar port. Fail closed: never guess 8000 in
    // the desktop shell — another local service could be listening there.
    if (isTauriRuntime()) {
      const { invoke } = await import("@tauri-apps/api/core");
      const port = await invoke<number>("get_backend_port");
      if (!port || Number(port) <= 0) {
        throw new Error("Backend sidecar port was not discovered");
      }
      cachedBaseUrl = `http://127.0.0.1:${port}`;
      return cachedBaseUrl;
    }

    cachedBaseUrl = envDefault();
    return cachedBaseUrl;
  })();

  try {
    return await resolvePromise;
  } finally {
    resolvePromise = null;
  }
}

export function getCachedBackendBaseUrl(): string {
  return cachedBaseUrl || envDefault();
}

export function setBackendBaseUrl(url: string): void {
  cachedBaseUrl = url.replace(/\/$/, "");
}

export async function backendFetch(
  path: string,
  init?: RequestInit
): Promise<Response> {
  const base = await resolveBackendBaseUrl();
  const url = path.startsWith("http")
    ? path
    : `${base}${path.startsWith("/") ? path : `/${path}`}`;

  const headers = new Headers(init?.headers);
  // Only attach the capability token to requests for our own backend. An
  // absolute external URL must never receive it.
  const isBackendRequest = !path.startsWith("http");
  const token = isBackendRequest ? await getBackendToken() : null;
  if (token && !headers.has("x-pa-token")) {
    headers.set("x-pa-token", token);
  }

  return fetch(url, { ...init, headers });
}
