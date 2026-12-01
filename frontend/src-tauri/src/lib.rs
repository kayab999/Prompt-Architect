use tauri::{AppHandle, Manager, State, WindowEvent, Emitter};
use tauri_plugin_shell::process::CommandEvent;
use tauri_plugin_shell::ShellExt;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use tokio::sync::Mutex;
use rand::{distributions::Alphanumeric, Rng};

struct BackendPort(Arc<Mutex<Option<u16>>>);
struct BackendToken(Arc<Mutex<Option<String>>>);
struct BackendChild(Arc<Mutex<Option<tauri_plugin_shell::process::CommandChild>>>);
struct SystemKey(String);

#[tauri::command]
async fn get_backend_port(port_state: State<'_, BackendPort>) -> Result<u16, String> {
    let mut attempts = 0;
    while attempts < 100 { // 10 seconds max wait
        let lock = port_state.0.lock().await;
        if let Some(port) = *lock {
            return Ok(port);
        }
        drop(lock);
        tokio::time::sleep(std::time::Duration::from_millis(100)).await;
        attempts += 1;
    }
    Err("Backend port not discovered within timeout".into())
}

#[tauri::command]
async fn get_backend_token(token_state: State<'_, BackendToken>) -> Result<String, String> {
    let mut attempts = 0;
    while attempts < 100 { // 10 seconds max wait
        let lock = token_state.0.lock().await;
        if let Some(token) = lock.as_ref() {
            return Ok(token.clone());
        }
        drop(lock);
        tokio::time::sleep(std::time::Duration::from_millis(100)).await;
        attempts += 1;
    }
    Err("Backend capability token not discovered within timeout".into())
}

#[tauri::command]
fn detect_linux_theme() -> String {
    // 1. Try Freedesktop standard DBus portal (Modern GNOME, KDE, XFCE, etc.)
    let dbus_output = std::process::Command::new("dbus-send")
        .args(&[
            "--session",
            "--print-reply=literal",
            "--dest=org.freedesktop.portal.Desktop",
            "/org/freedesktop/portal/desktop",
            "org.freedesktop.portal.Settings.Read",
            "string:org.freedesktop.appearance",
            "string:color-scheme"
        ])
        .output();

    if let Ok(output) = dbus_output {
        let stdout = String::from_utf8_lossy(&output.stdout);
        // 1 = Dark, 0 = Light, 2 = Default
        if stdout.contains("uint32 1") {
            return "dark".to_string();
        } else if stdout.contains("uint32 0") || stdout.contains("uint32 2") {
            return "light".to_string();
        }
    }

    // 2. Fallback to older gsettings (mostly GNOME specific)
    let gsettings_output = std::process::Command::new("gsettings")
        .args(&["get", "org.gnome.desktop.interface", "gtk-theme"])
        .output();

    if let Ok(output) = gsettings_output {
        let stdout = String::from_utf8_lossy(&output.stdout);
        if stdout.to_lowercase().contains("dark") {
            return "dark".to_string();
        } else if stdout.to_lowercase().contains("light") {
            return "light".to_string();
        }
    }

    // 3. Absolute fallback for minimal window managers (Linux Lite, bare Openbox, etc)
    if let Some(mut config_path) = dirs::config_dir() {
        config_path.push("gtk-3.0");
        config_path.push("settings.ini");
        if let Ok(content) = std::fs::read_to_string(config_path) {
            if content.contains("gtk-application-prefer-dark-theme=1") {
                return "dark".to_string();
            } else if content.contains("gtk-application-prefer-dark-theme=0") {
                return "light".to_string();
            }
        }
    }

    // Default fallback
    "dark".to_string()
}

async fn shutdown_backend(app: &AppHandle) {
    let port_state = app.state::<BackendPort>();
    let port_lock = port_state.0.lock().await;
    // Never fall back to a hardcoded port: the shutdown request carries the
    // system key, and POSTing it to whatever process squats on 8000 would
    // leak the secret. If the sidecar never published a port, it is either
    // dead (killed below) or unknown — skip the handshake.
    let port = match *port_lock {
        Some(p) => p,
        None => {
            println!("[Tauri] No sidecar port known; skipping shutdown handshake.");
            return;
        }
    };
    drop(port_lock);

    let system_key = app.state::<SystemKey>().0.clone();
    let capability_token = {
        let token_state = app.state::<BackendToken>();
        let token_lock = token_state.0.lock().await;
        token_lock.clone()
    };
    let client = reqwest::Client::new();
    let url = format!("http://127.0.0.1:{}/shutdown", port);

    println!("[Tauri] Requesting backend shutdown at {}...", url);
    let mut request = client
        .post(url)
        .header("X-Shutdown-Key", system_key);
    if let Some(token) = capability_token {
        request = request.header("x-pa-token", token);
    }
    let _ = request.send().await;
}

