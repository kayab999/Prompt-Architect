# Release Checklist — 1.0.3

## Stable 1.0.3 (built 2026-12-01)

Status: **built and validated at source level; installed-app check and
publication pending.** MIT License.

### Artifact (1.0.3, built 2026-12-01)

- Version: `1.0.3` (backend `/status`, `package.json`, `tauri.conf.json`,
  `Cargo.toml`, `Cargo.lock` all aligned).
- Deb: `frontend/src-tauri/target/release/bundle/deb/Prompt Architect_1.0.3_amd64.deb`
  - SHA-256: `c4b981d3a6e515c405feaf2864e6766dc67f8280000716925d8baa541df8a71e`
  - Version `1.0.3`, arch `amd64`, depends `libwebkit2gtk-4.1-0, libgtk-3-0`.
  - Embeds `/usr/lib/Prompt Architect/LICENSE` (MIT).
- Sidecar (`pa-backend-x86_64-unknown-linux-gnu`, embedded in the deb):
  - SHA-256: `3e8076dcf6f028103cf70432bf0de41100029b3432e280f2954497ecf49ffada`
  - Byte-identical to `dist/pa-backend` and `frontend/src-tauri/binaries/…`.

### Orphan-prevention fix (post-install finding)

- Reproduced: killing the UI by signal left `pa-backend` alive with the PID
  lock held; the next launch then failed with exit code 1.
- Fix: Tauri passes `PA_UI_PID`; `backend/app/sidecar_lifecycle.py` watches it
  and terminates the sidecar (removing its lock) when the shell disappears.
  Not armed when `PA_UI_PID` is unset (manual runs).
- Tests: `backend/tests/test_sidecar_lifecycle.py` (10 cases) plus a functional
  run: watched process killed → sidecar exits, PID file removed.
- Normal window close still uses the Tauri `CloseRequested` handshake and was
  re-verified clean (no orphans, PID file removed).
- Sidecar smoke (fixed port 8801): `/status` → `1.0.3`, token length 43,
  `/models` 403 without token and 200 with token, Groq catalog
  `['openai/gpt-oss-120b', 'openai/gpt-oss-20b']`.
- P13 (opt-in, `PA_RUN_REAL_OLLAMA=1`): 1 passed.
- Gates: `ci/gates.sh` green (ruff 0, pytest 204 passed + 1 skipped, npm build,
  npm test:unit 6/6, svelte-check 0 errors, cargo check/test 10/10).
- License: MIT (`LICENSE`, Copyright © 2026 Carlos), declared in
  `package.json`, `Cargo.toml` and `bundle.license`.

### Pending for 1.0.3

- [x] Installed via `apt install --allow-downgrades --reinstall` (2026-12-01):
      `dpkg -l` → `1.0.3`, `/usr/bin/pa-backend` SHA-256 `3e8076dc…ffada`,
      `/usr/lib/Prompt Architect/LICENSE` present (1063 bytes, MIT).
- [x] Installed-app check (2026-12-01): the app launches, `/status` → `1.0.3`,
      sidecar receives `PA_UI_PID=<shell pid>`, Groq catalog shows only the two
      GPT-OSS models.
- [x] SIGTERM of the UI: sidecar exited on its own within ~2 s and removed the
      PID lock. Backend log: `Desktop shell (PID 109800) is gone; shutting down
      sidecar.` No orphan processes.
- [x] Normal window close: clean exit, no orphans, PID lock removed.
- [x] Commit and annotated tag `v1.0.3` created on 2026-12-01 (owner
      authorized; local only — no remote push).
- [ ] Groq real generation with an API key (known pending, non-blocking by
      owner decision).

---

## Candidate 1.0.3-rc.6 (F-05 integrated, historical)

Status: **built, installed, and click-through accepted (11/11 PASS); Groq generation
deferred (no API key configured).** No commit, tag, or Release has been created.

### Candidate artifact (rc.6, built 2026-11-28)

