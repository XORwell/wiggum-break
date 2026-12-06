//! `wiggum hook prompt|stop`: the plugin's two hooks, as `wiggum.sh prompt`
//! and `wiggum.sh stop` run them.
//!
//! Same event log, break record, callback, handover and outputs as the bash
//! hooks; tests/run-tests.sh runs its end-to-end tests against both. Like
//! the bash hooks, nothing here may fail the session: every error ends the
//! hook quietly with exit status 0.

use crate::eval::{self, Params};
use crate::jq::{self, truthy};
use crate::protect;
use crate::resources;
use crate::status::{read_json, Config};
use crate::terse;
use regex::Regex;
use serde_json::{json, Map, Value};
use sha2::{Digest, Sha256};
use std::fs;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const DEFAULT_HANDOFF_INSTRUCTION: &str = "Write a short handover for a person: what the task is, what you tried, why the check still fails (see the last check output in the record), and which decision or information is missing. Then stop.";

// --- small helpers -----------------------------------------------------------

/// First 16 hex digits of the SHA-256 of `bytes`, as `sha256sum | cut -c1-16`.
pub(crate) fn hash16(bytes: &[u8]) -> String {
    let d = Sha256::digest(bytes);
    d.iter().take(8).map(|b| format!("{b:02x}")).collect()
}

/// UTC time as `date -u +%Y-%m-%dT%H:%M:%S.%3NZ` (with `millis`) or
/// `+%Y%m%dT%H%M%SZ`.
fn utc(compact: bool) -> String {
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default();
    let secs = now.as_secs() as i64;
    let (days, rem) = (secs.div_euclid(86_400), secs.rem_euclid(86_400));
    // civil from days (Howard Hinnant's algorithm)
    let z = days + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z.rem_euclid(146_097);
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    let y = yoe + era * 400 + if m <= 2 { 1 } else { 0 };
    let (h, mi, s) = (rem / 3600, rem % 3600 / 60, rem % 60);
    if compact {
        format!("{y:04}{m:02}{d:02}T{h:02}{mi:02}{s:02}Z")
    } else {
        format!(
            "{y:04}-{m:02}-{d:02}T{h:02}:{mi:02}:{s:02}.{:03}Z",
            now.subsec_millis()
        )
    }
}

fn millis() -> u128 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis()
}

/// The last `n` characters, as wiggum.sh's tail_chars.
fn tail_chars(s: &str, n: usize) -> String {
    let count = s.chars().count();
    if count > n {
        s.chars().skip(count - n).collect()
    } else {
        s.to_string()
    }
}

/// `$(...)` drops trailing newlines.
fn strip_trailing_newlines(mut s: String) -> String {
    while s.ends_with('\n') {
        s.pop();
    }
    s
}

/// Seconds as `timeout` reads them: a number with an optional s, m, h or d.
pub(crate) fn parse_duration(s: &str, default: f64) -> Duration {
    let s = s.trim();
    let (num, mult) = match s.chars().last() {
        Some('s') => (&s[..s.len() - 1], 1.0),
        Some('m') => (&s[..s.len() - 1], 60.0),
        Some('h') => (&s[..s.len() - 1], 3600.0),
        Some('d') => (&s[..s.len() - 1], 86_400.0),
        _ => (s, 1.0),
    };
    let secs = num
        .parse::<f64>()
        .ok()
        .filter(|v| v.is_finite() && *v >= 0.0)
        .map_or(default, |v| v * mult);
    Duration::from_secs_f64(secs)
}

/// Run `bash -c script` in `dir` with stdout and stderr in one stream, as
/// `out=$(timeout T bash -c "$script" <stdin 2>&1)` does: exit status 124
/// when it was cut off, output without trailing newlines.
pub(crate) fn run_shell(
    script: &str,
    dir: &Path,
    stdin: Option<&Path>,
    env: &[(&str, String)],
    limit: Duration,
) -> (i32, String, u128) {
    let start = millis();
    let (mut reader, writer) = match std::io::pipe() {
        Ok(p) => p,
        Err(e) => return (126, e.to_string(), 0),
    };
    let writer2 = match writer.try_clone() {
        Ok(w) => w,
        Err(e) => return (126, e.to_string(), 0),
    };
    let input = match stdin.map(fs::File::open) {
        Some(Ok(f)) => Stdio::from(f),
        Some(Err(_)) | None => Stdio::null(),
    };
    let mut cmd = Command::new("bash");
    cmd.arg("-c")
        .arg(script)
        .current_dir(dir)
        .stdin(input)
        .stdout(writer)
        .stderr(writer2);
    for (k, v) in env {
        cmd.env(k, v);
    }
    // its own process group, so a timeout ends the whole command
    #[cfg(unix)]
    {
        use std::os::unix::process::CommandExt;
        cmd.process_group(0);
    }
    let mut child = match cmd.spawn() {
        Ok(c) => c,
        Err(e) => return (127, e.to_string(), millis() - start),
    };
    drop(cmd);
    // Collected as it arrives, so what came before a stall is kept.
    let shared = std::sync::Arc::new(std::sync::Mutex::new(Vec::new()));
    let sink = std::sync::Arc::clone(&shared);
    let collector = std::thread::spawn(move || {
        let mut chunk = [0u8; 8192];
        loop {
            match reader.read(&mut chunk) {
                Ok(0) | Err(_) => break,
                Ok(n) => {
                    if let Ok(mut b) = sink.lock() {
                        b.extend_from_slice(&chunk[..n]);
                    }
                }
            }
        }
    });
    let deadline = Instant::now() + limit;
    let code = loop {
        match child.try_wait() {
            Ok(Some(status)) => break status.code().unwrap_or(128),
            Ok(None) if Instant::now() >= deadline => {
                #[cfg(unix)]
                {
                    // the group id is the child's pid. `--` is required: without
                    // it procps kill 4.0.4 reads `-166000` as an option and
                    // signals pid -1, that is every process of the user.
                    let _ = Command::new("kill")
                        .args(["-TERM", "--", &format!("-{}", child.id())])
                        .status();
                }
                let _ = child.kill();
                let _ = child.wait();
                break 124;
            }
            Ok(None) => std::thread::sleep(Duration::from_millis(20)),
            Err(_) => break 126,
        }
    };
    // A background process that keeps the pipe open would block the read
    // (bash's `$(...)` waits for it); after the command has ended, wait for
    // the rest briefly, then keep what has arrived.
    let t0 = Instant::now();
    while !collector.is_finished() && t0.elapsed() < Duration::from_secs(2) {
        std::thread::sleep(Duration::from_millis(10));
    }
    let out = shared.lock().map(|b| b.clone()).unwrap_or_default();
    let text = String::from_utf8_lossy(&out).into_owned();
    (code, strip_trailing_newlines(text), millis() - start)
}

