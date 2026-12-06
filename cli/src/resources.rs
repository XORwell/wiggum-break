//! `resources`: a loop that leaves more and more behind.
//!
//! A loop can make progress and still fill the machine: every iteration
//! starts a server, a watcher or a test runner in the background and never
//! stops it, or writes logs and build output that nothing removes. The
//! frozen rules look at the tree and the check output only, so such a loop
//! runs on.
//!
//! With `resources` set (`{"processes": N, "disk_mb": M}`, either or both),
//! two numbers are taken before the first iteration and after each one
//! (before its check runs, so what a check leaves behind shows one
//! iteration later):
//!
//! - the processes whose working directory is in the project (read from
//!   `/proc`, so on Linux only), without this process and its ancestors;
//! - the size of the project directory on disk, `.git` and ignored files
//!   included, `.claude/` left out.
//!
//! More than N processes above the baseline break the loop with
//! `wiggum:process_growth`, more than M megabytes above it with
//! `wiggum:disk_growth`, also when the check passes. Nothing is killed or
//! removed: the break names the processes, a person decides.
//!
//! In the log: `run.start` carries the limits, `resources.state` the
//! numbers (at the baseline also the pids, later the processes that were
//! not there at the baseline). The rule reads these events, so `wiggum
//! replay` gives the same stop; `eval.jq` and `wiggum eval` do not know it.
//!
//! The numbers are taken between iterations. A fork bomb inside one
//! iteration is over, one way or the other, before this code runs.

use serde_json::{json, Value};
use std::fs;
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

pub const GUARD_PROCESSES: &str = "wiggum:process_growth";
pub const GUARD_DISK: &str = "wiggum:disk_growth";

/// How long the walk over the project directory may take; past that the
/// size is unknown for this iteration and the disk limit does not fire.
pub const DISK_WALK_LIMIT: Duration = Duration::from_secs(5);

pub fn is_guard(guard: &str) -> bool {
    guard == GUARD_PROCESSES || guard == GUARD_DISK
}

/// The limits of `resources`, each the allowed growth above the baseline.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Limits {
    pub processes: Option<u64>,
    pub disk_mb: Option<u64>,
}

impl Limits {
    pub fn is_empty(&self) -> bool {
        self.processes.is_none() && self.disk_mb.is_none()
    }

    pub fn to_json(self) -> Value {
        let mut m = serde_json::Map::new();
        if let Some(n) = self.processes {
            m.insert("processes".into(), json!(n));
        }
        if let Some(n) = self.disk_mb {
            m.insert("disk_mb".into(), json!(n));
        }
        Value::Object(m)
    }
}

/// `resources` as the configuration gives it: an object with `processes`,
/// `disk_mb` or both, each a whole number of 0 or more. Anything else (an
/// unknown key, another type, an empty object) means no limit at all, so a
/// typo does not leave half a setting in force.
pub fn limits(v: &Value) -> Limits {
    let Some(m) = v.as_object().filter(|m| !m.is_empty()) else {
        return Limits::default();
    };
    let mut out = Limits::default();
    for (k, n) in m {
        let Some(n) = n.as_u64() else {
            return Limits::default();
        };
        match k.as_str() {
            "processes" => out.processes = Some(n),
            "disk_mb" => out.disk_mb = Some(n),
            _ => return Limits::default(),
        }
    }
    out
}

/// A process that works in the project.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Proc {
    pub pid: u64,
    pub command: String,
}

/// The parent of a process, from `/proc/<pid>/stat`. The second field is
/// the command name in brackets and may hold spaces and brackets itself, so
/// the fields are counted from the last closing bracket.
fn parent(pid: u64) -> Option<u64> {
    let stat = fs::read_to_string(format!("/proc/{pid}/stat")).ok()?;
    let rest = &stat[stat.rfind(')')? + 1..];
    rest.split_whitespace().nth(1)?.parse().ok()
}

/// The command line of a process, arguments separated by spaces; the
/// command name where the command line is empty.
fn command(pid: u64) -> String {
    let line = fs::read(format!("/proc/{pid}/cmdline"))
        .map(|b| {
            b.split(|c| *c == 0)
                .filter(|a| !a.is_empty())
                .map(|a| String::from_utf8_lossy(a).into_owned())
                .collect::<Vec<_>>()
                .join(" ")
        })
        .unwrap_or_default();
    let line = if line.is_empty() {
        fs::read_to_string(format!("/proc/{pid}/comm"))
            .unwrap_or_default()
            .trim()
            .to_string()
    } else {
        line
    };
    if line.chars().count() > 60 {
        format!("{}...", line.chars().take(60).collect::<String>())
    } else {
        line
    }
}