- Version: `1.0.3-rc.6`.
- Deb: `frontend/src-tauri/target/release/bundle/deb/Prompt Architect_1.0.3-rc.6_amd64.deb`
  - SHA-256: `330c694ed6298cafa9a3e50377bb48cd7512344cb92d20c932cf5dfff03c25f4`
  - Version: `1.0.3-rc.6`, arch `amd64`, depends `libwebkit2gtk-4.1-0, libgtk-3-0`.
- Sidecar (`pa-backend-x86_64-unknown-linux-gnu`, embedded in the deb):
  - SHA-256: `8d4a688eb6b82ec4cf03293fbbc7cd1c40887e1d5f4c3983d4f6321d9e91d7f5`
  - Byte-identical to `dist/pa-backend` and `frontend/src-tauri/binaries/pa-backend-x86_64-unknown-linux-gnu`.
- Sidecar smoke (PA_PACKAGED=1, PA_DEV=1, fixed port 8799): token length 43,
  `/status` version `1.0.3-rc.6`, private endpoints 403 without token / 200
  with token. `/models` Groq catalog: `['openai/gpt-oss-120b', 'openai/gpt-oss-20b']`
  (retired models removed — F-05 verified on installed build).
- P13 (opt-in, `PA_RUN_REAL_OLLAMA=1`): 1 passed.
- Gates: `ci/gates.sh` green (ruff 0, pytest 204 passed + 1 skipped, npm build,
  npm test:unit 6/6, svelte-check 0 errors, cargo check/test 10/10).
- Installed via `apt install` (2026-11-28): `dpkg -l` reports `1.0.3-rc.6`,
  `/usr/bin/pa-backend` SHA-256 `8d4a688e…1d7f5` (matches embedded sidecar).

### Click-through rc.6 (completed 2026-11-28)

All 11 points verified on the installed rc.6 instance, both resolutions:

- [x] 1. Provider select: options visible and legible.
- [x] 2. Model select: legible, models correspond to the active provider.
- [x] 3. Persona select: options visible and loaded.
- [x] 4. Ollama → Groq: valid model selection (no stale Ollama model retained).
- [x] 5. Groq → Ollama: valid model selection (no stale Groq model retained).
- [x] 6. History: open and close.
- [x] 7. History: scroll and persistence.
- [x] 8. 1920×1080: no clipping or deformed panels.
- [x] 9. 1366×768: correct layout and scroll.
- [x] 10. Close window: sidecar terminated without orphans.
- [x] 11. Logs: no false Uvicorn warning.

F-05 specific checks:

- [x] Groq selector shows only `openai/gpt-oss-120b` and `openai/gpt-oss-20b`;
      retired `llama-3.1-8b-instant` / `llama-3.3-70b-versatile` are gone.
- [x] Local generation with Ollama (Qwen 2.5 0.5B) works end-to-end.
- [ ] Groq real generation (`openai/gpt-oss-120b` / `openai/gpt-oss-20b`) —
      **deferred**: no Groq API key configured in this environment. Catalog
      exposure is verified; provider compatibility must be confirmed with a key.

Observations:
- No visual glitches or illegible text on either monitor.
- Interface otherwise unchanged from RC5-B.
- Language-quality observations in model responses are non-blocking and belong
  to the v1.1 benchmark, not to this consolidation.

### Documentation and license (rc.6)

- [x] README aligned to `1.0.3-rc.6` (status, artifact path, bug-report version).
- [x] CHANGELOG updated with F-05, artifact hashes, click-through and license.
- [x] Traceability bundle recorded in `docs/RC6_TRACEABILITY.md` (source HEAD,
      changed-file inventory, per-file SHA-256, artifact hashes).
- [x] LICENSE decided by the owner: **MIT**, Copyright © 2026 Carlos
      (`LICENSE` added; README updated).
- [ ] Embed license metadata in `package.json` / `Cargo.toml` / deb control in
      the stable `1.0.3` build (rc.6 artifact is not rebuilt).

### Pending for stable 1.0.3

- [ ] Groq real generation with an API key (catalog already verified).
- [ ] Stable bump `1.0.3` + rebuild (includes license metadata).
- [ ] Commit, annotated tag, publication (owner authorization).

