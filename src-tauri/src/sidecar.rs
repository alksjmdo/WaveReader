use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, ChildStdout, Command, Stdio};
use std::sync::{Arc, Mutex};

use serde_json::Value;

pub struct SidecarState {
    inner: Arc<Mutex<Option<Sidecar>>>,
    binary: Option<PathBuf>,
}

#[derive(Clone)]
pub struct SidecarHandle {
    inner: Arc<Mutex<Option<Sidecar>>>,
    binary: Option<PathBuf>,
}

impl SidecarState {
    pub fn new(binary: Option<PathBuf>) -> Self {
        Self {
            inner: Arc::new(Mutex::new(None)),
            binary,
        }
    }

    pub fn handle(&self) -> SidecarHandle {
        SidecarHandle {
            inner: self.inner.clone(),
            binary: self.binary.clone(),
        }
    }

    pub fn shutdown(&self) {
        if let Ok(mut guard) = self.inner.lock() {
            guard.take();
        }
    }
}

impl SidecarHandle {
    pub fn call(&self, method: &str, params: Value) -> Result<Value, String> {
        self.call_streaming(method, params, |_| {})
    }

    pub fn call_streaming<F: FnMut(&Value)>(
        &self,
        method: &str,
        params: Value,
        mut on_notification: F,
    ) -> Result<Value, String> {
        let mut guard = self
            .inner
            .lock()
            .map_err(|_| "sidecar 状态已损坏".to_string())?;
        if guard.is_none() {
            *guard = Some(Sidecar::spawn(self.binary.as_deref())?);
        }
        let sidecar = guard.as_mut().ok_or("sidecar 未初始化")?;
        sidecar.call_with(method, params, &mut on_notification)
    }
}

impl Default for SidecarState {
    fn default() -> Self {
        Self::new(None)
    }
}

struct Sidecar {
    child: Child,
    stdin: ChildStdin,
    stdout: BufReader<ChildStdout>,
    next_id: u64,
}

impl Sidecar {
    fn spawn(binary: Option<&Path>) -> Result<Self, String> {
        let mut command = build_command(binary)?;
        command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        let mut child = command
            .spawn()
            .map_err(|e| format!("无法启动 Python sidecar：{e}"))?;
        let stdin = child.stdin.take().ok_or("无法写入 sidecar")?;
        let stdout = child.stdout.take().ok_or("无法读取 sidecar")?;
        if let Some(stderr) = child.stderr.take() {
            std::thread::spawn(move || {
                for line in BufReader::new(stderr).lines().map_while(Result::ok) {
                    eprintln!("[sidecar] {line}");
                }
            });
        }
        Ok(Self {
            child,
            stdin,
            stdout: BufReader::new(stdout),
            next_id: 1,
        })
    }

    fn call_with<F: FnMut(&Value)>(
        &mut self,
        method: &str,
        params: Value,
        mut on_notification: F,
    ) -> Result<Value, String> {
        let id = self.next_id;
        self.next_id += 1;
        let request = serde_json::json!({
            "jsonrpc": "2.0",
            "id": id,
            "method": method,
            "params": params,
        });
        writeln!(self.stdin, "{request}").map_err(|e| format!("写入 sidecar 失败：{e}"))?;
        self.stdin
            .flush()
            .map_err(|e| format!("写入 sidecar 失败：{e}"))?;

        loop {
            let mut line = String::new();
            let read = self
                .stdout
                .read_line(&mut line)
                .map_err(|e| format!("读取 sidecar 失败：{e}"))?;
            if read == 0 {
                return Err("Python sidecar 已退出".into());
            }
            if line.trim().is_empty() {
                continue;
            }
            let message: Value =
                serde_json::from_str(&line).map_err(|e| format!("sidecar 返回无效数据：{e}"))?;
            if message.get("id").and_then(Value::as_u64) == Some(id) {
                if let Some(error) = message.get("error") {
                    let text = error
                        .get("message")
                        .and_then(Value::as_str)
                        .unwrap_or("sidecar 调用失败");
                    return Err(text.to_string());
                }
                return Ok(message.get("result").cloned().unwrap_or(Value::Null));
            }
            if message.get("method").is_some() {
                on_notification(&message);
            }
        }
    }
}

impl Drop for Sidecar {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

fn build_command(binary: Option<&Path>) -> Result<Command, String> {
    if let Some(bin) = binary {
        if bin.exists() {
            let mut command = Command::new(bin);
            command
                .env("PYTHONUTF8", "1")
                .env("PYTHONIOENCODING", "utf-8");
            hide_console(&mut command);
            return Ok(command);
        }
    }
    if let Ok(bin) = std::env::var("WAVREADER_SIDECAR_BIN") {
        let mut command = Command::new(bin);
        command
            .env("PYTHONUTF8", "1")
            .env("PYTHONIOENCODING", "utf-8");
        hide_console(&mut command);
        return Ok(command);
    }
    let (python, dir) = resolve_python()?;
    let mut command = Command::new(python);
    command
        .arg("-X")
        .arg("utf8")
        .arg("-m")
        .arg("wavreader_sidecar")
        .current_dir(dir)
        .env("PYTHONUTF8", "1")
        .env("PYTHONIOENCODING", "utf-8");
    hide_console(&mut command);
    Ok(command)
}

fn hide_console(command: &mut Command) {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        command.creation_flags(CREATE_NO_WINDOW);
    }
    #[cfg(not(windows))]
    {
        let _ = command;
    }
}

fn resolve_python() -> Result<(PathBuf, PathBuf), String> {
    if let (Ok(python), Ok(dir)) = (
        std::env::var("WAVREADER_PYTHON"),
        std::env::var("WAVREADER_SIDECAR_DIR"),
    ) {
        return Ok((PathBuf::from(python), PathBuf::from(dir)));
    }
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("sidecar");
    let venv = dir.join(".venv").join("Scripts").join("python.exe");
    if venv.exists() {
        return Ok((venv, dir));
    }
    Ok((PathBuf::from("python"), dir))
}
