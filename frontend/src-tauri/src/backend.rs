//! The Python backend (`backend/desktop.py`), run as this app's child. It
//! serves on a port that only this computer reaches, writes the port as its
//! first line, and ends when its input closes, which happens by itself when
//! this app exits.

use std::env;
use std::ffi::OsString;
use std::io::{self, BufRead, BufReader, Read};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::thread::{self, JoinHandle};

use serde::{Deserialize, Serialize};

/// How much of what Python wrote about a failure is shown on screen.
const ERROR_CHARS: usize = 1500;

/// The origin of the page, which the backend must let in. `tauri dev` serves
/// it from Vite instead.
const ORIGIN: &str = if cfg!(debug_assertions) {
    "tauri://localhost,http://localhost:5186"
} else {
    "tauri://localhost"
};

/// The checkout this app was built from.
fn checkout() -> PathBuf {
    let manifest = Path::new(env!("CARGO_MANIFEST_DIR"));
    manifest
        .ancestors()
        .nth(2)
        .unwrap_or(manifest)
        .to_path_buf()
}

/// `PATH` with `~/.local/bin` added, where `uv` installs itself. An app
/// opened from the menu may not have it.
fn search_path() -> OsString {
    let path = env::var_os("PATH").unwrap_or_default();
    let mut folders: Vec<PathBuf> = env::split_paths(&path).collect();
    if let Some(home) = env::home_dir() {
        folders.push(home.join(".local/bin"));
    }
    env::join_paths(folders).unwrap_or(path)
}

/// The command that runs the backend of `checkout`. `agents` is the folder it
/// lists agents from; without one, the backend's own default applies.
fn command(checkout: &Path, agents: Option<&Path>) -> Result<Command, String> {
    let backend = checkout.join("backend");
    if !backend.join("desktop.py").is_file() {
        return Err(format!(
            "The agents7-ui folder is not at {}. If it moved, install the app again from its new place.",
            checkout.display()
        ));
    }
    let mut command = Command::new("uv");
    command
        // `--no-sync` keeps the agents installed into the environment,
        // which a sync removes.
        .args(["run", "--no-sync", "python", "desktop.py"])
        .current_dir(backend)
        .env("PATH", search_path())
        .env("CORS_ORIGINS", ORIGIN);
    if let Some(agents) = agents {
        command.env("CATALOG_PATH", agents);
    }
    Ok(command)
}

/// A new key for one run of the backend: 64 hexadecimal digits.
fn new_key() -> Result<String, String> {
    let mut bytes = [0u8; 32];
    getrandom::fill(&mut bytes).map_err(|e| format!("Could not make a key: {e}"))?;
    Ok(bytes.iter().map(|b| format!("{b:02x}")).collect())
}

/// Where the page finds the backend, and the key it must send.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Address {
    url: String,
    key: String,
}

/// The backend's first line.
#[derive(Deserialize)]
struct Hello {
    port: u16,
}

struct Running {
    child: Child,
    input: ChildStdin,
    /// Reads what the process writes about its errors, so that it never
    /// waits for a reader, and returns the end of it.
    errors: JoinHandle<String>,
    address: Address,
}

impl Running {
    fn start(mut command: Command) -> Result<Self, String> {
        let key = new_key()?;
        let mut child = command
            .env("API_KEY", &key)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .map_err(|e| match e.kind() {
                io::ErrorKind::NotFound => {
                    "`uv` was not found, in PATH or in ~/.local/bin. The app needs it to run its Python code.".to_string()
                }
                _ => format!("Could not start the Python backend: {e}"),
            })?;
        let (Some(input), Some(output), Some(errors)) =
            (child.stdin.take(), child.stdout.take(), child.stderr.take())
        else {
            return Err("Could not talk to the Python backend.".to_string());
        };
        let errors = thread::spawn(move || last_text(errors));

        let mut line = String::new();
        let read = BufReader::new(output).read_line(&mut line);
        match serde_json::from_str::<Hello>(&line) {
            Ok(Hello { port }) => Ok(Self {
                child,
                input,
                errors,
                address: Address {
                    url: format!("http://127.0.0.1:{port}"),
                    key,
                },
            }),
            Err(_) => {
                drop(input);
                let _ = child.wait();
                let said = errors.join().unwrap_or_default();
                let reason = match read {
                    _ if !said.is_empty() => said,
                    Err(e) => e.to_string(),
                    Ok(_) => format!("it answered {:?}", line.trim()),
                };
                Err(format!("The Python backend did not start: {reason}"))
            }
        }
    }

    fn is_alive(&mut self) -> bool {
        matches!(self.child.try_wait(), Ok(None))
    }

    /// End the process and wait for it.
    fn stop(mut self) {
        // Closing the input ends Python, which `uv` runs as its own child:
        // killing `uv` alone would not.
        drop(self.input);
        let _ = self.child.wait();
        let _ = self.errors.join();
    }
}