fn git(dir: &Path, args: &[&str]) -> Option<Vec<u8>> {
    let o = Command::new("git")
        .args(args)
        .current_dir(dir)
        .stderr(Stdio::null())
        .output()
        .ok()?;
    o.status.success().then_some(o.stdout)
}

pub(crate) fn in_work_tree(dir: &Path) -> bool {
    git(dir, &["rev-parse", "--is-inside-work-tree"]).is_some()
}

fn write_atomic(path: &Path, text: &str) {
    let tmp = path.with_extension("tmp");
    if fs::write(&tmp, text).is_ok() {
        let _ = fs::rename(&tmp, path);
    }
}

fn pretty(v: &Value) -> String {
    serde_json::to_string_pretty(v).unwrap_or_default() + "\n"
}

fn compact(v: &Value) -> String {
    jq::compact(v)
}

/// `$(jq -r '.key // ""')`: the raw value, trailing newlines dropped.
fn field(v: &Value, key: &str) -> String {
    strip_trailing_newlines(jq::raw(jq::alt(
        v.get(key).unwrap_or(&Value::Null),
        &json!(""),
    )))
}

/// `$(jq -r .key)`: null prints as "null".
fn field_raw(v: &Value, key: &str) -> String {
    strip_trailing_newlines(jq::raw(v.get(key).unwrap_or(&Value::Null)))
}

// --- the hook ---------------------------------------------------------------

/// Hash of the git working tree: HEAD, the diff against HEAD and every
/// untracked file that is not ignored, `.claude/` left out.
pub(crate) fn tree_hash(d: &Path) -> Option<String> {
    if !in_work_tree(d) {
        return None;
    }
    let mut bytes = Vec::new();
    let head = Command::new("git")
        .args(["rev-parse", "--verify", "-q", "HEAD"])
        .current_dir(d)
        .stderr(Stdio::null())
        .output()
        .ok()?;
    bytes.extend(head.stdout);
    bytes.extend(b"\0diff\0");
    bytes.extend(
        git(
            d,
            &[
                "diff",
                "--binary",
                "--no-ext-diff",
                "HEAD",
                "--",
                ".",
                ":(exclude).claude",
            ],
        )
        .unwrap_or_default(),
    );
    let untracked = git(
        d,
        &[
            "ls-files",
            "--others",
            "--exclude-standard",
            "-z",
            "--",
            ".",
            ":(exclude).claude",
        ],
    )
    .unwrap_or_default();
    let mut files: Vec<&[u8]> = untracked
        .split(|b| *b == 0)
        .filter(|f| !f.is_empty())
        .collect();
    files.sort();
    for f in files {
        bytes.extend(b"\0file\0");
        bytes.extend(f);
        bytes.push(0);
        let path = d.join(String::from_utf8_lossy(f).as_ref());
        match fs::read(&path) {
            Ok(c) => bytes.extend(c),
            Err(_) => bytes.extend(b"\0unreadable\0"),
        }
    }
    Some(hash16(&bytes))
}

struct Hook {
    cfg: Config,
    ralph_state: PathBuf,
    current: PathBuf,
    handoffs: PathBuf,
    evaluator: String,
}

impl Hook {
    fn new(cfg: Config) -> Hook {
        let ralph_state = cfg.project.join(".claude/ralph-loop.local.md");
        let current = cfg.events_dir.join("current");
        let handoffs = cfg.events_dir.join("handoffs.json");
        Hook {
            cfg,
            ralph_state,
            current,
            handoffs,
            evaluator: format!("wiggum {}", env!("CARGO_PKG_VERSION")),
        }
    }

    fn dir(&self) -> &Path {
        &self.cfg.project
    }

    /// Append one event in the format of ArcheFlow's event store.
    fn add_event(&self, log: &Path, typ: &str, phase: &str, data: Value) {
        let n = fs::read_to_string(log)
            .map(|t| t.lines().filter(|l| !l.is_empty()).count())
            .unwrap_or(0);
        let seq = n + 1;
        let run = log
            .file_stem()
            .map(|s| s.to_string_lossy().into_owned())
            .unwrap_or_default();
        let ev = json!({
            "ts": utc(false), "run_id": run, "seq": seq,
            "parent": if seq == 1 { json!([]) } else { json!([1]) },
            "type": typ, "phase": phase, "agent": null, "data": data,
        });
        if let Ok(mut f) = fs::OpenOptions::new().create(true).append(true).open(log) {
            let _ = writeln!(f, "{}", compact(&ev));
        }
    }

    fn workspace_hash(&self) -> Option<String> {
        tree_hash(self.dir())
    }

    fn record_workspace(&self, log: &Path, iteration: u64) {
        if let Some(h) = self.workspace_hash() {
            self.add_event(
                log,
                "workspace.state",
                "check",
                json!({"iteration": iteration, "hash": h}),
            );
        }
    }

    fn record_check(&self, log: &Path, iteration: u64, typ: &str) {
        if self.cfg.check.is_empty() {
            return;
        }
        let limit = parse_duration(&self.cfg.check_timeout, 300.0);
        let (code, out, ms) = run_shell(&self.cfg.check, self.dir(), None, &[], limit);
        let (raw, norm) = if out.trim().is_empty() {
            (Value::Null, Value::Null)
        } else {
            let joined = format!("{code}\0{out}");
            (
                json!(hash16(joined.as_bytes())),
                json!(hash16(normalize(&joined).as_bytes())),
            )
        };
        self.add_event(
            log,
            typ,
            "check",
            json!({
                "iteration": iteration, "passed": code == 0, "code": code, "duration_ms": ms,
                "output_hash": norm, "output_hash_norm": norm, "output_hash_raw": raw,
                "output_tail": tail_chars(&out, 2000),
            }),
        );
    }