---

## Candidate 1.0.3-rc.5 / RC5-B (validated, historical)

Status: **RC5-B click-through completed (11/11 PASS); source gates green; installed-app
validation passed.** No commit, tag, or Release has been created.

### F-03A — completion verification (P0)

- [x] `CompletionInfo` contract in `backend/app/models.py` (mandatory on
      functional HTTP 200 `/generate` responses).
- [x] Fail-closed normalization in `backend/app/architect.py`
      (`signal_present` computed on raw values).
- [x] Ollama captures `done`/`done_reason`; Groq validates `choices` and
      captures `finish_reason` (empty choices → `ProviderError`/502).
- [x] Pipeline gate before AutoFix/governance; incomplete output keeps the
      sanitized candidate but is never signed.
- [x] HTTP contract preserved: incomplete → 200 soft-fail; timeout → 504;
      provider error → 502; internal (missing completion) → 500 + incident id.
- [x] U1–U24, I1–I11, P1–P13 implemented.
- [x] P13 executed against real Ollama (`qwen2.5:0.5b`, `num_predict=1`):
      `done_reason="length"`, `success:false`, `integrity_signature:null`,
      `completion.reason="length"`. Reconciled evidence in
      `docs/P13_TRUNCATION_EVIDENCE.md`: adapter raw, post-sanitize text,
      `_reject` candidate and partial candidate are all `"Certainly"`
      (single execution); output AutoFix did not run; `signal_present=true`.
- [x] `ruff` 0 findings; `pytest` 204 passed + 1 skipped (P13 opt-in);
      `npm run build`; `npm run test:unit` 6/6; `svelte-check` 0 errors;
      `cargo check`; `cargo test` 10/10; `ci/gates.sh` green.

### Punto A — version coherence

- [x] `APP_VERSION`, `frontend/package.json`, `tauri.conf.json`, `Cargo.toml`
      and `Cargo.lock` all report `1.0.3-rc.4`.
- [x] `backend/tests/test_version_coherence.py` compares `/status` with every
      packaged metadata file.

### Punto B — provider/model filtering

- [x] Pure logic extracted to `frontend/src/lib/modelFilter.ts`.
- [x] Four functional cases (Ollama-only, Groq-only, Ollama→Groq, Groq→Ollama)
      plus invariants in `frontend/tests/modelFilter.test.mjs`.
- [x] `npm run test:unit` enforced by `ci/gates.sh`.

### Punto C — `@apply` warnings provenance

- [x] `HistorySidebar.svelte:58` and `Button.svelte:17` warnings are
      svelte-check CSS-parser false positives (Tailwind `@apply` runs later).
- [x] Production CSS verified: scrollbar thumb compiles to
      `border-radius:9999px` + `background-color:rgb(30 41 59 …)`; button hover
      compiles to `--tw-translate-y:-.125rem` + `transform`.

### Traceability of rc.5 builds (two instances — resolved)

There are two `.deb` files that were both produced under the label
`1.0.3-rc.5`. They are NOT interchangeable and must not be confused.

| Instance | Built | Deb SHA-256 | Sidecar SHA-256 | /status | Verdict |
|---|---|---|---|---|---|
| A (superseded) | 2026-11-28 (first) | `73ab2209130fdc8471295c9b108dde33c422abf34a8a7aabf6240fb44c4e042c` | `eb9f7f6eb4f09dfb4fca2d7b4838a2aa9eb763671c026b7bf7b526a176a83825` | `1.0.3-rc.4` (sidecar was still the rc.4 binary) | **Invalid as rc.5** — version mismatch between frontend (rc.5) and sidecar (rc.4). Do not install or test. |
| B (effective) | 2026-11-28 (second) | `17b3878d78de49ec991379ced6ecef47794eb5344444e2eb8957fa97baf2decd` | `bfb8fdd70a3ff586a61fe03da2bb9712a08f5c81fea997bd93d60e3e7117e959` | `1.0.3-rc.5` | **Installed and validated** (sidecar smoke green). |

