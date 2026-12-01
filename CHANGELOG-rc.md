# Changelog — Prompt Architect RC

## 1.0.3 — Stable (2026-12-01)

Primera versión estable de la línea 1.0.3. Consolida F-03A, UI-3 y F-05.

### Corrección post-instalación: el sidecar ya no sobrevive a la UI
- Defecto reproducible: `shutdown_backend()` solo se ejecutaba en
  `WindowEvent::CloseRequested`. Si la UI moría por señal (logout, cuelgue del
  escritorio, SIGKILL), el sidecar quedaba huérfano con el PID lock tomado y el
  siguiente arranque fallaba con código 1.
- Arreglo: la shell pasa su PID como `PA_UI_PID`; `backend/app/sidecar_lifecycle.py`
  arma un watchdog que termina el sidecar (y elimina su PID lock) cuando el
  proceso de la UI desaparece o deja de parecer la shell. Funciona también a
  través del bootloader de PyInstaller. Sin `PA_UI_PID` (arranque manual) no se
  arma, así que el backend suelto sigue funcionando igual.
- Pruebas: `backend/tests/test_sidecar_lifecycle.py` (10 casos) y verificación
  funcional: `PA_UI_PID=<pid>` + muerte del proceso vigilado → el sidecar sale
  y elimina el lock.

### Artefacto estable
- Deb: `Prompt Architect_1.0.3_amd64.deb`
  (SHA-256 `c4b981d3a6e515c405feaf2864e6766dc67f8280000716925d8baa541df8a71e`).
- Sidecar: `pa-backend-x86_64-unknown-linux-gnu`
  (SHA-256 `3e8076dcf6f028103cf70432bf0de41100029b3432e280f2954497ecf49ffada`).
- `/status` → `1.0.3`; token de capacidad de 43 caracteres; endpoints privados
  403 sin token y 200 con token.
- P13 re-ejecutado sobre la fuente 1.0.3: 1 passed.
- Gates: `ci/gates.sh` verde (ruff 0, pytest 214 passed + 1 skipped, npm build,
  npm test:unit 6/6, svelte-check 0 errores, cargo check/test 10/10).

### Licencia
- `LICENSE` MIT (Copyright © 2026 Carlos) incluido en el repositorio y empaquetado
  dentro del deb (`/usr/lib/Prompt Architect/LICENSE`).
- `license: MIT` declarado en `frontend/package.json`, `frontend/src-tauri/Cargo.toml`
  y `bundle.license` de Tauri.

### Pendiente conocido
- Generación real con Groq (`openai/gpt-oss-120b` / `openai/gpt-oss-20b`) sin
  verificar: no hay API key en este entorno. El catálogo y su exposición están
  verificados; la compatibilidad de proveedor debe confirmarse con una clave.

---

## 1.0.3-rc.6 — Consolidación final con F-05 (2026-11-28)

### F-05 — catálogo Groq integrado
- `GROQ_MODELS`: solo `openai/gpt-oss-120b` y `openai/gpt-oss-20b` (modelos retirados eliminados).
- `GroqArchitect` por defecto usa `openai/gpt-oss-120b`.
- Sin descubrimiento dinámico (diferido a v1.1).
- Verificado en sidecar instalado: `/models` devuelve solo los dos modelos GPT-OSS.
- Tests actualizados: `test_integration.TestModelsEndpoint`.

### Artefacto rc.6
- Deb: `Prompt Architect_1.0.3-rc.6_amd64.deb` (SHA-256 `330c694ed6298cafa9a3e50377bb48cd7512344cb92d20c932cf5dfff03c25f4`).
- Sidecar: `bfb8fdd70a3ff586a61fe03da2bb9712a08f5c81fea997bd93d60e3e7117e959` → `8d4a688eb6b82ec4cf03293fbbc7cd1c40887e1d5f4c3983d4f6321d9e91d7f5`.
- P13: 1 passed (Ollama real, `num_predict=1`).
- Gates: `ci/gates.sh` verde.

### Aceptación manual rc.6
- Click-through 11/11 PASS en la app instalada (1920×1080 y 1366×768).
- Catálogo Groq en la UI: solo `openai/gpt-oss-120b` y `openai/gpt-oss-20b`.
- Generación local (Ollama, Qwen 2.5 0.5B) verificada end-to-end.
- Generación real con Groq **pendiente**: no hay API key configurada. La
  exposición del catálogo está verificada; falta confirmar compatibilidad de
  proveedor con una clave.