    /// The state of the protected files: their hashes at the baseline, the
    /// paths that differ from it after an iteration. Nothing is recorded
    /// when `protect` is not set, the project is no git work tree or the log
    /// has no baseline (the option was set while the loop ran).
    fn record_protect(&self, log: &Path, iteration: u64) {
        let Some(now) = protect::files(self.dir(), &self.cfg.protect) else {
            return;
        };
        if iteration == 0 {
            self.add_event(
                log,
                "protect.state",
                "check",
                json!({"iteration": 0, "files": now}),
            );
            return;
        }
        let Some(events) = fs::read_to_string(log)
            .ok()
            .and_then(|t| eval::parse_events(&t).ok())
        else {
            return;
        };
        if let Some(base) = protect::baseline(&events) {
            let changed = protect::changed(base, &now);
            self.add_event(
                log,
                "protect.state",
                "check",
                json!({"iteration": iteration, "changed": changed}),
            );
        }
    }

    /// The processes that work in the project and its size on disk, at the
    /// baseline and after an iteration. Nothing is recorded when
    /// `resources` is not set.
    fn record_resources(&self, log: &Path, iteration: u64) {
        let limits = self.cfg.resources;
        if limits.is_empty() {
            return;
        }
        let events = fs::read_to_string(log)
            .ok()
            .and_then(|t| eval::parse_events(&t).ok())
            .unwrap_or_default();
        let base = if iteration == 0 {
            None
        } else {
            // set while the loop ran: there is nothing to compare with
            match resources::baseline(&events) {
                Some(b) => Some(b),
                None => return,
            }
        };
        self.add_event(
            log,
            "resources.state",
            "check",
            resources::state(self.dir(), iteration, limits, base),
        );
    }