- **Installed instance:** B (`17b3878d…2decd`). Verified via `dpkg -l` and
  `/usr/bin/pa-backend` SHA-256 (`bfb8fdd7…e959`).
- **Reason for the discrepancy:** the sidecar is a PyInstaller one-file binary
  and is not rebuilt by `tauri build`. Instance A was produced before the
  sidecar was rebuilt for rc.5, so it embedded the rc.4 sidecar. Instance B
  was produced after `./scripts/build_sidecar.sh` ran with `APP_VERSION=1.0.3-rc.5`.
  PyInstaller output is also non-deterministic, so the sidecar hash differs
  between builds even for identical source.
- **Source reference:** branch `main`, HEAD `424d72714263cfa414f6dd28bd2e7dd2a1f30de7`
  (`release: SHA-256 checksums for 1.0.2 artifacts`), with 70 uncommitted modified
  files. No commit, tag or branch exists for 1.0.3. The worktree is the source of
  truth until an explicit commit is authorized.
- **Policy:** instance A is preserved in the build directory for the record but must
  not be installed, tested or published. Instance B is the only rc.5 candidate.
  RC6 will be a fresh build (new hashes) and will not reuse either artifact.

### Candidate artifact (rc.5, instance B, built 2026-11-28)

- Version: `1.0.3-rc.5`.
- Deb: `frontend/src-tauri/target/release/bundle/deb/Prompt Architect_1.0.3-rc.5_amd64.deb`
  - SHA-256: `17b3878d78de49ec991379ced6ecef47794eb5344444e2eb8957fa97baf2decd`
  - Version: `1.0.3-rc.5`, arch `amd64`, depends `libwebkit2gtk-4.1-0, libgtk-3-0`.
- Sidecar (`pa-backend-x86_64-unknown-linux-gnu`, embedded in the deb):
  - SHA-256: `bfb8fdd70a3ff586a61fe03da2bb9712a08f5c81fea997bd93d60e3e7117e959`
  - Byte-identical to `dist/pa-backend` and `frontend/src-tauri/binaries/pa-backend-x86_64-unknown-linux-gnu`.
- Sidecar smoke (PA_PACKAGED=1, PA_DEV=1, fixed port 8793): token length 43,
  `/status` version `1.0.3-rc.5`, private endpoints 403 without token / 200
  with token, empty input 422, shutdown 403 without key. Real `/generate`:
  `success:false` (governance, S001/SPEC), `completion={"completed":true,...}`,
  `integrity_signature:null`. Sidecar terminated when the UI process exited.
- Installed via `apt install` (2026-11-28): `dpkg -l` reports `1.0.3-rc.5`,
  `/usr/bin/pa-backend` SHA-256 `bfb8fdd7…e959` (matches embedded sidecar).

### UI findings (UI-3, applied in rc.5)

1. **Native select rendering (contrast):** fixed by adding
   `color-scheme: dark` to `select.premium-input` in `frontend/src/app.css`.
   The production CSS now contains `color-scheme:dark`. Needs on-device
   confirmation on the installed app (the capture tooling cannot read native
   select pixels reliably).
   - Status: applied, pending visual confirmation.
2. **1366×768 layout:** applied `min-w-0`/`w-full` to the grid and panels plus
   `overflow-x-hidden` on the container. Needs on-device confirmation on the
   actual 1360×768 display.
   - Status: applied, pending visual confirmation.

### Click-through rc.5-B (completed 2026-11-28)

All 11 points verified on the installed instance B:

- [x] 1. Provider select: options visible and legible.
- [x] 2. Model select: legible, models correspond to the active provider.
- [x] 3. Persona select: options visible and loaded.
- [x] 4. Ollama → Groq: valid model selection (no stale Ollama model retained).
- [x] 5. Groq → Ollama: valid model selection (no stale Groq model retained).
- [x] 6. History: open and close.
- [x] 7. History: scroll and persistence.
- [x] 8. 1920×1080: no clipping or deformed panels.
- [x] 9. 1366×768: correct layout and scroll.
- [x] 10. Close window: sidecar terminated without orphans.
- [x] 11. Logs: no false Uvicorn warning.