/// The processes whose working directory is the project directory or lies
/// in it, sorted by pid, without this process and its ancestors (the hook,
/// the shell that runs it, the agent's session). Processes of other users
/// are not seen: their working directory cannot be read. None where there
/// is no `/proc`.
pub fn processes(dir: &Path) -> Option<Vec<Proc>> {
    if !Path::new("/proc/self/stat").exists() {
        return None;
    }
    let dir = fs::canonicalize(dir).ok()?;
    let mut own = vec![u64::from(std::process::id())];
    while let Some(p) = own.last().copied().and_then(parent).filter(|p| *p > 1) {
        if own.contains(&p) {
            break;
        }
        own.push(p);
    }
    let mut out = Vec::new();
    for entry in fs::read_dir("/proc").ok()?.flatten() {
        let Some(pid) = entry
            .file_name()
            .to_str()
            .and_then(|n| n.parse::<u64>().ok())
        else {
            continue;
        };
        if own.contains(&pid) {
            continue;
        }
        let Ok(cwd) = fs::read_link(format!("/proc/{pid}/cwd")) else {
            continue;
        };
        if cwd.starts_with(&dir) {
            out.push(Proc {
                pid,
                command: command(pid),
            });
        }
    }
    out.sort_by_key(|p| p.pid);
    Some(out)
}

#[cfg(unix)]
fn on_disk(meta: &fs::Metadata) -> u64 {
    use std::os::unix::fs::MetadataExt;
    meta.blocks() * 512
}

#[cfg(not(unix))]
fn on_disk(meta: &fs::Metadata) -> u64 {
    meta.len()
}

/// What the project directory takes on disk, in KiB: every file and folder
/// under it, links not followed, `.claude/` at the top left out (Wiggum's
/// own log is there). None when the walk takes longer than `limit`.
pub fn disk_kb(dir: &Path, limit: Duration) -> Option<u64> {
    let start = Instant::now();
    let mut bytes = 0u64;
    let mut stack: Vec<PathBuf> = vec![dir.to_path_buf()];
    while let Some(d) = stack.pop() {
        if start.elapsed() > limit {
            return None;
        }
        let Ok(entries) = fs::read_dir(&d) else {
            continue;
        };
        for entry in entries.flatten() {
            let path = entry.path();
            if d == dir && entry.file_name() == ".claude" {
                continue;
            }
            let Ok(meta) = fs::symlink_metadata(&path) else {
                continue;
            };
            bytes += on_disk(&meta);
            if meta.is_dir() {
                stack.push(path);
            }
        }
    }
    Some(bytes / 1024)
}

/// The data of a `resources.state` event. `base` is the baseline event of
/// the loop; without one this is the baseline.
pub fn state(dir: &Path, iteration: u64, limits: Limits, base: Option<&Value>) -> Value {
    let procs = limits.processes.and_then(|_| processes(dir));
    let disk = limits.disk_mb.and_then(|_| disk_kb(dir, DISK_WALK_LIMIT));
    let mut data = json!({
        "iteration": iteration,
        "processes": procs.as_ref().map(Vec::len),
        "disk_kb": disk,
    });
    let Some(procs) = procs else { return data };
    match base {
        None => {
            data["pids"] = json!(procs.iter().map(|p| p.pid).collect::<Vec<_>>());
        }
        Some(base) => {
            let known: Vec<u64> = base
                .pointer("/data/pids")
                .and_then(Value::as_array)
                .map(|a| a.iter().filter_map(Value::as_u64).collect())
                .unwrap_or_default();
            let new: Vec<Value> = procs
                .iter()
                .filter(|p| !known.contains(&p.pid))
                .take(10)
                .map(|p| json!({"pid": p.pid, "command": p.command}))
                .collect();
            data["new"] = json!(new);
        }
    }
    data
}

fn states(events: &[Value]) -> impl DoubleEndedIterator<Item = &Value> {
    events
        .iter()
        .filter(|e| e.get("type").and_then(Value::as_str) == Some("resources.state"))
}

/// The baseline of a loop: its first `resources.state` event of iteration 0.
pub fn baseline(events: &[Value]) -> Option<&Value> {
    states(events).find(|e| e.pointer("/data/iteration").and_then(Value::as_u64) == Some(0))
}