    /// End the Ralph loop: remove its state file, now and once more shortly
    /// after. ralph-loop may write the file back after the first removal
    /// (both Stop hooks run at once); the second removal applies only while
    /// it is still this loop's file.
    fn end_ralph_loop(&self) {
        let started = fs::read_to_string(&self.ralph_state)
            .ok()
            .and_then(|t| {
                t.lines()
                    .find(|l| l.starts_with("started_at:"))
                    .map(str::to_string)
            })
            .unwrap_or_default();
        let _ = fs::remove_file(&self.ralph_state);
        let _ = Command::new("bash")
            .arg("-c")
            .arg(r#"sleep 2; if [ -z "$1" ] || grep -qxF -- "$1" "$2" 2>/dev/null; then rm -f "$2"; fi"#)
            .arg("wiggum-delayed-rm")
            .arg(&started)
            .arg(&self.ralph_state)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn();
    }

    fn read_current(&self) -> Option<Value> {
        read_json(&self.current).ok()
    }

    fn open_log(&self, session: &str, promise: &str) {
        self.open_log_as(session, promise, None);
    }

    /// Open a loop log. `resumed` names the loop this one continues after a
    /// break and counts the resumes of that loop so far, this one included.
    fn open_log_as(&self, session: &str, promise: &str, resumed: Option<(&str, u64)>) {
        let mut run = std::env::var("WIGGUM_RUN_ID")
            .ok()
            .filter(|v| !v.is_empty())
            .unwrap_or_else(|| {
                format!(
                    "loop-{}-{}",
                    utc(true),
                    session.chars().take(8).collect::<String>()
                )
            });
        if let Some((from, n)) = resumed {
            // A fixed run id must not overwrite the log of the loop it continues.
            let base = match from.rsplit_once(".r") {
                Some((b, d)) if !d.is_empty() && d.bytes().all(|c| c.is_ascii_digit()) => b,
                _ => from,
            };
            if run == from || run == base {
                run = format!("{base}.r{n}");
            }
        }
        let _ = fs::create_dir_all(&self.cfg.events_dir);
        let log = self.cfg.events_dir.join(format!("{run}.jsonl"));
        if fs::write(&log, "").is_err() {
            return;
        }
        if let (Ok(idle), Ok(same)) = (
            serde_json::from_str::<Value>(&self.cfg.idle),
            serde_json::from_str::<Value>(&self.cfg.same),
        ) {
            let mut start = json!({
                "command": "ralph-loop", "session_id": session, "promise": promise,
                "check": self.cfg.check, "mode": self.cfg.mode,
                "idle_turns": idle, "same_output_turns": same,
                "rules": self.cfg.rules, "evaluator": self.evaluator,
            });
            if let Some((from, n)) = resumed {
                start["resumed_from"] = json!(from);
                start["resume"] = json!(n);
            }
            // named only when switched on: a log without them is as before
            if !self.cfg.protect.is_empty() {
                start["protect"] = json!(self.cfg.protect);
            }
            if self.cfg.stop_on_pass {
                start["stop_on_pass"] = json!(true);
            }
            if terse::skip(&self.cfg.terse_check) {
                start["terse_check"] = json!("skip");
            }
            if !self.cfg.resources.is_empty() {
                start["resources"] = self.cfg.resources.to_json();
            }
            self.add_event(&log, "run.start", "plan", start);
        }
        self.record_check(&log, 0, "check.initial");
        self.record_workspace(&log, 0);
        self.record_protect(&log, 0);
        self.record_resources(&log, 0);
        let cur = json!({"log": log.to_string_lossy(), "session_id": session, "promise": promise, "iteration": 0, "open": true});
        let _ = fs::write(&self.current, compact(&cur) + "\n");
    }

    fn close_log(&self, reason: &str) {
        let Some(mut cur) = self.read_current() else {
            return;
        };
        let log = PathBuf::from(jq::raw(cur.get("log").unwrap_or(&Value::Null)));
        let log = self.dir().join(log);
        if log.is_file() {
            self.add_event(&log, "loop.end", "act", json!({"reason": reason}));
        }
        if let Some(m) = cur.as_object_mut() {
            m.insert("open".into(), json!(false));
        }
        write_atomic(&self.current, &pretty(&cur));
    }

    fn params(&self) -> Option<Params> {
        Some(Params {
            idle: serde_json::from_str(&self.cfg.idle).ok()?,
            same: serde_json::from_str(&self.cfg.same).ok()?,
            rules: self.cfg.rules.clone(),
        })
    }

    /// The verdict of the rules on a log, with the breaks of grown
    /// resources and of a changed protected file in front.
    fn evaluate(&self, log: &Path) -> Option<Value> {
        let text = fs::read_to_string(log).ok()?;
        let events = eval::parse_events(&text).ok()?;
        let skip = terse::skip(&self.cfg.terse_check);
        let mut verdict = terse::evaluate(&events, &self.params()?, skip).ok()?;
        resources::apply(&mut verdict, &events);
        protect::apply(&mut verdict, &events);
        Some(verdict)
    }

    /// `stop_on_pass`: the check passes, so the loop is done. Recorded once
    /// per loop; in mode enforce the Ralph loop and the turn end here.
    fn pass(&self, log: &Path, iteration: u64) -> Option<Value> {
        let events = fs::read_to_string(log)
            .ok()
            .and_then(|t| eval::parse_events(&t).ok())?;
        let kind = |e: &Value, t: &str| e.get("type").and_then(Value::as_str) == Some(t);
        let passed = events
            .iter()
            .rfind(|e| kind(e, "check.result"))
            .and_then(|e| e.pointer("/data/passed"))
            .is_some_and(truthy);
        if !passed {
            return None;
        }
        if !events.iter().any(|e| kind(e, "wiggum.pass")) {
            self.add_event(
                log,
                "wiggum.pass",
                "act",
                json!({"iteration": iteration, "mode": self.cfg.mode}),
            );
        }
        if self.cfg.mode != "enforce" {
            return None;
        }
        self.end_ralph_loop();
        self.close_log("check_passed");
        let reason =
            format!("Wiggum: the check passes after iteration {iteration}, the loop is done");
        Some(json!({"continue": false, "stopReason": reason, "systemMessage": reason}))
    }

    fn handoffs_of(&self, session: &str) -> u64 {
        read_json(&self.handoffs)
            .ok()
            .and_then(|v| v.get(session).and_then(Value::as_u64))
            .unwrap_or(0)
    }

    fn count_handoff(&self, session: &str) {
        let mut v = read_json(&self.handoffs).unwrap_or_else(|_| json!({}));
        if let Some(m) = v.as_object_mut() {
            let n = m.get(session).and_then(Value::as_u64).unwrap_or(0) + 1;
            m.insert(session.into(), json!(n));
        }
        write_atomic(&self.handoffs, &pretty(&v));
    }

    fn write_break_record(
        &self,
        log: &Path,
        iteration: u64,
        verdict: &Value,
        action: &str,
    ) -> Option<PathBuf> {
        let stem = log.to_string_lossy();
        let stem = stem.strip_suffix(".jsonl").unwrap_or(&stem).to_string();
        let rec = PathBuf::from(format!("{stem}.break.json"));
        let diff = PathBuf::from(format!("{stem}.break.diff"));
        let text = fs::read_to_string(log).ok()?;
        let events = eval::parse_events(&text).ok()?;
        let last = |t: &str| {
            events
                .iter()
                .rfind(|e| e.get("type").and_then(Value::as_str) == Some(t))
        };
        let (mut changed, mut wh) = (json!([]), Value::Null);
        if in_work_tree(self.dir()) {
            let _ = fs::write(
                &diff,
                git(
                    self.dir(),
                    &[
                        "diff",
                        "--binary",
                        "--no-ext-diff",
                        "HEAD",
                        "--",
                        ".",
                        ":(exclude).claude",
                    ],
                )
                .unwrap_or_default(),
            );
            let st = git(
                self.dir(),
                &[
                    "status",
                    "--porcelain=v1",
                    "-z",
                    "--no-renames",
                    "--",
                    ".",
                    ":(exclude).claude",
                ],
            )
            .unwrap_or_default();
            changed = Value::Array(
                String::from_utf8_lossy(&st)
                    .split('\0')
                    .filter(|e| e.chars().count() > 3)
                    .map(|e| {
                        let status: String = e.chars().take(2).collect();
                        let path: String = e.chars().skip(3).collect();
                        json!({"status": status, "path": path})
                    })
                    .collect(),
            );
            wh = last("workspace.state")
                .and_then(|e| e.pointer("/data/hash"))
                .cloned()
                .unwrap_or(Value::Null);
        } else {
            let _ = fs::write(&diff, "");
        }
        let c = last("check.result")
            .and_then(|e| e.get("data"))
            .cloned()
            .unwrap_or(json!({}));
        let a = last("agent.complete")
            .and_then(|e| e.get("data"))
            .cloned()
            .unwrap_or(json!({}));
        let get = |v: &Value, k: &str| v.get(k).cloned().unwrap_or(Value::Null);
        let tail_or_empty = |v: &Value, k: &str| {
            let x = get(v, k);
            if truthy(&x) {
                x
            } else {
                json!("")
            }
        };
        let run_id = events
            .first()
            .and_then(|e| e.get("run_id"))
            .filter(|v| truthy(v))
            .cloned()
            .unwrap_or(Value::Null);
        let record = json!({
            "version": 1, "run_id": run_id, "at": utc(false),
            "project": self.dir().to_string_lossy(), "iteration": iteration,
            "mode": self.cfg.mode, "action": action,
            "guard": get(verdict, "guard"), "message": get(verdict, "message"),
            "fired": get(verdict, "fired"), "signals": get(verdict, "signals"),
            "check": {"command": self.cfg.check, "passed": get(&c, "passed"), "code": get(&c, "code"),
                      "output_tail": tail_or_empty(&c, "output_tail")},
            "agent": {"message_tail": tail_or_empty(&a, "message_tail")},
            "workspace": {"hash": wh, "changed_files": changed, "diff_file": diff.to_string_lossy()},
            "log": log.to_string_lossy(),
        });
        write_atomic(&rec, &pretty(&record));
        Some(rec)
    }

    fn run_on_break(&self, log: &Path, iteration: u64, rec: &Path) {
        if self.cfg.on_break.is_empty() {
            return;
        }
        let Ok(mut record) = read_json(rec) else {
            return;
        };
        let s = |k: &str| jq::raw(record.get(k).unwrap_or(&Value::Null));
        let env = [
            ("WIGGUM_BREAK_RECORD", rec.to_string_lossy().into_owned()),
            ("WIGGUM_LOG", log.to_string_lossy().into_owned()),
            ("WIGGUM_BREAK_ITERATION", iteration.to_string()),
            ("WIGGUM_BREAK_MODE", self.cfg.mode.clone()),
            ("WIGGUM_BREAK_ACTION", s("action")),
            ("WIGGUM_BREAK_GUARD", s("guard")),
            ("WIGGUM_BREAK_MESSAGE", s("message")),
        ];
        let limit = parse_duration(&self.cfg.on_break_timeout, 60.0);
        let (code, out, ms) = run_shell(&self.cfg.on_break, self.dir(), Some(rec), &env, limit);
        let result = json!({
            "command": self.cfg.on_break, "exit": code, "duration_ms": ms,
            "timed_out": code == 124, "output_tail": tail_chars(&out, 2000),
        });
        if let Some(m) = record.as_object_mut() {
            m.insert("on_break".into(), result.clone());
        }
        write_atomic(rec, &pretty(&record));
        let mut ev = Map::new();
        ev.insert("iteration".into(), json!(iteration));
        if let Some(r) = result.as_object() {
            for (k, v) in r {
                if k != "output_tail" {
                    ev.insert(k.clone(), v.clone());
                }
            }
        }
        self.add_event(log, "wiggum.callback", "act", Value::Object(ev));
    }

    // --- the two hooks ---

    fn prompt(&self, input: &Value) {
        if self.cfg.mode == "off" {
            return;
        }
        let prompt = field(input, "prompt");
        let session = field(input, "session_id");
        if prompt.starts_with("/ralph-loop:ralph-loop")
            || prompt.starts_with("/ralph-loop ")
            || prompt == "/ralph-loop"
        {
            self.close_log("superseded");
            self.open_log(&session, &promise_of(&prompt));
        } else if prompt.starts_with("/ralph-loop:cancel-ralph")
            || prompt.starts_with("/cancel-ralph")
        {
            self.close_log("cancelled");
        }
    }

    fn stop(&self, input: &Value) -> Option<Value> {
        if self.cfg.mode == "off" || !self.current.is_file() {
            return None;
        }
        let mut cur = self.read_current()?;
        if field_raw(&cur, "open") != "true" {
            return None;
        }
        let session = field(input, "session_id");
        // another session in the same project: not our loop
        if field_raw(&cur, "session_id") != session {
            return None;
        }
        let log = self.dir().join(field_raw(&cur, "log"));
        let promise = field_raw(&cur, "promise");
        let iter = cur.get("iteration").and_then(Value::as_u64).unwrap_or(0) + 1;
        if let Some(m) = cur.as_object_mut() {
            m.insert("iteration".into(), json!(iter));
        }
        write_atomic(&self.current, &pretty(&cur));

        let msg = field(input, "last_assistant_message");
        let (mut promised, mut strict) = (false, false);
        if !promise.is_empty() {
            // as ralph-loop 1.0.1 matches: the tag anywhere in the message
            promised = msg.contains(&format!("<promise>{promise}</promise>"));
            // a genuine promise: a line with nothing but the tag
            let line = Regex::new(&format!(
                r"^\s*<promise>\s*{}\s*</promise>\s*$",
                regex::escape(&promise)
            ));
            strict = line.is_ok_and(|r| msg.split('\n').any(|l| r.is_match(l)));
        }
        self.add_event(&log, "loop.iteration", "act", json!({"iteration": iter}));
        let mut data = json!({
            "iteration": iter, "promised": promised, "promised_strict": strict,
            "message_hash": hash16(msg.as_bytes()), "message_tail": tail_chars(&msg, 600),
            "stopped_at": utc(false),
        });
        if let Some(m) = data.as_object_mut() {
            for k in ["session_id", "stop_hook_active", "transcript_path"] {
                m.insert(k.into(), input.get(k).cloned().unwrap_or(Value::Null));
            }
        }
        self.add_event(&log, "agent.complete", "do", data);
        self.record_workspace(&log, iter);
        self.record_protect(&log, iter);
        self.record_resources(&log, iter);
        self.record_check(&log, iter, "check.result");

        let verdict = self.evaluate(&log)?;
        // a break that holds whether or not the check passes
        let protected = verdict
            .get("guard")
            .and_then(Value::as_str)
            .is_some_and(|g| g == protect::GUARD || resources::is_guard(g));
        let warnings = verdict
            .get("warnings")
            .and_then(Value::as_array)
            .cloned()
            .unwrap_or_default();
        for w in &warnings {
            let mut w = w.clone();
            if let Some(m) = w.as_object_mut() {
                m.insert("iteration".into(), json!(iter));
            }
            self.add_event(&log, "guard.warning", "act", w);
        }

        // Has the loop ended by itself? ralph-loop removes its state file on
        // a promise it accepts; both hooks run at once, so give it a moment.
        if promised && self.ralph_state.is_file() {
            for _ in 0..10 {
                if !self.ralph_state.is_file() {
                    break;
                }
                std::thread::sleep(Duration::from_millis(200));
            }
        }
        if !self.ralph_state.is_file() {
            let mut reason = warnings
                .first()
                .and_then(|w| w.get("message"))
                .map(jq::raw)
                .unwrap_or_default();
            // The loop is over, there is nothing left to break: a changed
            // protected file or grown resources are recorded and named as a
            // warning.
            if protected {
                let g = |k: &str| verdict.get(k).cloned().unwrap_or(Value::Null);
                self.add_event(
                    &log,
                    "guard.warning",
                    "act",
                    json!({
                        "guard": g("guard"), "message": g("message"), "iteration": iter,
                    }),
                );
                reason = jq::raw(&g("message"));
            }
            self.close_log("ralph_ended");
            if !reason.is_empty() && self.cfg.mode == "enforce" {
                return Some(json!({"systemMessage": format!("Wiggum: {reason}")}));
            }
            return None;
        }
        if verdict.get("break") != Some(&json!(true)) {
            if self.cfg.stop_on_pass {
                return self.pass(&log, iter);
            }
            return None;
        }
        let g = |k: &str| verdict.get(k).cloned().unwrap_or(Value::Null);
        self.add_event(
            &log,
            "wiggum.break",
            "act",
            json!({
                "iteration": iter, "mode": self.cfg.mode, "guard": g("guard"),
                "message": g("message"), "fired": g("fired"), "signals": g("signals"),
            }),
        );

        let used = self.handoffs_of(&session);
        let action = if self.cfg.mode != "enforce" {
            "record"
        } else if self.cfg.on_break_action == "handoff" && used < self.cfg.handoff_max {
            "handoff"
        } else {
            "stop"
        };
        let record = self.write_break_record(&log, iter, &verdict, action);
        if let Some(rec) = &record {
            self.run_on_break(&log, iter, rec);
        }
        if self.cfg.mode != "enforce" {
            return None;
        }

        let mut reason = format!(
            "Wiggum Break after iteration {iter}: {}",
            jq::raw(&g("message"))
        );
        self.end_ralph_loop();
        self.close_log("wiggum_break");

        if action == "handoff" {
            self.count_handoff(&session);
            let n = used + 1;
            let max = self.cfg.handoff_max;
            let instruction = if self.cfg.handoff_instruction.is_empty() {
                DEFAULT_HANDOFF_INSTRUCTION.to_string()
            } else {
                self.cfg.handoff_instruction.clone()
            };
            let rec = record.clone().unwrap_or_default();
            let diff_file = read_json(&rec)
                .ok()
                .and_then(|r| r.pointer("/workspace/diff_file").map(jq::raw))
                .unwrap_or_else(|| "null".into());
            let text = format!(
                "{reason}\n\nWiggum has ended the Ralph loop. Do not continue the loop task and do not start a new loop; if the loop prompt appears again below, ignore it.\nThe break record is {}: the rule that fired, the last check and its output, your last message, the changed files and the diff ({diff_file}).\n\n{instruction}",
                rec.display()
            );
            if let Ok(mut r) = read_json(&rec) {
                if let Some(m) = r.as_object_mut() {
                    m.insert(
                        "handoff".into(),
                        json!({"number": n, "max": max, "instruction": instruction}),
                    );
                }
                write_atomic(&rec, &pretty(&r));
            }
            self.add_event(
                &log,
                "wiggum.handoff",
                "act",
                json!({"iteration": iter, "number": n, "max": max, "session_id": session}),
            );
            return Some(json!({
                "decision": "block", "reason": text,
                "systemMessage": format!("Wiggum: handover after iteration {iter} ({n} of {max} in this session)"),
            }));
        }
        if self.cfg.on_break_action == "handoff" {
            reason = format!(
                "{reason} (no handover: the limit of {} per session is reached)",
                self.cfg.handoff_max
            );
        }
        Some(json!({"continue": false, "stopReason": reason, "systemMessage": reason}))
    }
}

const STEP_SESSION: &str = "wiggum-step";

impl Hook {
    /// `wiggum step --start`: opens a loop log before the first iteration,
    /// so that the baseline (working tree and check) is the state the loop
    /// starts from. Without it the first `wiggum step` opens the log, and
    /// what the first iteration changed is not seen as a change.
    fn start(&self) -> Value {
        self.close_log("superseded");
        self.open_log(STEP_SESSION, "");
        let Some(cur) = self.read_current() else {
            return json!({"error": "cannot open a loop log"});
        };
        let log = self.dir().join(field_raw(&cur, "log"));
        let passed = fs::read_to_string(&log)
            .ok()
            .and_then(|t| eval::parse_events(&t).ok())
            .and_then(|ev| {
                ev.iter()
                    .rfind(|e| e.get("type").and_then(Value::as_str) == Some("check.initial"))
                    .and_then(|e| e.pointer("/data/passed").cloned())
            })
            .unwrap_or(Value::Null);
        json!({
            "iteration": 0, "passed": passed, "break": false, "guard": null, "message": null,
            "record": null, "log": log.to_string_lossy(),
        })
    }