Observations:
- Groq catalog still shows retired models (`llama-3.1-8b-instant`, `llama-3.3-70b-versatile`) — expected in RC5 (F-05 pending RC6).
- Visualizer mode: only "nano banana pro" target engine with 4 presets (architecture, product/typography, stress test, experimental).
- Real-time monitor: CPU/RAM displayed correctly.
- History sidebar (right) opens correctly.
- Settings gear: API key input window functional.
- Generate test (Ollama, "porfavor revisa mi software de manera profesional"): returned structured response (Context/Task/Format). No visual glitches or illegible text on either monitor.

---

## Candidate 1.0.3-rc.1 (frozen historical record)

Status: **candidate frozen, packaged smoke green, installed-app validation passed (auth/data/termination); human click-through pending.**
No commit, tag, or Release has been created for this candidate.

## 1. Automated gates (source tree)

| # | Command | What it proves | Result |
|---|---------|----------------|--------|
| 1 | `grep` checks in `ci/gates.sh` | No active `print()` in `backend/app`, no weak default keys, non-empty CSP, no hardcoded `/home/carlos` in app code, no `localhost:8000` in UI sources, pipeline does not import MicroVM/tribunal | PASS |
| 2 | `ruff check backend/app backend/tests` | No unused/undefined names or broken imports | PASS (0 findings) |
| 3 | `PYTHONPATH=. pytest tests -q` (in `backend/`) | Governance acceptance, auth, error contract, credentials, hardening, integration | PASS (138 passed) |
| 4 | `npm run build` (in `frontend/`) | Production SvelteKit build succeeds | PASS |
| 5 | `npm run check` (in `frontend/`) | `svelte-check` type/component diagnostics | PASS (0 errors, 2 CSS `@apply` warnings) |

`./ci/gates.sh` runs all five and exits 0.

### What `gates.sh` does NOT cover

- `cargo check` / release build of the Tauri shell.
- PyInstaller build of the sidecar (`scripts/build_sidecar.sh`).
- Tauri `.deb` bundling (`npm run tauri build -- --bundles deb`).
- Smoke test of the packaged sidecar extracted from the `.deb`.
- Installed-app behavior (launcher environment, data compatibility).
- Human UI click-through.
- Windows-specific behavior (POSIX permission checks are skipped there).

## 2. Candidate artifact (frozen)

- Version under test: `1.0.3-rc.1`. The definitive bump to `1.0.3` happens only
  after explicit human acceptance.
- Artifact: `frontend/src-tauri/target/release/bundle/deb/Prompt Architect_1.0.3-rc.1_amd64.deb`
- SHA-256: `ade279a62d5b97dd8d34702a9c46df58c11b20f32ddcf841e4780c17e0a6785d`
- Payload: `usr/bin/pa-backend` SHA-256
  `a9b653b4af0768c4306451932c09eb0378e12d6d266e45dec5b067b640863313`,
  byte-identical to `frontend/src-tauri/binaries/pa-backend-x86_64-unknown-linux-gnu`.
- Declared dependencies: `libwebkit2gtk-4.1-0, libgtk-3-0`.
- Identity check before install:
  ```bash
  DEB="$HOME/prompt_architect/frontend/src-tauri/target/release/bundle/deb/Prompt Architect_1.0.3-rc.1_amd64.deb"
  sha256sum "$DEB"
  dpkg-deb -f "$DEB" Package Version Architecture Depends
  ```
- **Do not rebuild or modify the candidate during validation.**

## 3. Packaged sidecar smoke (done)

Executed with `PA_PACKAGED=1 PA_DEV=1` on the sidecar extracted from the exact
`.deb`. 14/14 checks passed:

- [x] `PA_TOKEN` emitted once, 43 characters.
- [x] `/health` public → 200.
- [x] `/status` public → 200, version `1.0.3-rc.1`.
- [x] `GET /settings/groq` without token → 403.
- [x] `GET /settings/groq` with token → 200.
- [x] `PA_PACKAGED=1` + `PA_DEV=1` still requires the token → 403.
- [x] Whitespace-only `user_input` → 422.
- [x] `/generate` contract: `success:false` with `S001, SPEC` and
      `integrity_signature:null` (the P1 regression, end to end), or a valid
      signature only when `success:true`.