- Observaciones de calidad lingüística: no bloqueantes, corresponden al
  benchmark de v1.1.

### Licencia
- Añadido `LICENSE` (MIT, Copyright © 2026 Carlos) por decisión del propietario.
- El metadato de licencia en `package.json`/`Cargo.toml`/deb se incorporará en la
  construcción estable `1.0.3` (el artefacto rc.6 ya validado no se reconstruye).

### Predecesor
- RC5-B queda como candidato histórico validado (click-through 11/11, instance B).

---

## 1.0.3-rc.5 — UI-3 + F-05 (catálogo Groq en fuente) (2026-11-28) (superseded by rc.6)

### UI-3 (validación visual rc.4)
- **Selects nativos:** `select.premium-input` ahora declara `color-scheme: dark` en
  `frontend/src/app.css`, de modo que WebKitGTK pinta el control nativo (fondo
  oscuro, texto claro, flecha nativa conservada) en vez del tema GTK claro.
  El CSS de producción contiene `color-scheme:dark`.
- **Layout 1366×768:** `+page.svelte` (`overflow-x-hidden` en el contenedor,
  `min-w-0` en el `<section>` de dos columnas) e `InputPanel`/`OutputPanel`
  (`min-w-0 w-full`) para que el grid pueda reducirse por debajo del viewport
  sin recorte del panel derecho.
- Regresión: no se cambió la lógica de F-03A ni los gates; ruff, pytest
  (204 passed + 1 skipped), npm build, npm test:unit, svelte-check, cargo
  check/test y `ci/gates.sh` siguen verdes.

### F-05 — catálogo Groq (aplicado en fuente, pendiente de reconstrucción del candidato)
- `GROQ_MODELS` ya no ofrece `llama-3.1-8b-instant` ni `llama-3.3-70b-versatile`
  (retirados para Developer/Free desde el 16 de agosto de 2026; excepción Enterprise).
- Catálogo ofrecido: `openai/gpt-oss-120b`, `openai/gpt-oss-20b`.
- `GroqArchitect` por defecto usa `openai/gpt-oss-120b`.
- Sin descubrimiento dinámico en 1.0.3 (diferido a v1.1).
- Tests actualizados: `test_integration.TestModelsEndpoint` admite `gpt-oss` o `llama`.

- Artefacto: `Prompt Architect_1.0.3-rc.5_amd64.deb`
  (SHA-256 `17b3878d78de49ec991379ced6ecef47794eb5344444e2eb8957fa97baf2decd`),
  sidecar SHA-256 `bfb8fdd70a3ff586a61fe03da2bb9712a08f5c81fea997bd93d60e3e7117e959`.

## 1.0.3-rc.4 — F-03A: verificación de finalización (2026-11-28) (superseded by rc.5)

### F-03A (P0, bloqueante para 1.0.3 estable)
- **Contrato `CompletionInfo`** (`backend/app/models.py`): `completed: bool`, `reason: Literal["stop","length","content_filter","timeout","error","unknown"]`, `provider_reason: str | None`, `signal_present: bool`. Es obligatorio en toda respuesta funcional HTTP 200 de `/generate`; su ausencia en el contrato interno es un error interno (500 + `incident_id`), nunca una aprobación ni un rechazo funcional artificial.
- **Normalización fail-closed** (`backend/app/architect.py`): solo un stop explícito es `completed=True`. `signal_present` se calcula sobre los valores crudos antes de normalizar. Coerción de `done` (bool, `"true"/"false"`, `1/0`, alias) y `provider_reason` preservado como `str | None` (nunca `"None"`). Señales inconsistentes (`done=false` + `"stop"`) o desconocidas → `reason="unknown"`, `completed=False`.
- **Adaptadores**: Ollama captura `done`/`done_reason`; Groq valida `choices` y su primera entrada antes de leer `finish_reason`, y `choices` vacío lanza `ProviderError` (502). `stream=False` en Ollama (respuesta única).
- **Pipeline**: la comprobación de finalización se ejecuta tras el saneamiento y **antes** de AutoFix/gobernanza. Un resultado incompleto conserva el candidato saneado para diagnóstico, pero devuelve `success:false` y `integrity_signature:null`. No se firma nada derivado de un error o una incompletitud.
- **Contrato HTTP preservado**: incompleta → 200 soft-fail; timeout → 504; error de proveedor → 502; interno → 500 + `incident_id`. Ninguna excepción de transporte se convierte en 200.
- **Pruebas**: U1–U24 (normalización y coerción), I1–I11 (adaptadores reales sobre transporte HTTP simulado), P1–P13 (pipeline y API). P13 se ejecutó contra Ollama real (`qwen2.5:0.5b`, `num_predict=1`): `done_reason="length"`, `success:false`, `integrity_signature:null`, candidato parcial de 9 caracteres, `completion={"completed":false,"reason":"length","provider_reason":"length","signal_present":true}`.
- **Nota de especificación**: la matriz original listaba U9 con `done="true"` → rechazo, en contradicción con §2.2/U22 (coerción de `"true"`). Se resolvió a favor de la coerción explícita; U9 usa un tipo realmente no coercible (`1.5`). U18 mantiene el caso de `done_reason` entero.

