# Security model — Prompt Architect desktop

Scope: the local desktop build (Tauri shell + `pa-backend` sidecar on loopback).
This document states the trust boundaries, what the capability token does and
does not protect, and the residual risks that are accepted for a single-user
local application.

## Assets

| Asset | Location | Why it matters |
|-------|----------|----------------|
| Integrity key (`SYSTEM_KEY`) | `PA_SYSTEM_KEY` env, or `.system_key` in the data dir | HMAC key that signs approved outputs and authenticates `/shutdown` |
| Groq API key | `GROQ_API_KEY` env, or `.groq_key` in the data dir | Billing/quota-bearing cloud credential |
| Capability token | Process memory only; emitted once on stdout as `PA_TOKEN=…` | Authorizes private HTTP endpoints for this sidecar instance |
| Prompt history / library | Data dir SQLite + files | User content, may be sensitive |

## Trust boundaries

1. **Sidecar ↔ OS.** The HTTP server binds `127.0.0.1` only. There is no LAN
   exposure.
2. **Sidecar ↔ Tauri shell.** The shell spawns the sidecar, passes the system
   key through the environment, and receives the capability token over stdout,
   then exposes it to the webview over Tauri IPC. The token is never served by
   an HTTP discovery endpoint.
3. **Webview ↔ sidecar.** Every request from the UI carries `x-pa-token`. The
   frontend only attaches it to relative backend paths; absolute external URLs
   never receive it.
4. **Browser-only development.** Without the Tauri shell there is no IPC token,
   so development uses `PA_DEV=1`. This explicitly disables the token check and
   must never be used for a distributed build.

## Threats and mitigations

### Another local user reads or replaces secrets

- The data directory is part of the trust boundary, not just the files:
  `_secure_data_dir` requires the directory to be owned by the current user.
  If the mode is looser than `0700`, it tightens the directory to `0700` and
  continues. If the path is not a directory, is owned by another user, or
  cannot be restricted to `0700`, startup fails closed with an explicit error.
  This prevents another user from replacing `.system_key` (which would allow
  forging local signatures).
- **Permission normalization is deliberate.** A correctly owned directory
  created with a looser mode (for example `0755` by an older version) is
  tightened to `0700` and the app continues; only directory metadata changes,
  never file contents. The action is logged as
  `Restricted data directory … to 0700`. A foreign owner or a directory that
  cannot be restricted is **not** repaired automatically: the app refuses to
  start, and no data is moved or deleted.
- `.system_key` and `.groq_key` are written atomically with `mkstemp` +
  `fchmod(0600)` + `fsync` + `os.replace`, so they never exist with looser
  permissions and are never observed half-written.
- Existing secret files are re-checked on read: a foreign owner is rejected
  (the Groq key is ignored and the user is asked to re-enter it); a loose mode
  is tightened to `0600`.

### A local process or web page calls private endpoints

- All endpoints except `/health` and `/status` require the per-instance token
  (default deny). The public allowlist is an explicit constant; a newly added
  route is private automatically.
- Token comparison uses `hmac.compare_digest`.
- The token is random per process (`secrets.token_urlsafe(32)`), so it cannot be
  guessed or reused across restarts.
- A malicious web page cannot read the token: the custom header triggers a CORS
  preflight, and the allowed origins are limited to the local dev origins and
  `tauri://localhost`. Requests without the token receive `403`.

### The development escape hatch leaks into production

- The Tauri shell injects `PA_PACKAGED=1` when spawning the sidecar.
- `_resolve_auth_required` returns `True` whenever `PA_PACKAGED=1`, regardless
  of `PA_DEV`. A user environment variable therefore cannot disable auth in a
  packaged build. `PA_DEV=1` only works for a manually started, unpackaged
  backend.

### Token leakage through logs or diagnostics

- The backend prints the token exactly once, as `PA_TOKEN=…`, for the shell to
  consume. It is never logged by the application logger and never returned by
  an HTTP endpoint.
- The Tauri shell replaces the value with `PA_TOKEN=<redacted>` before echoing
  sidecar stdout. Tests assert the token does not appear in captured logs.
- Error responses use an `incident_id` instead of echoing exception text, so
  internal paths/values are not reflected to the client.

### Shutdown abuse

- `POST /shutdown` requires both the capability token (middleware) and the
  system key in `X-Shutdown-Key`. A request with only one of them is rejected.

## Residual risks (accepted)

- **Same-user malware / compromised account.** Any process running as the same
  user can read the data directory, attach to the sidecar, or call the Tauri
  IPC bridge. The token raises the bar against cross-origin/web attacks, not
  against code already executing as the user.
- **Root / debugger.** A privileged attacker can read process memory or the
  environment. Local secrets cannot be protected from root.
- **Windows ACLs.** POSIX `0700`/`0600` enforcement is skipped on Windows; the
  application relies on the user-profile ACLs there. This is a known,
  documented limitation.
- **Loopback is unencrypted.** Traffic is local plain HTTP. It is not exposed to
  the network, but a local sniffer with sufficient privileges could observe it.
- **Token caching.** The frontend keeps the token in memory for the lifetime of
  the webview. If the sidecar restarted with a new token, the cached client
  would receive `403` until the app is restarted; the sidecar is not restarted
  independently in normal operation.
- **Availability.** A local process can still DoS the loopback port or the
  sidecar; this model protects confidentiality/integrity, not availability.