- [x] `/shutdown` without token → 403.
- [x] `/shutdown` with token but wrong `X-Shutdown-Key` → 403.
- [x] Token absent from the log except the single `PA_TOKEN=` IPC line.
- [x] `/shutdown` with token + system key → 200.
- [x] Process exits cleanly.

### Approval / rejection / tamper matrix (done, packaged sidecar, temp DATA_DIR)

Using `qwen2.5:0.5b` and profile `prompt_engineer`:

| Case | Input | Result |
|------|-------|--------|
| Rejection | `xml_sections` (explicit XML sections) | `success:false`, `S001, SPEC`, no signature |
| Approval | `copy_exact` (copy the three XML sections) | `success:true`, 1 iteration, signed |
| Approval | `labeled` (Context/Task/Format labels) | `success:true`, 1 iteration, signed |
| Verify | original text + signature | `verified: true` |
| Tamper | original text + `" tampered"` | `verified: false` |

Approved input for the human click-through:
```
Write a refined prompt with three sections: Context, Task, Format.
Context: software testing and regression prevention.
Task: summarize the benefits of automated tests for engineers.
Format: three Markdown bullet points.
```

## 4. Installed-app authentication check (completed 2026-11-27)

This validates the launcher, not only the sidecar binary.

1. Close every instance (`pgrep -af 'prompt-architect-ui|pa-backend'`).
2. Launch the installed app inheriting `PA_DEV=1`:
   ```bash
   PA_DEV=1 /usr/bin/prompt-architect-ui > /tmp/opencode/pa_installed.log 2>&1 &
   ```
3. Discover the sidecar port (`[Tauri] Backend discovered on port: N` or `ss -ltnp`).
4. Check the boundary:
   ```bash
   curl -s -o /dev/null -w '%{http_code}\n' "http://127.0.0.1:$PORT/health"        # 200
   curl -s -o /dev/null -w '%{http_code}\n' "http://127.0.0.1:$PORT/settings/groq" # 403
   ```
5. Prove the launcher injected the protection:
   ```bash
   PID=$(pgrep -n pa-backend)
   tr '\0' '\n' < "/proc/$PID/environ" | grep -E '^(PA_PACKAGED|PA_DEV)='
   ```
   `PA_PACKAGED=1` must be present; `PA_DEV=1` must not disable auth.
6. Token leakage:
   - `/tmp/opencode/pa_installed.log` must contain `PA_TOKEN=<redacted>`, never
     a 43-character token value.
   - `~/.local/share/prompt_architect/backend.log` must not contain the token.
7. Close the app and verify no orphan:
   ```bash
   pgrep -af pa-backend || echo "no orphan sidecar"
   ```

### 4.1 Results (installed-app, 2026-11-27)

App launched as `/usr/bin/prompt-architect-ui` with `PA_DEV=1 PA_CAPABILITY_TOKEN=…` inherited;
sidecar spawned by Tauri with `PA_PACKAGED=1` (verified via `/proc/$SIDECAR_PID/environ`).
Port discovered: 45123. Sidecar terminated cleanly on window close (no orphan).

| Check | Result |
|-------|--------|
| `/health` public → 200 | PASS |
| `/status` public → 200, version `1.0.3-rc.1` | PASS |
| `/settings/groq`, `/library`, `/generate` without token → 403 | PASS |
| `PA_PACKAGED=1` present in sidecar env; `PA_DEV=1` did not disable auth | PASS |
| Token not leaked (`PA_TOKEN=<redacted>` in app log; no 43-char token; backend.log clean) | PASS |
| Library count unchanged (5 prompts) | PASS |
| Data dir mode unchanged (0700, carlos:carlos) | PASS |
| `.system_key` hash unchanged | PASS |
| `prompt_library.db` hash unchanged | PASS |
| No `-wal`/`-shm` residue | PASS |
| Groq dummy key: set, `0600`, content correct, not in logs, deleted, file removed | PASS |
| Groq state restored (no `.groq_key`) | PASS |
| Window close → app + sidecar exited (no orphan) | PASS |