### Coherencia de versiones (Punto A)
- `APP_VERSION`, `frontend/package.json`, `tauri.conf.json`, `Cargo.toml` y `Cargo.lock` alineados en `1.0.3-rc.4`.
- Nuevo test `backend/tests/test_version_coherence.py`: `/status` y todos los metadatos empaquetados deben coincidir.

### Filtrado proveedor/modelo (Punto B)
- Lógica pura extraída a `frontend/src/lib/modelFilter.ts` (`buildModelData`, `pickModelForProvider`), consumida por `stores/prompt.ts`.
- `frontend/tests/modelFilter.test.mjs` (Node test runner, sin dependencias nuevas): 4 casos funcionales (Ollama solo Ollama, Groq solo Groq, cambio Ollama→Groq, cambio Groq→Ollama) + 2 invariantes. `npm run test:unit` añadido a `ci/gates.sh`.

### Avisos `@apply` (Punto C)
- Los 2 avisos de svelte-check (`HistorySidebar.svelte:58`, `Button.svelte:17`) son falsos positivos del parser CSS de svelte-check antes del paso PostCSS de Tailwind. El CSS de producción compilado contiene las reglas resueltas (scrollbar: `border-radius:9999px` + `background-color:rgb(30 41 59 …)`; botón: `--tw-translate-y:-.125rem` + `transform`). No requieren cambio de código.

### Evidencia de gates (rc.4)
- `ruff`: 0 hallazgos. `pytest`: **204 passed, 1 skipped** (P13, opt-in `PA_RUN_REAL_OLLAMA=1`; ejecutado aparte y verde). `npm run build`: verde. `npm run test:unit`: 6/6. `svelte-check`: 0 errores, 2 avisos CSS documentados. `cargo check`: verde. `cargo test`: 10/10. `ci/gates.sh`: verde.
- Sin commit, tag ni publicación. La decisión de licencia y la autorización de release estable siguen siendo del propietario.

---

## 1.0.3 — consolidación y garantías (en curso)

### Retirada de v1.0.2 (gobernanza)
- **v1.0.2 queda retirada para uso verificado.** Un defecto crítico de aceptación permitía que un resultado con diagnósticos bloqueantes sin resolver se marcara como `passed=True` y recibiera firma de integridad al agotar las iteraciones.
- El tag Git `v1.0.2` se conserva como evidencia histórica; no se reescribe el historial.
- Motivo (texto público): *Withdrawn: A critical governance acceptance defect was identified. Outputs with unresolved blocking diagnostics could be incorrectly marked as verified. Do not rely on this release for verified prompt generation.*
- La próxima release estable será `v1.0.3`, solo tras superar los gates G1–G10.

### G1–G4: decisión de aceptación (P1)
- `decide_acceptance(blocking, iteration, max_iterations) -> APPROVED | RETRY | REJECTED` como política pura y explícita. **Nunca se aprueba por agotamiento**: en la última iteración, con bloqueantes, el resultado es `REJECTED`.
- Solo `APPROVED` genera firma. Integridad (contenido no modificado) y conformidad semántica (reglas bloqueantes superadas) son garantías distintas; la API y la UI mantienen la distinción.
- El rechazo conserva el último candidato como `rendered_prompt` (soft-fail, `success:false`, `integrity_signature:null`).
- Spec conformance pasa a ser bloqueante en todas las iteraciones (antes se descartaba en la última).
- Regresiones: `backend/tests/test_governance_acceptance.py` (8 tests).