// Tracks whether the app is intentionally shutting down, so the sidecar's
// termination during a normal close is not reported as an error.
static SHUTTING_DOWN: AtomicBool = AtomicBool::new(false);

/// Classify a single stderr line from the sidecar.
///
/// Returns `true` when the line represents a real error that should be
/// surfaced to the UI as a `backend-error` event, and `false` when it is
/// ordinary diagnostic output (INFO/WARNING/startup) that must be kept in
/// the console but must not raise a false alarm.
///
/// The classification deliberately recognises logging *levels* and explicit
/// exception patterns instead of matching the bare word "ERROR" anywhere,
/// so an informational message that merely mentions an error is not
/// misclassified.
pub fn is_backend_error_line(line: &str) -> bool {
    let trimmed = line.trim();

    // Python logging levels (format: "... - LEVEL - ...").
    if trimmed.contains(" - ERROR - ") || trimmed.contains(" - CRITICAL - ") {
        return true;
    }
    // uvicorn-style level prefixes ("ERROR:     ...").
    if trimmed.starts_with("ERROR:") || trimmed.contains(" ERROR: ") {
        return true;
    }
    // PyInstaller failure markers.
    if trimmed.contains("[PYI-") && trimmed.contains(":ERROR]") {
        return true;
    }
    // Tracebacks and exceptions.
    if trimmed.contains("Traceback (most recent call last)") {
        return true;
    }
    if trimmed.contains("Exception") {
        return true;
    }
    // Explicit RuntimeError / other common error classes.
    if trimmed.contains("RuntimeError")
        || trimmed.contains("ValueError")
        || trimmed.contains("KeyError")
        || trimmed.contains("OSError")
        || trimmed.contains("IOError")
    {
        return true;
    }
    // Explicit failure phrases.
    if trimmed.contains("Failed to") || trimmed.contains("Failed execute") {
        return true;
    }
    false
}

#[cfg(test)]
mod tests {
    use super::is_backend_error_line;

    #[test]
    fn uvicorn_info_is_not_error() {
        assert!(!is_backend_error_line(
            "INFO:     Uvicorn running on http://127.0.0.1:34549 (Press CTRL+C to quit)"
        ));
    }

    #[test]
    fn python_info_is_not_error() {
        assert!(!is_backend_error_line(
            "2026-11-27 02:28:33,367 - PromptArchitect - INFO - Config loaded. Data Dir: /home/x"
        ));
    }

    #[test]
    fn python_warning_is_not_error() {
        assert!(!is_backend_error_line(
            "2026-11-27 02:28:33,367 - PromptArchitect - WARNING - NVML not available"
        ));
    }

    #[test]
    fn python_error_is_error() {
        assert!(is_backend_error_line(
            "2026-11-27 02:28:33,367 - PromptArchitect - ERROR - something broke"
        ));
    }

    #[test]
    fn python_critical_is_error() {
        assert!(is_backend_error_line(
            "2026-11-27 02:28:33,367 - PromptArchitect - CRITICAL - could not create dirs"
        ));
    }

    #[test]
    fn traceback_is_error() {
        assert!(is_backend_error_line("Traceback (most recent call last):"));
    }

    #[test]
    fn runtime_error_is_error() {
        assert!(is_backend_error_line("RuntimeError: Data directory owned by uid 0"));
    }

    #[test]
    fn pyinstaller_error_is_error() {
        assert!(is_backend_error_line("[PYI-246365:ERROR] Failed to execute script 'entry'"));
    }

    #[test]
    fn uvicorn_error_is_error() {
        assert!(is_backend_error_line("ERROR:     Exception in ASGI application"));
    }