/// The limits a loop ran with, from its `run.start`.
fn limits_of(events: &[Value]) -> Limits {
    events
        .iter()
        .find(|e| e.get("type").and_then(Value::as_str) == Some("run.start"))
        .and_then(|e| e.pointer("/data/resources"))
        .map(limits)
        .unwrap_or_default()
}

/// The breaks of grown resources, read from the log: the limits in
/// `run.start`, the baseline and the last `resources.state` event. A number
/// that is missing on either side (no `/proc`, a walk that took too long)
/// gives no break.
pub fn findings(events: &[Value]) -> Vec<Value> {
    let limits = limits_of(events);
    let (Some(base), Some(last)) = (baseline(events), states(events).next_back()) else {
        return Vec::new();
    };
    if std::ptr::eq(base, last) {
        return Vec::new();
    }
    let number = |e: &Value, k: &str| e.pointer(&format!("/data/{k}")).and_then(Value::as_u64);
    let mut out = Vec::new();
    if let (Some(limit), Some(b), Some(n)) = (
        limits.processes,
        number(base, "processes"),
        number(last, "processes"),
    ) {
        let more = n.saturating_sub(b);
        if more > limit {
            let mut message = format!(
                "{n} {} in the project, {more} more than before the loop (limit {limit})",
                if n == 1 {
                    "process works"
                } else {
                    "processes work"
                }
            );
            let new: Vec<&str> = last
                .pointer("/data/new")
                .and_then(Value::as_array)
                .map(|a| {
                    a.iter()
                        .filter_map(|p| p.get("command").and_then(Value::as_str))
                        .collect()
                })
                .unwrap_or_default();
            if !new.is_empty() {
                message.push_str(": ");
                message.push_str(&new.iter().take(5).copied().collect::<Vec<_>>().join("; "));
                let shown = new.len().min(5) as u64;
                if more > shown {
                    message.push_str(&format!(" and {} more", more - shown));
                }
            }
            out.push(json!({"guard": GUARD_PROCESSES, "message": message}));
        }
    }
    if let (Some(limit), Some(b), Some(n)) = (
        limits.disk_mb,
        number(base, "disk_kb"),
        number(last, "disk_kb"),
    ) {
        let more = n.saturating_sub(b);
        if more > limit.saturating_mul(1024) {
            out.push(json!({"guard": GUARD_DISK, "message": format!(
                "The project directory grew by {} MB since the loop began (limit {limit} MB)",
                more / 1024
            )}));
        }
    }
    out
}