/// Read `source` to its end, keeping the last `ERROR_CHARS` characters.
fn last_text(mut source: impl Read) -> String {
    let mut kept = Vec::new();
    let mut chunk = [0; 4096];
    while let Ok(n @ 1..) = source.read(&mut chunk) {
        kept.extend_from_slice(&chunk[..n]);
        // A character is at most four bytes.
        let extra = kept.len().saturating_sub(ERROR_CHARS * 4);
        kept.drain(..extra);
    }
    let text = String::from_utf8_lossy(&kept);
    let text = text.trim();
    let skip = text.chars().count().saturating_sub(ERROR_CHARS);
    text.chars().skip(skip).collect()
}

#[derive(Default)]
pub struct Backend {
    running: Option<Running>,
}

impl Backend {
    /// Where the backend is. It is started if it is not running, with the
    /// agents of the folder `agents`.
    pub fn address(&mut self, agents: Option<&Path>) -> Result<Address, String> {
        self.address_of(|| command(&checkout(), agents))
    }

    fn address_of(
        &mut self,
        command: impl FnOnce() -> Result<Command, String>,
    ) -> Result<Address, String> {
        if let Some(running) = &mut self.running {
            if running.is_alive() {
                return Ok(running.address.clone());
            }
        }
        self.stop();
        let running = Running::start(command()?)?;
        let address = running.address.clone();
        self.running = Some(running);
        Ok(address)
    }

    /// End the backend, if it runs. The next `address` starts it again.
    pub fn stop(&mut self) {
        if let Some(running) = self.running.take() {
            running.stop();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;
    use std::net::TcpStream;

    /// A shell script instead of Python.
    fn script(text: &str) -> Result<Command, String> {
        let mut command = Command::new("sh");
        command.args(["-c", text]);
        Ok(command)
    }

    /// The status line of a GET, with the key or without it.
    fn get(address: &Address, path: &str, key: Option<&str>) -> String {
        let host = address.url.strip_prefix("http://").unwrap();
        let mut stream = TcpStream::connect(host).unwrap();
        let key = key.map_or(String::new(), |k| format!("Authorization: Bearer {k}\r\n"));
        write!(
            stream,
            "GET {path} HTTP/1.1\r\nHost: {host}\r\n{key}Connection: close\r\n\r\n"
        )
        .unwrap();
        let mut answer = String::new();
        stream.read_to_string(&mut answer).unwrap();
        answer.lines().next().unwrap_or_default().to_string()
    }

    #[test]
    fn runs_the_real_backend_and_ends_it() {
        let mut backend = Backend::default();
        let address = backend.address(Some(&env::temp_dir())).unwrap();

        assert!(get(&address, "/api/chat/providers", None).contains("401"));
        assert!(get(&address, "/api/chat/providers", Some(&address.key)).contains("200"));

        backend.stop();
        let host = address.url.strip_prefix("http://").unwrap();
        assert!(TcpStream::connect(host).is_err());
    }

    #[test]
    fn keeps_one_backend_for_every_question() {
        let mut backend = Backend::default();
        let one = || script(r#"echo '{"port": 1}'; cat"#);
        let first = backend.address_of(one).unwrap();
        assert_eq!(first.url, "http://127.0.0.1:1");
        assert_eq!(backend.address_of(one), Ok(first));
        backend.stop();
    }

    #[test]
    fn starts_again_with_a_new_key_after_it_stopped() {
        let mut backend = Backend::default();
        let one = || script(r#"echo '{"port": 1}'"#);
        let first = backend.address_of(one).unwrap();
        let _ = backend.running.as_mut().unwrap().child.wait();
        assert_ne!(backend.address_of(one).unwrap().key, first.key);
    }

    #[test]
    fn gives_the_key_to_the_backend() {
        let mut backend = Backend::default();
        // Its port is the length of the key it was given.
        let address = backend
            .address_of(|| script(r#"echo "{\"port\": ${#API_KEY}}"; cat"#))
            .unwrap();
        assert_eq!(address.url, "http://127.0.0.1:64");
        backend.stop();
    }

    #[test]
    fn says_what_python_said_when_it_cannot_run() {
        let error = Backend::default()
            .address_of(|| script("echo 'No module named agents7' >&2; exit 1"))
            .unwrap_err();
        assert!(error.contains("No module named agents7"), "{error}");
    }

    #[test]
    fn a_backend_that_writes_many_errors_still_starts() {
        let mut backend = Backend::default();
        let noisy =
            || script(r#"head -c 300000 /dev/zero | tr '\0' e >&2; echo '{"port": 1}'; cat"#);
        assert!(backend.address_of(noisy).is_ok());
        backend.stop();
    }

    #[test]
    fn keeps_only_the_end_of_a_long_error() {
        let long = format!("{}ñ end", "x".repeat(ERROR_CHARS * 5));
        let kept = last_text(long.as_bytes());
        assert_eq!(kept.chars().count(), ERROR_CHARS);
        assert!(kept.ends_with("ñ end"));
    }

    #[test]
    fn says_where_it_looked_for_the_checkout() {
        let error = command(Path::new("/nowhere/ui"), None).unwrap_err();
        assert!(error.contains("/nowhere/ui"), "{error}");
    }

    #[test]
    fn says_when_uv_is_missing() {
        let error = Backend::default()
            .address_of(|| Ok(Command::new("/nowhere/uv")))
            .unwrap_err();
        assert!(error.contains("`uv` was not found"), "{error}");
    }
}