Functional generation assertions (rejection/approval of a specific 0.5B input) were
non-deterministic in this run (the 0.5B model occasionally produced a compliant
refinement for the XML-sections rejection input). The auth boundary, environment,
token handling, data invariants and termination are unaffected. Canonical
evidence for the governance acceptance behavior remains the packaged-sidecar
smoke (14/14) and the approval/rejection/tamper matrix in section 3.

### 4.2 Foreign-owner test (completed 2026-11-27)

Temp directories only, real `DATA_DIR` untouched.

| Case | Runner | Data-dir owner | Result |
|------|--------|----------------|--------|
| A | carlos (uid 1000) | root (uid 0) | Rejected explicitly (`owned by uid 0, not current user (1000)`), exit 1, marker intact |
| B | nobody (uid 65534) | carlos (uid 1000) | Rejected explicitly (`owned by uid 1000, not current user (65534)`), exit 1, marker intact |

No files deleted in either case; both markers survive (`MARKER_A`, `MARKER_B`).

### 4.3 0777 normalization (completed 2026-11-27)

Synthetic temp directory with mode 0777 normalized to 0700 on startup
(`Restricted data directory … to 0700`), app started, contents retained.

## 5. Data compatibility and failure mode (pending)

### Pre-install snapshot (already captured)

- `~/.local/share/prompt_architect`: `0700`, owner `carlos:carlos`.
- Library: **5 prompts**; logical fingerprint SHA-256
  `da02b335aab64910e349093e164c2dd648c23169e0a4c9f3e319383a2c63e736`.
- `.system_key` SHA-256:
  `c5dbb7d9dc567aed6d66114ccf5f13ad7f8d9cf83c4bb626c01c3b5e920b513b`.
- `prompt_library.db` SHA-256:
  `e480d947a9941e7416884e3406050ba7bf25edcf5d4f971e8ff9e7fe69d895f9`.
- No `-wal`/`-shm` files; journal mode `wal` with no pending sidecars.
- Protected backup (contains `.system_key`):
  ```bash
  umask 077
  tar -C "$HOME/.local/share" -czf /tmp/opencode/pa_data_backup.tgz prompt_architect
  chmod 600 /tmp/opencode/pa_data_backup.tgz
  ```
  Backup SHA-256:
  `503fac51487ecb929be57ebd52f1ed321817243c04cf2fa3821728affb270a9f`.

### Contract note (deliberate normalization)

The frozen candidate **normalizes** a correctly owned directory with looser
permissions to `0700` (metadata only; contents are never deleted or rewritten)
and logs `Restricted data directory … to 0700`. A foreign owner, a non-directory,
or a directory that cannot be restricted fails closed with an explicit error and
is not repaired automatically. This is documented in `docs/SECURITY_MODEL.md`.

A strict "fail instead of normalize" policy would be a code change and would
require a new candidate; it is out of scope for the frozen `1.0.3-rc.1`.

### Checks after install

- [x] Real `DATA_DIR` still `0700`/owned; the 5 prompts still present with the
      same logical fingerprint; `.system_key` hash unchanged. (2026-11-27)
- [x] Library survives close/reopen. (covered by installed run; count unchanged)
- [x] Synthetic insecure directory (temp only, never the real `DATA_DIR`):
      `0777` → normalized to `0700`, app starts, contents retained. (2026-11-27)
- [x] Foreign-owner test (separate authorization; temp directory only):
      explicit failure, no files deleted. Cases A (carlos vs root) and B (nobody
      vs carlos) both rejected with explicit ownership error; markers intact.
      (2026-11-27)
- [x] Groq key: configure a dummy key, confirm `.groq_key` is `0600`, GET/UI
      does not reveal it, logs do not contain it; delete it and confirm removal.
      (2026-11-27)