### G5: límite de cuerpo HTTP real
- `RequestSizeLimitMiddleware` ahora es ASGI puro: cuenta los bytes recibidos (buffer acotado + replay) y rechaza con 413 también cuerpos chunked sin `Content-Length`. El header se usa solo como rechazo rápido.

### G6: contrato de errores
- Entrada vacía o solo espacios → 422 en el límite de la API (`GenerateRequest`, `OptimizeRequest`, `RefineLoopRequest`).
- Errores de proveedor diferenciados: timeout → 504, fallo de proveedor → 502, interno → 500 con `incident_id` (el texto crudo de la excepción no se devuelve). `GroqArchitect` y `OllamaArchitect` lanzan `ProviderError`/`ProviderTimeout` en vez de devolver un dict de error silencioso.
- Tests: `backend/tests/test_error_contract.py`.

### G8: credenciales atómicas
- `.system_key` y `.groq_key` se escriben con `mkstemp` en el directorio destino + `fchmod(0600)` + `fsync` + `os.replace`. El archivo nunca existe con permisos laxos y las actualizaciones no fallan.
- El directorio de datos es parte de la raíz de confianza: `_secure_data_dir` exige propiedad del usuario actual y fuerza `0700`; si no puede, el backend no arranca. Los secretos existentes se re-verifican al leerlos (`0600`, propietario correcto).
- Tests: `backend/tests/test_credentials.py`.

### G9: token de capacidad del sidecar
- Token aleatorio por instancia (`secrets.token_urlsafe(32)`), entregado al shell Tauri por stdout y luego por IPC (`get_backend_token`); nunca por un endpoint HTTP de descubrimiento.
- `CapabilityTokenMiddleware` falla cerrado: todo endpoint salvo `/health` y `/status` exige `x-pa-token`; la allowlist pública es explícita y cualquier ruta nueva queda privada por defecto. `/shutdown` exige además `X-Shutdown-Key`. Los preflight CORS (`OPTIONS`) no se bloquean.
- `PA_DEV=1` es la excepción explícita y documentada para desarrollo en navegador. El shell Tauri inyecta `PA_PACKAGED=1`, que **anula** `PA_DEV=1`: un paquete distribuido no puede desactivar la autenticación por variable de entorno.
- El token se emite una sola vez por stdout (`PA_TOKEN=…`) y el shell lo redacta antes de re-loguear; nunca se sirve por HTTP ni aparece en logs de aplicación.
- El frontend resuelve el puerto de forma fail-closed en Tauri (sin fallback a 8000) y añade el token solo a rutas relativas del backend.
- Modelo de amenazas y riesgos residuales: `docs/SECURITY_MODEL.md`.
- Tests: `backend/tests/test_auth.py`.

### Evidencia
- Suite backend: **138 passing**. Ruff: **0 hallazgos** en `backend/app` y `backend/tests`. `npm run build`: verde. `npm run check` (svelte-check): **0 errores**. `cargo check`: verde. `./ci/gates.sh`: verde (ruff + pytest + build + svelte-check).
- Smoke en vivo (backend Python y **sidecar empaquetado** con PyInstaller, auth activa): `/health` público; endpoints privados 403 sin token; whitespace 422; cuerpo chunked >1 MiB 413; `/verify` true/false; shutdown solo con token + clave; token recibido por stdout (`PA_TOKEN`) y nunca re-logueado.
- Smoke sobre el **sidecar extraído del `.deb` candidato** (14 comprobaciones): token de 43 caracteres; `/health` y `/status` públicos con versión `1.0.3-rc.1`; privados 403/200; `PA_PACKAGED=1` anula `PA_DEV=1` (403); vacío 422; `/generate` con el modelo 0.5B devuelve `success:false` por `S001, SPEC` y **sin firma** (regresión P1 verificada de extremo a extremo); `/shutdown` 403 sin token/clave y 200 con ambos; salida limpia; token solo en la línea IPC.