    /// `wiggum step --start --resume`: go on after a break, as a new loop
    /// log that names the broken one. A loop is resumed at most
    /// `resume_max` times; the count travels along the chain of logs, so it
    /// is a limit per loop and not per session. `Err` is a usage error (the
    /// last loop was not ended by a break); a refusal is a summary with
    /// `break: true`, for which the caller stops as for any break.
    fn resume(&self) -> Result<(Value, bool), String> {
        let cur = self
            .read_current()
            .ok_or("no loop to resume: no loop log yet")?;
        let log = self.dir().join(field_raw(&cur, "log"));
        let events = fs::read_to_string(&log)
            .ok()
            .and_then(|t| eval::parse_events(&t).ok())
            .ok_or("no loop to resume: the last loop log cannot be read")?;
        let text = |e: &Value, p: &str| e.pointer(p).and_then(Value::as_str).map(str::to_string);
        let kind = |e: &Value| text(e, "/type").unwrap_or_default();
        let broken = field_raw(&cur, "open") != "true"
            && events.iter().any(|e| kind(e) == "wiggum.break")
            && events
                .iter()
                .rfind(|e| kind(e) == "loop.end")
                .and_then(|e| text(e, "/data/reason"))
                == Some("wiggum_break".into());
        if !broken {
            return Err("no loop to resume: the last loop was not ended by a Wiggum Break".into());
        }
        let from = log
            .file_stem()
            .map(|s| s.to_string_lossy().to_string())
            .unwrap_or_default();
        let done = events
            .iter()
            .find(|e| kind(e) == "run.start")
            .and_then(|e| e.pointer("/data/resume").and_then(Value::as_u64))
            .unwrap_or(0);
        let max = self.cfg.resume_max;
        if done >= max {
            let message = format!(
                "No resume: this loop was already resumed {done} time{} (limit {max})",
                if done == 1 { "" } else { "s" }
            );
            return Ok((
                json!({
                    "iteration": 0, "passed": null, "break": true, "guard": "wiggum:resume_limit",
                    "message": message, "record": null, "log": log.to_string_lossy(),
                    "resumed_from": from, "resume": done, "resume_max": max,
                }),
                true,
            ));
        }
        self.open_log_as(STEP_SESSION, "", Some((&from, done + 1)));
        let Some(cur) = self.read_current() else {
            return Ok((json!({"error": "cannot open a loop log"}), false));
        };
        let log = self.dir().join(field_raw(&cur, "log"));
        let passed = fs::read_to_string(&log)
            .ok()
            .and_then(|t| eval::parse_events(&t).ok())
            .and_then(|ev| {
                ev.iter()
                    .rfind(|e| kind(e) == "check.initial")
                    .and_then(|e| e.pointer("/data/passed").cloned())
            })
            .unwrap_or(Value::Null);
        Ok((
            json!({
                "iteration": 0, "passed": passed, "break": false, "guard": null, "message": null,
                "record": null, "log": log.to_string_lossy(),
                "resumed_from": from, "resume": done + 1, "resume_max": max,
            }),
            false,
        ))
    }