/// Put the breaks of grown resources in front of a verdict of the rules:
/// they are the reason named, whatever else fired and whether or not the
/// check passes.
pub fn apply(verdict: &mut Value, events: &[Value]) {
    let found = findings(events);
    let (Some(first), Some(v)) = (found.first().cloned(), verdict.as_object_mut()) else {
        return;
    };
    v.insert("break".into(), json!(true));
    v.insert("guard".into(), first["guard"].clone());
    v.insert("message".into(), first["message"].clone());
    match v.get_mut("fired").and_then(Value::as_array_mut) {
        Some(fired) => {
            for f in found.into_iter().rev() {
                fired.insert(0, f);
            }
        }
        None => {
            v.insert("fired".into(), json!(found));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn start(resources: Value) -> Value {
        json!({"type": "run.start", "data": {"resources": resources}})
    }

    fn at(data: Value) -> Value {
        json!({"type": "resources.state", "data": data})
    }

    #[test]
    fn limits_are_all_or_nothing() {
        assert_eq!(
            limits(&json!({"processes": 3, "disk_mb": 200})),
            Limits {
                processes: Some(3),
                disk_mb: Some(200)
            }
        );
        assert_eq!(limits(&json!({"processes": 0})).processes, Some(0));
        for bad in [
            json!({}),
            json!(null),
            json!(5),
            json!({"processes": -1}),
            json!({"processes": 1.5}),
            json!({"processes": "3"}),
            json!({"processes": 3, "disk": 200}),
        ] {
            assert!(limits(&bad).is_empty(), "{bad}");
        }
        let l = limits(&json!({"disk_mb": 50}));
        assert_eq!(l.to_json(), json!({"disk_mb": 50}));
    }

    #[test]
    fn growth_above_the_limit_breaks() {
        let log = |n: u64| {
            [
                start(json!({"processes": 2})),
                at(json!({"iteration": 0, "processes": 4, "disk_kb": null, "pids": [1, 2, 3, 4]})),
                at(json!({"iteration": 1, "processes": n, "disk_kb": null,
                    "new": [{"pid": 9, "command": "sleep 300"}]})),
            ]
        };
        assert!(findings(&log(6)).is_empty());
        let f = findings(&log(7));
        assert_eq!(f.len(), 1);
        assert_eq!(f[0]["guard"], GUARD_PROCESSES);
        assert_eq!(
            f[0]["message"],
            "7 processes work in the project, 3 more than before the loop (limit 2): sleep 300 and 2 more"
        );
        // fewer than at the baseline is not growth
        assert!(findings(&log(1)).is_empty());
    }

    #[test]
    fn disk_growth_is_counted_in_megabytes() {
        let log = |kb: u64| {
            [
                start(json!({"disk_mb": 3})),
                at(json!({"iteration": 0, "processes": null, "disk_kb": 1000})),
                at(json!({"iteration": 2, "processes": null, "disk_kb": kb})),
            ]
        };
        assert!(findings(&log(1000 + 3 * 1024)).is_empty());
        let f = findings(&log(1000 + 4 * 1024));
        assert_eq!(f[0]["guard"], GUARD_DISK);
        assert_eq!(
            f[0]["message"],
            "The project directory grew by 4 MB since the loop began (limit 3 MB)"
        );
    }

    #[test]
    fn no_limit_no_baseline_or_no_number_gives_no_break() {
        let base = at(json!({"iteration": 0, "processes": 1, "disk_kb": 10, "pids": [1]}));
        let grown = at(json!({"iteration": 1, "processes": 50, "disk_kb": 9_000_000}));
        // no limits in run.start
        assert!(findings(&[
            json!({"type": "run.start", "data": {}}),
            base.clone(),
            grown.clone()
        ])
        .is_empty());
        let s = start(json!({"processes": 2, "disk_mb": 1}));
        // only the baseline, or no baseline
        assert!(findings(&[s.clone(), base.clone()]).is_empty());
        assert!(findings(&[s.clone(), grown.clone()]).is_empty());
        // a number that could not be taken
        let unknown = at(json!({"iteration": 1, "processes": null, "disk_kb": null}));
        assert!(findings(&[s.clone(), base.clone(), unknown]).is_empty());
        // both at once: processes first
        let f = findings(&[s, base, grown]);
        assert_eq!(f.len(), 2);
        assert_eq!(f[0]["guard"], GUARD_PROCESSES);
        assert_eq!(f[1]["guard"], GUARD_DISK);
    }

    #[test]
    fn apply_puts_the_break_in_front() {
        let events = [
            start(json!({"processes": 0})),
            at(json!({"iteration": 0, "processes": 0, "disk_kb": null, "pids": []})),
            at(json!({"iteration": 1, "processes": 1, "disk_kb": null, "new": []})),
        ];
        let mut v = json!({"break": true, "guard": "wiggum:no_progress", "message": "m",
            "fired": [{"guard": "wiggum:no_progress", "message": "m"}], "warnings": [], "signals": {}});
        apply(&mut v, &events);
        assert_eq!(v["guard"], GUARD_PROCESSES);
        assert_eq!(v["fired"][1]["guard"], "wiggum:no_progress");
        let keys: Vec<&String> = v.as_object().unwrap().keys().collect();
        assert_eq!(
            keys,
            ["break", "guard", "message", "fired", "warnings", "signals"]
        );
        let mut v = json!({"break": false, "fired": []});
        apply(&mut v, &events[..2]);
        assert_eq!(v, json!({"break": false, "fired": []}));
    }

    #[test]
    fn the_directory_size_follows_its_files() {
        let dir = std::env::temp_dir().join(format!("wiggum-resources-{}", std::process::id()));
        fs::create_dir_all(dir.join(".claude")).unwrap();
        let before = disk_kb(&dir, DISK_WALK_LIMIT).unwrap();
        fs::write(dir.join("a.bin"), vec![7u8; 300 * 1024]).unwrap();
        // not counted: Wiggum's own folder
        fs::write(dir.join(".claude/log"), vec![7u8; 300 * 1024]).unwrap();
        let after = disk_kb(&dir, DISK_WALK_LIMIT).unwrap();
        fs::remove_dir_all(&dir).unwrap();
        let grown = after - before;
        assert!((290..=400).contains(&grown), "{grown}");
    }
}
