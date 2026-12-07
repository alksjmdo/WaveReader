use std::io::{BufRead, BufReader, Write};
use std::path::PathBuf;
use std::process::{Child, ChildStdin, ChildStdout, Command, Stdio};
use std::sync::{Arc, Mutex};

use serde_json::Value;

pub struct SidecarState(Arc<Mutex<Option<Sidecar>>>);

#[derive(Clone)]
pub struct SidecarHandle(Arc<Mutex<Option<Sidecar>>>);

impl SidecarState {
    pub fn new() -> Self {
        Self(Arc::new(Mutex::new(None)))
    }

    pub fn handle(&self) -> SidecarHandle {
        SidecarHandle(self.0.clone())
    }

    pub fn shutdown(&self) {
        if let Ok(mut guard) = self.0.lock() {
            guard.take();
        }
    }
}

impl SidecarHandle {
    pub fn call(&self, method: &str, params: Value) -> Result<Value, String> {
        call(&self.0, method, params)
    }
}

impl Default for SidecarState {
    fn default() -> Self {
        Self::new()
    }
}

struct Sidecar {
    child: Child,
    stdin: ChildStdin,
    stdout: BufReader<ChildStdout>,
    next_id: u64,
}

impl Sidecar {
    fn spawn() -> Result<Self, String> {
        let mut command = build_command()?;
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

    fn call(&mut self, method: &str, params: Value) -> Result<Value, String> {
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

        let mut line = String::new();
        let read = self
            .stdout
            .read_line(&mut line)
            .map_err(|e| format!("读取 sidecar 失败：{e}"))?;
        if read == 0 {
            return Err("Python sidecar 已退出".into());
        }
        let response: Value =
            serde_json::from_str(&line).map_err(|e| format!("sidecar 返回无效数据：{e}"))?;
        if response.get("id").and_then(Value::as_u64) != Some(id) {
            return Err("sidecar 返回了不匹配的响应".into());
        }
        if let Some(error) = response.get("error") {
            let message = error
                .get("message")
                .and_then(Value::as_str)
                .unwrap_or("sidecar 调用失败");
            return Err(message.to_string());
        }
        Ok(response.get("result").cloned().unwrap_or(Value::Null))
    }
}

impl Drop for Sidecar {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

fn call(
    state: &Mutex<Option<Sidecar>>,
    method: &str,
    params: Value,
) -> Result<Value, String> {
    let mut guard = state.lock().map_err(|_| "sidecar 状态已损坏".to_string())?;
    if guard.is_none() {
        *guard = Some(Sidecar::spawn()?);
    }
    let sidecar = guard.as_mut().ok_or("sidecar 未初始化")?;
    sidecar.call(method, params)
}

fn build_command() -> Result<Command, String> {
    if let Ok(bin) = std::env::var("WAVREADER_SIDECAR_BIN") {
        return Ok(Command::new(bin));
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
    Ok(command)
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