### Cierre de la revisión final (A–E)
- **A. Política centralizada:** `backend/app/policy.py` es la única fuente de verdad. Cualquier diagnóstico con severidad `error`/`critical` bloquea; solo reglas `CRITICAL` bloquean. Se eliminó la lista duplicada `S001/S004`: un código de linter futuro con `severity="error"` bloquea automáticamente. Tests: `test_policy.py` y dos casos con linter sintético en `test_governance_acceptance.py`.
- **B. Directorio de datos como raíz de confianza:** `_secure_data_dir` exige propiedad del usuario actual. Si el directorio es del usuario pero tiene permisos más laxos, lo normaliza a `0700` (solo metadatos; nunca borra ni reescribe contenidos) y registra la acción; si el propietario es ajeno, no es un directorio o no se puede restringir, el backend no arranca y no intenta repararlo. `.system_key` y `.groq_key` se verifican/endurecen a `0600` al leerlos; una clave ajena se rechaza (la de Groq se ignora y se pide de nuevo). Tests en `test_credentials.py`.
- **C. Token:** `PA_PACKAGED=1` lo inyecta Tauri y **anula** `PA_DEV=1`; la lista pública es exactamente `{/health, /status}` y cualquier ruta nueva queda denegada por defecto. Tests de allowlist, default-deny, resolución de auth y ausencia del token en logs.
- **D. Svelte:** los 5 errores eran reales en distinto grado. Corregidos: import faltante de `isTauriRuntime` (fallo de ejecución), `appWindow` → `getCurrentWindow()` (Tauri v2, fallo de ejecución), cleanup de `onMount` (fuga de listener), tipado de `error` y `HistoryItem`. `svelte-check`: 0 errores.
- **E. CI:** `gates.sh` ahora ejecuta también `svelte-check`. Quedan fuera, como pasos de release documentados: `cargo check`, build del sidecar, build del `.deb` y smoke del paquete. Los cambios de `ruff --fix` en módulos no relacionados se auditaron uno a uno: solo imports no usados y dos f-strings sin placeholders; se restauraron los re-exports de los shims `mask_service.py`/`spec_validator.py` que ruff había eliminado por error.

### Paquete candidato local
- Versión de trabajo: `1.0.3-rc.1` (pre-release local; **sin tag, sin commit, sin Release**).
- Artefacto: `Prompt Architect_1.0.3-rc.1_amd64.deb`, reconstruido desde el árbol auditado final.
- SHA-256 del `.deb`: `ade279a62d5b97dd8d34702a9c46df58c11b20f32ddcf841e4780c17e0a6785d`.
- SHA-256 del sidecar incluido: `a9b653b4af0768c4306451932c09eb0378e12d6d266e45dec5b067b640863313` (idéntico al binario construido desde este árbol).
- No hay ningún archivo fuente más reciente que el `.deb`; `./ci/gates.sh` se re-ejecutó después del build y sigue verde.
- Validación instalada (2026-11-27): límite de autenticación verificado (health/status públicos, privados 403 sin token, 200 con token), `PA_PACKAGED=1` en el sidecar real, token no filtrado (`PA_TOKEN=<redacted>`), invariantes de datos intactas (5 prompts, hash de `.system_key` y de `prompt_library.db` sin cambios, modo 0700), ciclo de clave Groq (0600, sin filtración, borrado), cierre de ventana con terminación del sidecar. Prueba de propietario ajeno: rechazo explícito en ambos casos (carlos vs directorio root, nobody vs directorio carlos), sin pérdida de datos. Normalización 0777→0700 verificada.
- Pendiente: click-through humano sobre este artefacto y aceptación explícita antes del bump definitivo a `1.0.3`, tag y publicación.

---

## hardening P2 — 2026-11-08 (RC closure cycle, prioridades 1–2 del audit externo)

### Input limits
- `GenerateRequest.user_input`, `RefineLoopRequest.user_input`, `OptimizeRequest.prompt`/`intent` limitados a `USER_INPUT_MAX_LENGTH` (100.000 caracteres). Se rechazan con 422 en validación (antes del pipeline); tests de límite, frontera y entrada en blanco.

### Groq key backend-side (antes: store Tauri en texto plano + round-trip por request)
- La clave ahora se guarda en `DATA_DIR/.groq_key` con permisos 0600 (mismo modelo de confianza que `.system_key`); `GROQ_API_KEY` por env sigue teniendo precedencia.
- Nuevos endpoints `POST/GET/DELETE /settings/groq`: nunca loggean ni devuelven la clave — la respuesta es solo `{groq_configured, source}`.
- La UI ya no lee el store de Tauri ni reenvía la clave en cada generación: Settings la empuja una vez al backend y el InputPanel no la toca. Claves antiguas del store se migran una vez y se borran.
- `/vital-signs.groq_configured` refleja la clave backend-side.