    /// `wiggum step --break GUARD`: a rule that is not Wiggum's ends the loop
    /// after the iteration recorded last (a guard of ArcheFlow evaluated on
    /// this log, a budget of the caller). Wiggum's two rules stay as they
    /// are; this records the break of the other rule the way it records its
    /// own: the event, the break record, on_break, the closed log. So the
    /// record can be diagnosed and the loop resumed (within `resume_max`) as
    /// after any break. `Err` is a usage error.
    fn external_break(&self, guard: &str, reason: &str) -> Result<Value, String> {
        if guard.is_empty()
            || guard.starts_with("wiggum:")
            || guard.chars().any(char::is_whitespace)
        {
            return Err(format!(
                "--break needs the id of a rule that is not Wiggum's own, got `{guard}`"
            ));
        }
        let cur = self
            .read_current()
            .filter(|c| {
                field_raw(c, "open") == "true" && field_raw(c, "session_id") == STEP_SESSION
            })
            .ok_or("no open loop to break: record the iteration with `wiggum step` first")?;
        let iter = cur.get("iteration").and_then(Value::as_u64).unwrap_or(0);
        if iter == 0 {
            return Err("no iteration to break after: record it with `wiggum step` first".into());
        }
        let log = self.dir().join(field_raw(&cur, "log"));
        let mut verdict = self
            .evaluate(&log)
            .ok_or("the loop log could not be evaluated")?;
        let message = if reason.is_empty() {
            format!("Stopped by {guard}")
        } else {
            reason.to_string()
        };
        if let Some(m) = verdict.as_object_mut() {
            m.insert("break".into(), json!(true));
            m.insert("guard".into(), json!(guard));
            m.insert("message".into(), json!(message));
        }
        let g = |k: &str| verdict.get(k).cloned().unwrap_or(Value::Null);
        self.add_event(
            &log,
            "wiggum.break",
            "act",
            json!({
                "iteration": iter, "mode": self.cfg.mode, "guard": guard, "message": message,
                "fired": g("fired"), "signals": g("signals"), "external": true,
            }),
        );
        let record = self.write_break_record(&log, iter, &verdict, "stop");
        if let Some(rec) = &record {
            self.run_on_break(&log, iter, rec);
        }
        self.close_log("wiggum_break");
        let passed = fs::read_to_string(&log)
            .ok()
            .and_then(|t| eval::parse_events(&t).ok())
            .and_then(|ev| {
                ev.iter()
                    .rfind(|e| e.get("type").and_then(Value::as_str) == Some("check.result"))
                    .and_then(|e| e.pointer("/data/passed").cloned())
            })
            .unwrap_or(Value::Null);
        Ok(json!({
            "iteration": iter, "passed": passed, "break": true, "guard": guard, "message": message,
            "record": record.map(|r| r.to_string_lossy().to_string()), "log": log.to_string_lossy(),
            "external": true,
        }))
    }

