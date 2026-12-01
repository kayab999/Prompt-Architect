# Prompt Architect

A local-first, privacy-focused prompt engineering environment. Refine, test, and manage prompts for any LLM with rule-based governance and optional cloud providers.

**Status:** Stable **v1.0.3** (2026-12-01) · MIT License

> **v1.0.2 is withdrawn.** A governance defect could mark outputs with
> unresolved blocking diagnostics as verified. See `CHANGELOG-rc.md`.
>
> **v1.0.3:** F-03A (completion verification), UI-3 (native select
> color-scheme dark, 1366 layout min-w-0/overflow-x-hidden), and F-05 (Groq
> catalog restricted to `openai/gpt-oss-120b` and `openai/gpt-oss-20b`).
> RC6 click-through accepted 11/11; Groq real generation pending an API key.

## Overview

Prompt Architect runs a FastAPI backend as a Tauri sidecar and a SvelteKit UI. The core product path is:

1. User enters a draft prompt  
2. Input is sanitized (think-tags, PII redaction)  
3. Static linter + deterministic autofixer run  
4. Local (Ollama) or cloud (Groq) model refines the prompt  
5. Output is re-sanitized and integrity-signed  

Experimental Firecracker “tribunal” code remains in the tree but is **disabled by default** and is not on the generate hot path.

## Core features

- **Local-first:** processing stays on your machine by default  
- **Dynamic sidecar port** discovery from Tauri  
- **Mask Machine:** PII redaction, think-tag strip, integrity HMAC  
- **PromptLinter / AutoFixer:** static rules (filler, unclosed tags, structure)  
- **Ollama + Groq** model backends  
- **SQLite** prompt library under the OS data directory  
- **Hardware vitals** for tier display  

## Prerequisites

- Node.js (frontend / Tauri)  
- Python 3.10+  
- Optional: [Ollama](https://ollama.com/) for local models  
- Optional: Groq API key for cloud models  

## Installation

```bash
# Backend
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
deactivate
cd ..

# Frontend
cd frontend
npm install
cd ..
```

## Running

### Desktop (Tauri)

```bash
cd frontend
npm run tauri dev
```

Tauri spawns the `pa-backend` sidecar, reads `PA_PORT=…` and `PA_TOKEN=…`, and the
UI connects to that port. The capability token is delivered over Tauri IPC only
(never through an HTTP discovery endpoint) and is required by private endpoints.
The shell also sets `PA_PACKAGED=1`, which makes the backend ignore `PA_DEV=1`;
a packaged build can never disable authentication through an environment
variable. See `docs/SECURITY_MODEL.md` for the trust boundaries and residual
risks.

### Backend only (API smoke)

```bash
cd backend
source venv/bin/activate
# Development exception: disables the capability-token check. Never use in prod.
export PA_DEV=1
python entry.py --port 8000
# GET http://127.0.0.1:8000/health
# POST http://127.0.0.1:8000/generate
```

Without `PA_DEV=1` the backend fails closed: every endpoint except `/health` and
`/status` requires the per-instance `x-pa-token` header. The token is printed on
stdout as `PA_TOKEN=…` when the process starts (the only place it is emitted;
the Tauri shell redacts it before echoing). `PA_PACKAGED=1` takes precedence
over `PA_DEV=1`, so the development exception cannot weaken a distributed build.

### Frontend only (against a running backend)

```bash
# The backend must also run with PA_DEV=1 (browser has no Tauri IPC token).
export VITE_API_URL=http://127.0.0.1:8000
cd frontend && npm run dev
```

## Configuration

| Item | Location |
|------|----------|
| Data directory | `~/.local/share/prompt_architect` (Linux) |
| System key | `PA_SYSTEM_KEY` env or `.system_key` (0600) in data dir |
| Groq key | Settings UI → backend `.groq_key` (0600) or `GROQ_API_KEY` |
| Capability token | Generated per sidecar instance, delivered via Tauri IPC |
| Tribunal (experimental) | `KAYAB_ENABLE_TRIBUNAL=1` (off by default) |
| Profiles | `backend/app/profiles.yml` |

## Quality gates

```bash
./ci/gates.sh
cd backend && source venv/bin/activate && export PYTHONPATH=. && pytest tests -v
```

`ci/gates.sh` covers source-level guarantees only: static checks (print/weak
keys/CSP/hardcoded paths/MicroVM imports), `ruff`, the backend `pytest` suite,
the production frontend build, and `svelte-check`. It does **not** build the
sidecar, run `cargo check`, build the `.deb`, or smoke-test the packaged
artifact; those are explicit release steps (see `RELEASE_CHECKLIST.md`).

### Rebuild desktop sidecar

```bash
./scripts/build_sidecar.sh
# outputs: frontend/src-tauri/binaries/pa-backend-<triple>
```

### Desktop package (Linux deb)

```bash
cd frontend
npm install
npx tauri build --bundles deb
# artifact: src-tauri/target/release/bundle/deb/Prompt Architect_1.0.3_amd64.deb
```

AppImage is not the default target (linuxdeploy may fail on some hosts).

### Manual generate smoke (backend must be running)

```bash
cd backend && source venv/bin/activate
python scripts/legacy/smoke_generate.py --base http://127.0.0.1:8000 --model qwen2.5:0.5b
```

## Project layout

```
backend/app/          FastAPI app, pipeline, linter, mask, architects
frontend/src/         SvelteKit UI
frontend/src-tauri/   Tauri shell + sidecar lifecycle
ci/                   gates.sh, RC pipeline YAML
docs/                 design notes
```

## Contributing

See `CONTRIBUTING.md` and `COLLABORATOR_MANIFESTO.md`. Update tests and the roadmap when changing behavior.

## License / issues

Prompt Architect is released under the **MIT License** — see `LICENSE`
(Copyright © 2026 Carlos).

Report bugs with OS, version (`1.0.3`), and steps to reproduce.