### Semántica de la firma de integridad (punto 3.3 del audit)
- Nuevo `POST /verify`: recalcula HMAC+hash con la clave local del sistema y reporta si el texto es bit-idéntico al firmado por esta instalación. Semántica explícita: **tamper-evidencia local, no acreditación de autoría** (documentado en código y en la UI).
- `OutputPanel` muestra estado firmado/verificado (tri-estado) con re-verificación con un clic.

### Tests
- Suite: **75 passing** (58 previos + 17 nuevos de hardening). `./ci/gates.sh` green. `npm run build` green.

---

## 1.0.2-rc.1 — 2026-10-26 (full technical + codebase audit)

Scope: hot-path backend review (main/api_router/mcp_adapter/kayab_pipeline/prompt_refinement/services/db/config/entry/hal/models/architects/forge/telemetry), frontend + Tauri deep-dive, dependencies/CI/packaging audit, live model smokes on all four profile families.

### Critical / High (all fixed)
- **`entry.py` NameError on PID reclaim** — `logger` was never defined; crashed exactly on the post-restart recycled-PID path when the stale PID was signal-able. Defined logger + signal-able-PID regression test.
- **Unscoped `shell:allow-execute` capability** (Tauri) — webview → arbitrary local command execution. Removed (nothing used it); added the minimal actually-needed perms (`store:default`, clipboard write, window controls — the Groq-key storage path was failing closed at runtime).
- **Tauri v2 detection bug** — `window.__TAURI__` is never injected without `withGlobalTauri`; 8 call sites (port discovery, backend-error listener, Groq-key store, window buttons, clipboard, preferHttpOnly) were dead in the packaged app → the UI hit baked-in `localhost:8000` → "Could not load profiles: Load failed". Root cause of the failed click-through (co-cause with the PID bug). Fixed via `isTauriRuntime()` (`__TAURI_INTERNALS__`).
- **System-key leak fallback** (Rust `shutdown_backend`) — POSTed the system key to hardcoded port 8000 when no sidecar port was known. Removed.
- **Unclosed think blocks leak output** — MaskService only stripped paired ` Holden…  Holden`; R1 truncated mid-think (realistic under num_predict caps) leaked reasoning. Added trailing-block strip + tests.

### Medium (fixed)
- **7B-class models unloadable on this 6 GB-RAM machine** (Ollama 500 "unable to load model", proven independent of options): added RAM-aware `num_ctx`/`num_predict` clamps to ModelProfileService (≤8 GB → 2048/1024, ≤16 GB → 4096/2048); `MODEL_PRIMARY` → `qwen2.5-coder:3b`; YAML default `num_ctx` 4096.
- **Persona/flavor mismatch** — 9 persona keys + UI intents mapped into `flavor`, but only technical/creative flavors exist → silently base-rules-only. Added `_resolve_flavor` mapping.
- **`groq_architect.list_models()`** returned retired model IDs — synced with `GROQ_MODELS`.
- **CI never ran** — `rc-pipeline.yml` wasn't under `.github/workflows/`. Moved.
- **Gates hardening** — removed `# allowed` weak-key escape hatch; CSP empty-check covers null/whitespace variants; weak-key scan includes `entry.py`.
- **requirements.txt was a raw 68-line `pip freeze`** shipping the unused langchain/langgraph stack, rouge_score/nltk/numpy, and dev tooling — curated to 24 runtime pins; `requirements-dev.txt` added.
- **`pa-backend.spec`** referenced the deleted `prompt_library.json.bak` (PyInstaller silently drops missing datas — verified — but the entry was stale); removed.

### Low / Info (documented, deferred)
- svelte 4.2.12 npm-audit advisories (fix = svelte 5 major; no XSS sinks exist in the app — text-interpolation only — so practical risk is low; migrate post-1.0).
- No auto-updater plugin configured; deb-only target, manual updates for now.
- GROQ key stored in plaintext plugin-store file (OS keyring recommended post-1.0).
- HAL: multi-GPU `nvidia-smi` parsing assumes single line; rocm-smi VRAM is a hardcoded 8.0 placeholder.
- `GenerateRequest.user_input` has no length cap (local-only endpoint; add limit post-RC).
- Dead code retained but unbundled: `mcp_server.py`, `forge.py`, `sqlog/`, microvm/tribunal modules, `models.py` unused request types.
- Actions pinned to moving tags (no remote yet — pin to SHAs when one is added).
- pack-test: kill targets the `timeout` wrapper; backend may briefly outlive it (PID lock makes a re-run fail-closed, not flaky-fail).

