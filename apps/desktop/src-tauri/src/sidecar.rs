//! Starts and supervises the Python core (PyInstaller `--onedir` build bundled as a resource).
//!
//! Protocol (ADR 0004): the core binds 127.0.0.1 on a free port and prints `STATFLOW_READY port=<n>`;
//! every API call carries a per-launch random token; the core exits when its stdin closes, so it never
//! outlives the shell, even if the shell crashes.

use std::fs::{self, File};
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, Condvar, Mutex};
use std::time::Duration;

use serde::Serialize;
use tauri::{AppHandle, Manager};

#[cfg(windows)]
use std::os::windows::process::CommandExt;
#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

#[derive(Clone, Serialize)]
pub struct BackendInfo {
    pub port: u16,
    pub token: String,
}

#[derive(Default)]
struct Status {
    port: Option<u16>,
    error: Option<String>,
}

pub struct Sidecar {
    token: String,
    status: Mutex<Status>,
    ready: Condvar,
    child: Mutex<Option<Child>>,
}

impl Sidecar {
    pub fn new() -> Arc<Self> {
        Arc::new(Self {
            token: uuid::Uuid::new_v4().simple().to_string(),
            status: Mutex::new(Status::default()),
            ready: Condvar::new(),
            child: Mutex::new(None),
        })
    }

    fn fail(&self, msg: String) {
        let mut st = self.status.lock().unwrap();
        st.error = Some(msg);
        self.ready.notify_all();
    }

    /// Blocks until the core is ready (or failed / timed out).
    pub fn wait(&self, timeout: Duration) -> Result<BackendInfo, String> {
        let st = self.status.lock().unwrap();
        let (st, _) = self
            .ready
            .wait_timeout_while(st, timeout, |s| s.port.is_none() && s.error.is_none())
            .unwrap();
        if let Some(port) = st.port {
            return Ok(BackendInfo {
                port,
                token: self.token.clone(),
            });
        }
        Err(st
            .error
            .clone()
            .unwrap_or_else(|| "The analysis engine did not start in time.".into()))
    }

    pub fn start(self: &Arc<Self>, app: &AppHandle) {
        let (program, args, workdir) = match locate_core(app) {
            Some(x) => x,
            None => {
                self.fail("The analysis engine was not found in the installation.".into());
                return;
            }
        };
        let log_dir = app
            .path()
            .app_log_dir()
            .unwrap_or_else(|_| std::env::temp_dir());
        let _ = fs::create_dir_all(&log_dir);
        let stderr = File::create(log_dir.join("core.log"))
            .map(Stdio::from)
            .unwrap_or_else(|_| Stdio::null());

        let mut cmd = Command::new(&program);
        cmd.args(&args)
            .args(["--port", "0", "--exit-on-stdin-eof"])
            .env("STATFLOW_TOKEN", &self.token)
            .env("PYTHONIOENCODING", "utf-8")
            .env("PYTHONUTF8", "1")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(stderr);
        if let Some(dir) = workdir {
            cmd.current_dir(dir);
        }
        #[cfg(windows)]
        cmd.creation_flags(CREATE_NO_WINDOW);

        let mut child = match cmd.spawn() {
            Ok(c) => c,
            Err(e) => {
                self.fail(format!(
                    "Could not start the analysis engine ({}): {e}",
                    program.display()
                ));
                return;
            }
        };
        let stdout = child.stdout.take().expect("piped stdout");
        *self.child.lock().unwrap() = Some(child);

        let me = Arc::clone(self);
        std::thread::spawn(move || {
            for line in BufReader::new(stdout).lines().map_while(Result::ok) {
                if let Some(rest) = line.trim().strip_prefix("STATFLOW_READY port=") {
                    if let Ok(port) = rest.trim().parse::<u16>() {
                        let mut st = me.status.lock().unwrap();
                        st.port = Some(port);
                        me.ready.notify_all();
                    }
                }
            }
            // stdout closed: the engine exited
            let mut st = me.status.lock().unwrap();
            if st.port.is_none() && st.error.is_none() {
                st.error =
                    Some("The analysis engine stopped during start-up. See core.log.".into());
                me.ready.notify_all();
            }
        });
    }

    pub fn stop(&self) {
        if let Some(mut child) = self.child.lock().unwrap().take() {
            drop(child.stdin.take()); // polite shutdown: the core exits on stdin EOF
            for _ in 0..20 {
                if let Ok(Some(_)) = child.try_wait() {
                    return;
                }
                std::thread::sleep(Duration::from_millis(50));
            }
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

fn exe_name() -> &'static str {
    if cfg!(windows) {
        "statflow-core.exe"
    } else {
        "statflow-core"
    }
}

/// Returns (program, extra args, working dir).
fn locate_core(app: &AppHandle) -> Option<(PathBuf, Vec<String>, Option<PathBuf>)> {
    // 1. explicit override (developers, portable layouts)
    if let Ok(p) = std::env::var("STATFLOW_CORE_EXE") {
        return Some((PathBuf::from(p), vec![], None));
    }
    // 2. bundled resource (installer and portable zip)
    let mut candidates: Vec<PathBuf> = Vec::new();
    if let Ok(res) = app.path().resource_dir() {
        candidates.push(res.join("core").join(exe_name()));
    }
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            candidates.push(dir.join("core").join(exe_name()));
        }
    }
    for c in &candidates {
        if c.is_file() {
            return Some((c.clone(), vec![], c.parent().map(Path::to_path_buf)));
        }
    }
    // 3. development: the repository's virtual environment
    if cfg!(debug_assertions) {
        let repo = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..");
        let py = if cfg!(windows) {
            repo.join(".venv/Scripts/python.exe")
        } else {
            repo.join(".venv/bin/python")
        };
        if py.is_file() {
            return Some((py, vec!["-m".into(), "statflow_core".into()], Some(repo)));
        }
    }
    None
}
