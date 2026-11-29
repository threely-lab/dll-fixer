use serde::Deserialize;
use serde_json::Value;
use std::collections::HashMap;
use std::path::PathBuf;
use std::process::{Command, Stdio};
use tauri::{Manager, State};

#[derive(Debug, Deserialize)]
struct SidecarRequest {
    command: String,
    payload: HashMap<String, Value>,
}

#[derive(Debug, serde::Serialize)]
struct SidecarEnvelope<T> {
    ok: bool,
    result: Option<T>,
    error: Option<String>,
}

struct SidecarPath(PathBuf);

#[tauri::command]
async fn sidecar_command(
    app: tauri::AppHandle,
    command: String,
    payload: HashMap<String, Value>,
    state: State<'_, SidecarPath>,
) -> Result<SidecarEnvelope<Value>, String> {
    let request = SidecarRequest { command, payload };
    let request_line = serde_json::to_string(&request).map_err(|err| err.to_string())?;

    let sidecar = state.0.clone();
    let app_clone = app.clone();

    tauri::async_runtime::spawn_blocking(move || -> Result<SidecarEnvelope<Value>, String> {
        let python = if cfg!(windows) { "python" } else { "python3" };
        let mut child = Command::new(python)
            .arg(&sidecar)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .map_err(|err| format!("Failed to start Python sidecar: {err}"))?;

        {
            use std::io::Write;
            let stdin = child.stdin.as_mut().expect("stdin piped");
            writeln!(stdin, "{request_line}").map_err(|err| err.to_string())?;
        }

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
        let envelope: SidecarEnvelope<Value> =
            serde_json::from_str(last_line).map_err(|err| err.to_string())?;

        let _ = app_clone;
        Ok(envelope)
    })
    .await
    .map_err(|err| err.to_string())?
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
fn main() {
    tauri::Builder::default()
        .setup(|app| {
            let sidecar = app
                .path()
                .resource_dir()
                .map(|dir| dir.join("src").join("sidecar").join("api.py"))
                .unwrap_or_else(|_| PathBuf::from("src/sidecar/api.py"));
            app.manage(SidecarPath(sidecar));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![sidecar_command])
        .run(tauri::generate_context!())
        .expect("error while running DLL Fixer Tauri application");
}