### Verified clean
- No SQL injection (parameterized everywhere), no XSS sinks in frontend (no `{@html}`/`innerHTML`/eval), no secrets in tracked files or git history, system key 0600, loopback-only bind, no known-vulnerable pins among used Python deps, spec bundles profiles.yml + model_profiles.yml + rules correctly, PyInstaller bundle excludes dead subsystems.

### Live smokes (2026-10-26, all HTTP 200 / success / signed / 1 iteration)
- `qwen2.5:0.5b` (regression), `smollm2-1.7b` (temp 0.2 profile), `deepseek-r1:1.5b` (R1 no-system-role path), `qwen2.5-coder:3b` (coder family).
- 7B-class models documented unloadable on this hardware (6 GB RAM); use Groq cloud for large models.

### Tests
- Suite: **58 passing** (37 original + 6 PID + 15 model profiles/mask/flavor). `./ci/gates.sh` green. `npm run build` green.

---

## 1.0.2-rc.1 — 2026-10-26 (model enablement M1–M4 + PID-lock fix)

### Critical fix — desktop launch after machine restart
- `backend/entry.py`: `check_pid_lock` treated **any live PID** as "backend running". After a machine restart the OS reuses PIDs, so a recycled PID from an unrelated process permanently blocked app launch (the reported click-through failure). Now `_looks_like_our_backend(pid)` verifies `/proc/<pid>/cmdline` actually belongs to Prompt Architect (`pa-backend`/`entry.py`) before treating the lock as live; dead/recycled/garbage lockfiles are reclaimed. Regression suite: `backend/tests/test_pid_lock.py` (5 tests).

### M1 — per-model behavior layer
- New `app/model_profiles.py`: `ModelProfileService` resolves a concrete model ID to a `ModelProfile` via **exact model entry → family pattern → generic defaults**.
- `Architect.generate(context, *, system, options)` interface across base/Ollama/Groq: optional system message and provider sampling options.
- Pipeline (`kayab_pipeline.py`): system text composed per profile (base template + governance + family directives + quirks + experimental note). `use_system_role=False` families (DeepSeek-R1, official guidance) get everything embedded in the user message.

### M2 — researched profile data
- `backend/model_profiles.yml` rewritten from official model cards, covering all 15 installed Ollama models + 4 legacy external models:
  - DeepSeek-R1 (incl. distills): temp 0.6 / top_p 0.95, no system role, think-then-answer directive.
  - Qwen2.5-Coder: temp 0.7 / top_p 0.8 / top_k 20 + official "You are Qwen…" identity.
  - Qwen3: `/no_think` switch + non-thinking sampling recs.
  - SmolLM2-1.7B: temp 0.2 (official card), English-only quirk.
  - Community/unknown fine-tunes (`bonsai`, `fable`, `synapse-*`): `experimental: true` → caution directive + audit tag.

### M3 — Groq catalog refresh
- `GROQ_MODELS` updated to current production list (`llama-3.1-8b-instant`, `llama-3.3-70b-versatile`, `openai/gpt-oss-120b`, `openai/gpt-oss-20b`); 5 retired IDs removed (they 404 on the API). Groq detection prefixes extended (`openai/`, `qwen/`, `moonshotai/`).

### M4 — governance rules wired in
- `RuleLoader.load_rules(flavor)` injected into `run_refinement` → pipeline: CRITICAL/HIGH rule descriptions surfaced as "Governance rules" guidance; regex rules evaluated on model output (CRITICAL → blocking error + iterate, others → advisory for next pass); `rules_<n>` audit tag.
- `technical.toml` R100 (no subjective adjectives) downgraded CRITICAL→HIGH: blocking on prose style caused non-convergence soft-fails on well-formed output.
- `KAYAB_MODEL_PRIMARY` fixed to installed `qwen2.5-coder:7b`; `OllamaArchitect` default to `qwen2.5:0.5b`.

### Tests
- Suite: **53 passing** (37 original + 5 PID + 11 model profiles). `./ci/gates.sh` green.

### Not verified yet
- Human UI click-through — first attempt failed due to the PID-reuse bug above (backend falsely seen as running); re-verify on rebuilt binary.