    #[test]
    fn info_mentioning_error_is_not_error() {
        // An informational line that merely mentions an error must not be misclassified.
        assert!(!is_backend_error_line(
            "INFO:     recovered from previous error, continuing"
        ));
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            let _ = app.get_webview_window("main")
                .expect("no main window")
                .set_focus();
        }))
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_clipboard_manager::init())
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_store::Builder::new().build())
        .setup(|app| {
            let app_handle = app.handle().clone();
            
            // Generate secure SYSTEM_KEY from Tauri authority
            let system_key: String = rand::thread_rng()
                .sample_iter(&Alphanumeric)
                .take(32)
                .map(char::from)
                .collect();
            app.manage(SystemKey(system_key.clone()));

            // 1. Spawn Sidecar with injected key
            let (mut rx, child) = app.shell()
                .sidecar("pa-backend")
                .unwrap()
                .env("PA_SYSTEM_KEY", &system_key)
                // Marks a distributed build: the backend must never honor
                // PA_DEV=1 here, even if the user's environment sets it.
                .env("PA_PACKAGED", "1")
                // Lets the sidecar exit if this shell dies from a signal
                // (logout, crash, SIGKILL), where CloseRequested never runs.
                .env("PA_UI_PID", std::process::id().to_string())
                .spawn()
                .expect("failed to spawn sidecar");

            let child_arc = Arc::new(Mutex::new(Some(child)));
            app.manage(BackendChild(child_arc.clone()));

            // 2. Discover Port asynchronously without blocking UI thread
            let port_state = Arc::new(Mutex::new(None::<u16>));
            app.manage(BackendPort(port_state.clone()));

            // Capability token for private backend endpoints (delivered over
            // stdout, then Tauri IPC — never via an HTTP discovery endpoint).
            let token_state = Arc::new(Mutex::new(None::<String>));
            app.manage(BackendToken(token_state.clone()));

            tauri::async_runtime::spawn(async move {
                while let Some(event) = rx.recv().await {
                    match event {
                        CommandEvent::Stdout(line) => {
                            let text = String::from_utf8_lossy(&line);
                            // Never echo the capability token into logs/stdout.
                            if text.starts_with("PA_TOKEN=") {
                                println!("[PY]: PA_TOKEN=<redacted>");
                            } else {
                                println!("[PY]: {}", text);
                            }
                            if text.starts_with("PA_PORT=") {
                                if let Ok(p) = text.trim_start_matches("PA_PORT=").trim().parse::<u16>() {
                                    println!("[Tauri] Backend discovered on port: {}", p);
                                    let mut lock = port_state.lock().await;
                                    *lock = Some(p);
                                }
                            }
                            if text.starts_with("PA_TOKEN=") {
                                let token = text
                                    .trim_start_matches("PA_TOKEN=")
                                    .trim()
                                    .to_string();
                                if !token.is_empty() {
                                    let mut lock = token_state.lock().await;
                                    *lock = Some(token);
                                }
                            }
                        }
                        CommandEvent::Stderr(line) => {
                            let text = String::from_utf8_lossy(&line).into_owned();
                            eprintln!("[PY_ERR]: {}", text);
                            // Only real errors are surfaced as `backend-error`.
                            // Diagnostic output (INFO/WARNING/startup) is kept in
                            // the console but must not raise a false alarm.
                            if is_backend_error_line(&text) {
                                let _ = app_handle.emit("backend-error", text);
                            }
                        }
                        CommandEvent::Terminated(status) => {
                            println!("[PY]: Terminated with status {:?}", status);
                            if SHUTTING_DOWN.load(Ordering::SeqCst) {
                                // Normal, intentional shutdown: no alarm.
                            } else {
                                let code = status.code.unwrap_or(-1);
                                if code != 0 {
                                    let _ = app_handle.emit(
                                        "backend-error",
                                        format!("Backend process terminated unexpectedly (exit code {}).", code),
                                    );
                                }
                            }
                        }
                        _ => {}
                    }
                }
            });

            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { .. } = event {
                SHUTTING_DOWN.store(true, Ordering::SeqCst);
                let app = window.app_handle().clone();

                tauri::async_runtime::block_on(async move {
                    shutdown_backend(&app).await;

                    let child_state = app.state::<BackendChild>();
                    let mut lock = child_state.0.lock().await;
                    if let Some(child) = lock.take() {
                        let _ = child.kill();
                    }
                });
            }
        })
        .invoke_handler(tauri::generate_handler![
            get_backend_port,
            get_backend_token,
            detect_linux_theme
        ])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