## 6. Human click-through (pending)

Install with dependency resolution:

```bash
sudo apt install "$DEB"
```

Do **not** use the old 1.0.2 package. Acceptance checklist (11 items):

- [ ] App opens and loads existing profiles.
- [ ] A generation with blocking diagnostics appears as **not approved**, with
      no signature.
- [ ] An approved generation shows its signature and verifies locally.
- [ ] Editing the signed text produces an invalid verification.
- [ ] `/health` → 200 and `GET /settings/groq` without token → 403.
- [ ] `PA_DEV=1` does not disable auth in the packaged app.
- [ ] Configure/remove the Groq key without revealing its content.
- [ ] Library persists after close/reopen.
- [ ] Existing `DATA_DIR` passes the security checks without data loss.
- [ ] Logs do not expose the capability token.
- [ ] Closing the app terminates the sidecar.

Record date, OS, model, and result here.

## 7. Final publication (only after explicit human acceptance)

- [ ] Freeze the accepted tree; do not mix further changes.
- [ ] Bump `1.0.3-rc.1` → `1.0.3` in `backend/app/config.py`,
      `frontend/package.json`, `frontend/src-tauri/Cargo.toml`,
      `frontend/src-tauri/tauri.conf.json` (and `Cargo.lock` if needed).
- [ ] Re-run `./ci/gates.sh`, `cargo check`, sidecar build, `.deb` build.
- [ ] Re-run the packaged smoke (section 3) on the exact final artifact.
- [ ] Write `SHA256SUMS.txt` for the final `.deb`.
- [ ] Commit, create annotated tag `v1.0.3`, push, publish Release with the
      `.deb` + checksums + `CHANGELOG-rc.md` notes.
- [ ] Mark `v1.0.2` as withdrawn in the Release notes (the Git tag stays
      immutable).

## 8. Evidence log

| Date | Item | Result |
|------|------|--------|
| 2026-11-25 | `ruff check backend/app backend/tests` | 0 findings |
| 2026-11-25 | `pytest tests -q` | 138 passed |
| 2026-11-25 | `npm run build` | PASS |
| 2026-11-25 | `npm run check` | 0 errors, 2 CSS warnings |
| 2026-11-25 | `cargo check` | PASS |
| 2026-11-25 | `./ci/gates.sh` | ALL GATES PASSED |
| 2026-11-25 | Candidate `.deb` build | PASS |
| 2026-11-25 | Packaged sidecar smoke | 14/14 PASS |
| 2026-11-26 | Final rebuild from audited tree | PASS (`ade279a6…`) |
| 2026-11-26 | Packaged sidecar smoke on final `.deb` | 14/14 PASS |
| 2026-11-26 | `./ci/gates.sh` after final build | ALL GATES PASSED |
| 2026-11-27 | Approval/rejection/tamper matrix (packaged sidecar) | PASS |
| 2026-11-27 | Installed-app validation (auth boundary, PA_PACKAGED, token, data invariants, close) | PASS |
| 2026-11-27 | Foreign-owner test (case A carlos/root, case B nobody/carlos) | PASS |
| 2026-11-27 | 0777 → 0700 normalization (temp) | PASS |
| 2026-11-27 | Human click-through | **PENDING** |

## 9. Tag and history policy

- `v1.0.2-rc.1` and `v1.0.2` are **immutable**. They are not re-pointed,
  deleted, or rewritten; `v1.0.2` is documented as withdrawn.
- `1.0.3` is a new release on top of the existing history.
- No commit, tag, or push is made until the installed-app validation and the
  click-through are accepted.

## Historical notes (1.0.2 cycle)

The 1.0.2 audit closed backend hot-path security, Tauri permissions, the
MaskService truncation leak, hardware-aware profile clamps, persona→flavor
mapping, PID-lock reuse, and input limits. The 1.0.3 cycle adds the governance
acceptance fix (G1–G4), real body-size enforcement (G5), the error contract
(G6/G7), atomic credentials (G8), and the capability token (G9). See
`CHANGELOG-rc.md` for details.