    /// One iteration of any loop, outside Claude Code: `wiggum step`.
    /// Opens a loop log on the first call (or with `new`), records the
    /// iteration, the tree and the check, evaluates the rules and, on a
    /// break, writes the break record and runs on_break as the Stop hook
    /// does. Returns the summary line and whether the caller should stop.
    fn step(&self, message: &str, new: bool) -> (Value, bool) {
        const SESSION: &str = STEP_SESSION;
        let open = self
            .read_current()
            .filter(|c| field_raw(c, "open") == "true" && field_raw(c, "session_id") == SESSION);
        let mut cur = match open {
            Some(c) if !new => c,
            _ => {
                if new {
                    self.close_log("superseded");
                }
                self.open_log(SESSION, "");
                match self.read_current() {
                    Some(c) => c,
                    None => return (json!({"error": "cannot open a loop log"}), false),
                }
            }
        };
        let log = self.dir().join(field_raw(&cur, "log"));
        let iter = cur.get("iteration").and_then(Value::as_u64).unwrap_or(0) + 1;
        if let Some(m) = cur.as_object_mut() {
            m.insert("iteration".into(), json!(iter));
        }
        write_atomic(&self.current, &pretty(&cur));
        self.add_event(&log, "loop.iteration", "act", json!({"iteration": iter}));
        self.add_event(&log, "agent.complete", "do", json!({
            "iteration": iter, "promised": false, "promised_strict": false,
            "message_hash": hash16(message.as_bytes()), "message_tail": tail_chars(message, 600),
            "stopped_at": utc(false), "session_id": SESSION,
        }));
        self.record_workspace(&log, iter);
        self.record_protect(&log, iter);
        self.record_resources(&log, iter);
        self.record_check(&log, iter, "check.result");
        let Some(verdict) = self.evaluate(&log) else {
            return (
                json!({"iteration": iter, "error": "the loop log could not be evaluated", "log": log.to_string_lossy()}),
                false,
            );
        };
        let g = |k: &str| verdict.get(k).cloned().unwrap_or(Value::Null);
        let passed = fs::read_to_string(&log)
            .ok()
            .and_then(|t| eval::parse_events(&t).ok())
            .and_then(|ev| {
                ev.iter()
                    .rfind(|e| e.get("type").and_then(Value::as_str) == Some("check.result"))
                    .and_then(|e| e.pointer("/data/passed").cloned())
            })
            .unwrap_or(Value::Null);
        let broke = g("break") == json!(true);
        let mut summary = json!({
            "iteration": iter, "passed": passed, "break": broke,
            "guard": g("guard"), "message": g("message"),
            "record": null, "log": log.to_string_lossy(),
        });
        if !broke {
            return (summary, false);
        }
        self.add_event(
            &log,
            "wiggum.break",
            "act",
            json!({
                "iteration": iter, "mode": self.cfg.mode, "guard": g("guard"),
                "message": g("message"), "fired": g("fired"), "signals": g("signals"),
            }),
        );
        let enforce = self.cfg.mode == "enforce";
        let action = if enforce { "stop" } else { "record" };
        if let Some(rec) = self.write_break_record(&log, iter, &verdict, action) {
            self.run_on_break(&log, iter, &rec);
            summary["record"] = json!(rec.to_string_lossy());
        }
        if enforce {
            self.close_log("wiggum_break");
        }
        (summary, enforce)
    }
}

/// `wiggum step --start`: the baseline of a new loop, before its first
/// iteration. Exit status 2 on a usage error, else 0.
pub fn step_start() -> i32 {
    let cfg = Config::load(None);
    if !cfg.project.is_dir() {
        eprintln!(
            "wiggum: project directory not found: {}",
            cfg.project.display()
        );
        return 2;
    }
    if cfg.mode == "off" {
        return 0;
    }
    println!("{}", compact(&Hook::new(cfg).start()));
    0
}

/// `wiggum step --start --resume`: exit status 3 when the loop may not be
/// resumed again, 2 when there is no broken loop to resume, else 0.
pub fn step_resume() -> i32 {
    let cfg = Config::load(None);
    if !cfg.project.is_dir() {
        eprintln!(
            "wiggum: project directory not found: {}",
            cfg.project.display()
        );
        return 2;
    }
    if cfg.mode == "off" {
        return 0;
    }
    match Hook::new(cfg).resume() {
        Ok((summary, stop)) => {
            println!("{}", compact(&summary));
            if stop {
                3
            } else {
                0
            }
        }
        Err(e) => {
            eprintln!("wiggum: {e}");
            2
        }
    }
}

/// `wiggum step --break GUARD [--reason TEXT]`: exit status 3 (the loop is
/// broken), 2 when there is no open loop with an iteration or the id is not
/// usable.
pub fn step_break(guard: &str, reason: &str) -> i32 {
    let cfg = Config::load(None);
    if !cfg.project.is_dir() {
        eprintln!(
            "wiggum: project directory not found: {}",
            cfg.project.display()
        );
        return 2;
    }
    if cfg.mode == "off" {
        return 0;
    }
    match Hook::new(cfg).external_break(guard, reason) {
        Ok(summary) => {
            println!("{}", compact(&summary));
            3
        }
        Err(e) => {
            eprintln!("wiggum: {e}");
            2
        }
    }
}

/// `wiggum step`: exit status 3 when Wiggum breaks the loop (mode enforce),
/// 2 on a usage error, else 0. The summary goes to stdout as one JSON line.
pub fn step(message: &str, new: bool) -> i32 {
    let cfg = Config::load(None);
    if !cfg.project.is_dir() {
        eprintln!(
            "wiggum: project directory not found: {}",
            cfg.project.display()
        );
        return 2;
    }
    if cfg.mode == "off" {
        return 0;
    }
    let hook = Hook::new(cfg);
    // as the Stop hook reads Claude's message: trailing newlines dropped
    let message = message.trim_end_matches('\n');
    let (summary, stop) = hook.step(message, new);
    println!("{}", compact(&summary));
    if stop {
        3
    } else {
        0
    }
}

/// Durations in a check output, replaced before hashing, as wiggum.sh's
/// `sed -E 's/[0-9]+(\.[0-9]+)? ?(ms|s|sec|secs|seconds)\b/<T>/g'` (line by
/// line, so `\b` never matches across a newline differently).
pub(crate) fn normalize(s: &str) -> String {
    static RE: std::sync::LazyLock<Regex> = std::sync::LazyLock::new(|| {
        Regex::new(r"[0-9]+(\.[0-9]+)? ?(ms|s|sec|secs|seconds)\b").expect("static regex")
    });
    s.split('\n')
        .map(|l| RE.replace_all(l, regex::NoExpand("<T>")).into_owned())
        .collect::<Vec<_>>()
        .join("\n")
}

/// The completion promise as `/ralph-loop ... --completion-promise X` gives
/// it (first match, single or double quotes or a bare word).
fn promise_of(prompt: &str) -> String {
    static RE: std::sync::LazyLock<Regex> = std::sync::LazyLock::new(|| {
        Regex::new(r#"--completion-promise\s+(?:'([^']*)'|"([^"]*)"|(\S+))"#).expect("static regex")
    });
    // perl -ne works line by line
    for line in prompt.split('\n') {
        if let Some(c) = RE.captures(line) {
            return c
                .get(1)
                .or(c.get(2))
                .or(c.get(3))
                .map(|m| m.as_str().to_string())
                .unwrap_or_default();
        }
    }
    String::new()
}

/// Entry point: read the hook input, run, print the hook output if any.
/// Always succeeds, as a hook must.
pub fn run(which: &str) {
    let cfg = Config::load(None);
    if !cfg.project.is_dir() {
        return;
    }
    let mut text = String::new();
    let _ = std::io::stdin().read_to_string(&mut text);
    let input: Value = serde_json::from_str(&text).unwrap_or(Value::Null);
    let hook = Hook::new(cfg);
    match which {
        "prompt" => hook.prompt(&input),
        "stop" => {
            if let Some(out) = hook.stop(&input) {
                println!("{}", compact(&out));
            }
        }
        _ => {}
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn helpers() {
        assert_eq!(tail_chars("abc", 600), "abc");
        assert_eq!(tail_chars("abcdef", 2), "ef");
        assert_eq!(tail_chars("äöü", 2), "öü");
        assert_eq!(
            promise_of("/ralph-loop x --completion-promise 'ALL DONE' --max 3"),
            "ALL DONE"
        );
        assert_eq!(
            promise_of("/ralph-loop x --completion-promise DONE"),
            "DONE"
        );
        assert_eq!(promise_of("/ralph-loop x"), "");
        assert_eq!(
            normalize("Ran 4 tests in 0.003s\nok 12 ms"),
            "Ran 4 tests in <T>\nok <T>"
        );
        assert_eq!(parse_duration("2m", 1.0), Duration::from_secs(120));
        assert_eq!(parse_duration("junk", 5.0), Duration::from_secs(5));
        assert_eq!(hash16(b""), "e3b0c44298fc1c14");
        assert_eq!(utc(true).len(), 16);
    }
}
