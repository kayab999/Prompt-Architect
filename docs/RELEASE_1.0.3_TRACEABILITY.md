# Release 1.0.3 traceability bundle

Generated: 2026-12-01

Source state and artifacts for the stable `1.0.3` build. The full binary
diff and per-file hashes are kept outside the repository at
`/tmp/opencode/pa_1.0.3_traceability/` (ephemeral).

## Source reference

- Branch: `main`, base `424d72714263cfa414f6dd28bd2e7dd2a1f30de7`.
- Release history: from `release: Prompt Architect 1.0.3` through the
  orphan-prevention fix and the installed-validation record; the annotated tag
  `v1.0.3` marks the final state.
- Files changed vs. base: 75.

## Artifacts

```
c4b981d3a6e515c405feaf2864e6766dc67f8280000716925d8baa541df8a71e  frontend/src-tauri/target/release/bundle/deb/Prompt Architect_1.0.3_amd64.deb
3e8076dcf6f028103cf70432bf0de41100029b3432e280f2954497ecf49ffada  frontend/src-tauri/binaries/pa-backend-x86_64-unknown-linux-gnu
```

## Post-install finding and fix

- Killing the UI by signal left the sidecar running with the PID lock held.
- Fix: Tauri passes `PA_UI_PID`; `backend/app/sidecar_lifecycle.py` watches it
  and terminates the sidecar (removing its lock) when the shell disappears.
- Coverage: `backend/tests/test_sidecar_lifecycle.py` (10 cases) and a manual
  functional run (watched process killed → sidecar exited, PID file removed).

## Bundle contents

- `git-diff-binary-base.patch` — `git diff --binary 424d727 v1.0.3`.
- `status-porcelain.txt` — working-tree status at tag creation.
- `changed-files.txt` — modified + new files between base and `v1.0.3`.
- `changed-files-sha256.txt` — SHA-256 of every such file, read from the
  tagged tree (authoritative; this document is not listed to avoid a
  self-referential hash).
- `artifacts-sha256.txt` — deb and built sidecar.

The manifest is generated from the tagged commit, not from this file, so it
stays valid without being rewritten. The per-file table was originally
inlined here; it is now kept only in the external bundle to avoid recording a
hash of the recording committed alongside it.

