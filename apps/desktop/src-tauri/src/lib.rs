mod sidecar;

use std::path::Path;
use std::sync::Arc;
use std::time::Duration;

use sidecar::{BackendInfo, Sidecar};
use tauri::{Manager, RunEvent, State};

struct LaunchFile(Option<String>);

/// Port and token of the local analysis engine; waits for start-up (cold start of the frozen core).
#[tauri::command]
async fn backend_info(sidecar: State<'_, Arc<Sidecar>>) -> Result<BackendInfo, String> {
    let sc = Arc::clone(&sidecar);
    tauri::async_runtime::spawn_blocking(move || sc.wait(Duration::from_secs(90)))
        .await
        .map_err(|e| e.to_string())?
}

/// Stops the analysis engine so an update can replace its files (Windows locks running executables).
#[tauri::command]
fn stop_engine(sidecar: State<'_, Arc<Sidecar>>) {
    sidecar.stop();
}

/// File passed on the command line (double-clicked .sflow, "Open with" a .csv).
#[tauri::command]
fn launch_file(file: State<'_, LaunchFile>) -> Option<String> {
    file.0.clone()
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let launch = std::env::args()
        .skip(1)
        .find(|a| !a.starts_with('-') && Path::new(a).is_file());
    let sidecar = Sidecar::new();

    let app = tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_process::init())
        .manage(Arc::clone(&sidecar))
        .manage(LaunchFile(launch))
        .invoke_handler(tauri::generate_handler![
            backend_info,
            launch_file,
            stop_engine
        ])
        .setup(|app| {
            let sc = app.state::<Arc<Sidecar>>().inner().clone();
            sc.start(app.handle());
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building StatFlow Studio");

    app.run(move |_handle, event| {
        if let RunEvent::Exit = event {
            sidecar.stop();
        }
    });
}