---

## 1.0.2-rc.1 — 2026-10-26 (release engineering + full re-verification)

### Release engineering
- Initialized **git** repository; history starts at the pre-cleanup snapshot; tagged `v1.0.2-rc.1`.
- Repaired `ci/pack-test.sh` (was guaranteed-fail): root `pa-backend.spec` path, onefile `dist/pa-backend` path, **dynamic-port discovery via `PA_PORT`** (same protocol as Tauri), `/health` expects `healthy`, venv-aware PyInstaller.
- Repaired `ci/rc-pipeline.yml`: current version string, `pytest-cov` installed, coverage uploaded as artifact, added **frontend job** (`svelte-check` + build), `workflow_dispatch` trigger.
- Live re-verification on freshly built binary: `/health`, `/status`, `/models`, `POST /generate` (`qwen2.5:0.5b` → 200, `success: true`, signature), authenticated graceful shutdown (`x-shutdown-key`) → process exit.
- AppImage formally deferred to post-1.0 (deb is the supported Linux target).

### Hygiene
- Deleted unreferenced `backend/app/prompt_library.json.bak`; removed stale root logs.
- Moved `test-backend.sh` → `backend/scripts/legacy/`; moved personal `backup_tools.py` out of the repo (contained an embedded secret; scrubbed from history).
- Gitignored experimental trees (`firecracker_images/`, `buildroot_config/`, `philosohy addon/`, `*_dist/`) — kept locally, not tracked.

### Not verified yet
- Human UI click-through (generate in window) — protocol in RELEASE_CHECKLIST.

---

## 1.0.2-rc.1 — 2026-07-24 (verification + packaging)

### Verification completed
- Live `POST /generate` with Ollama `qwen2.5:0.5b` (success + signature).
- Frontend production build (`npm run build`) OK.
- Sidecar lifecycle: start → health → authenticated shutdown → process exit.
- Desktop release binary launches sidecar (`PA_PORT` + `/health`).
- Tauri **deb** package built; AppImage skipped (linuxdeploy failure).
- Aligned `@tauri-apps/api` to 2.10.x with Rust `tauri` 2.10.x.
- Bundle identifier set to `com.promptarchitect.desktop` (avoid `.app` suffix).

### Follow-up after post-RC audit
- **Generate honesty:** response includes `success`, `reason`, `iterations`, `integrity_signature`; empty hard-fail → HTTP **422**; partial soft-fail → 200 + `success: false`.
- **UI:** InputPanel surfaces partial failures; SystemVitals shows real CPU/RAM/GPU/tier (no fake entropy mapping).
- **Tribunal flag:** `KAYAB_ENABLE_TRIBUNAL` no longer implies enablement; clear warning that tribunal is **not wired** into `/generate`.
- **Legacy scripts:** moved broken root tests to `backend/scripts/legacy/` + smoke helper for `/generate`.
- **Sidecar:** rebuilt `pa-backend-x86_64-unknown-linux-gnu` (PyInstaller) with RC modules + rules data.

---

## 1.0.2-rc.1 — 2026-07-22

### Critical fixes
- Restored **prompt refinement** as the primary `/generate` pipeline (Mask → Linter/AutoFix → LLM → Mask → Sign).
- Removed Firecracker/Tribunal construction from the hot path (optional via `KAYAB_ENABLE_TRIBUNAL`, default off).
- Implemented **OllamaArchitect** for local models (base Architect no longer used for generate).
- Fixed Ollama model listing for modern SDK objects (`.model` field).
- Fixed MaskService / SpecValidator call contracts used by the pipeline.
- Unified frontend backend URL resolution (Tauri dynamic port); removed hardcoded `localhost:8000` from UI components.
- Prefer HTTP sidecar connection over Gemini/MCP in desktop mode.
- Hardened signing keys to use `settings.SYSTEM_KEY` / `PA_SYSTEM_KEY` (no weak default literals).
- Extended CI gates (weak keys, absolute paths, MicroVM-free pipeline, frontend URL policy).
- Full unit/integration suite green (35 tests), including real pipeline contract tests with mocked Architect.

### Versioning
- Aligned versions to `1.0.2-rc.1` (backend, frontend package, Tauri config, Cargo, UI header).

### Status
- **Release Candidate** — not a final stable claim. See README and RELEASE_CHECKLIST.
