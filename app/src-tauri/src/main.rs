use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::path::PathBuf;
use std::process::{Command, Stdio};
use tauri::{Manager, State};

#[derive(Debug, Deserialize, Serialize)]
struct SidecarRequest {
    command: String,
    payload: HashMap<String, serde_json::Value>,
}

#[derive(Debug, Serialize, Deserialize)]
struct SidecarEnvelope<T> {
    ok: bool,
    result: Option<T>,
    error: Option<String>,
}

struct SidecarPath(PathBuf);

#[cfg(windows)]
fn sidecar_binary_name() -> &'static str {
    "dll-fixer-sidecar.exe"
}

#[cfg(not(windows))]
fn sidecar_binary_name() -> &'static str {
    "dll-fixer-sidecar"
}

fn sidecar_path(app: &tauri::AppHandle) -> PathBuf {
    // Packaged builds run the PyInstaller-frozen standalone sidecar binary.
    // Development keeps the Python source entry so the local repo layout works
    // without requiring a frozen binary to be rebuilt on every change.
    let packaged = app
        .path()
        .resource_dir()
        .ok()
        .map(|dir| {
            dir.join("resources")
                .join("sidecar")
                .join(sidecar_binary_name())
        });

    match packaged {
        Some(path) if path.exists() => path,
        _ => app
            .path()
            .resource_dir()
            .ok()
            .map(|dir| dir.join("src").join("sidecar").join("api.py"))
            .unwrap_or_else(|| PathBuf::from("src/sidecar/api.py")),
    }
}

#[tauri::command]
async fn sidecar_command(
    app: tauri::AppHandle,
    command: String,
    payload: HashMap<String, serde_json::Value>,
    state: State<'_, SidecarPath>,
) -> Result<SidecarEnvelope<serde_json::Value>, String> {
    let request = SidecarRequest { command, payload };
    let request_line = serde_json::to_string(&request).map_err(|err| err.to_string())?;

    let sidecar = state.0.clone();
    let app_clone = app.clone();

    tauri::async_runtime::spawn_blocking(move || -> Result<SidecarEnvelope<serde_json::Value>, String> {
        let mut command = if sidecar.extension().and_then(|ext| ext.to_str()) == Some("py") {
            let python = if cfg!(windows) { "python" } else { "python3" };
            let mut cmd = Command::new(python);
            cmd.arg(&sidecar);
            cmd
        } else {
            let mut binary = Command::new(&sidecar);
            if let Ok(resource_dir) = app_clone.path().resource_dir() {
                binary.env(
                    "DLL_FIXER_RESOURCE_DIR",
                    resource_dir.join("resources"),
                );
            }
            binary
        };

        let mut child = command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .map_err(|err| format!("Failed to start sidecar: {err}"))?;

        {
            use std::io::Write;
            let stdin = child.stdin.as_mut().expect("stdin piped");
            writeln!(stdin, "{request_line}").map_err(|err| err.to_string())?;
        }
        // Close the stdin pipe so the sidecar sees EOF and exits after its
        // single response. If the write end stays open, the sidecar keeps
        // blocking on stdin and wait_with_output never returns.
        drop(child.stdin.take());

        let output = child.wait_with_output().map_err(|err| err.to_string())?;
        if !output.status.success() {
            let stderr = String::from_utf8_lossy(&output.stderr);
            return Ok(SidecarEnvelope {
                ok: false,
                result: None,
                error: Some(format!("Sidecar exited with error: {stderr}")),
            });
        }

        let stdout = String::from_utf8_lossy(&output.stdout);
        let last_line = stdout.lines().last().unwrap_or_default();
        let envelope: SidecarEnvelope<serde_json::Value> =
            serde_json::from_str(last_line).map_err(|err| err.to_string())?;

        Ok(envelope)
    })
    .await
    .map_err(|err| err.to_string())?
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
fn main() {
    tauri::Builder::default()
        .setup(|app| {
            let sidecar = sidecar_path(&app.handle());
            app.manage(SidecarPath(sidecar));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![sidecar_command])
        .run(tauri::generate_context!())
        .expect("error while running DLL Fixer Tauri application");
}
