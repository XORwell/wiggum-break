//! `wiggum status`: the summary `wiggum.sh status` prints, line for line.
//!
//! Configuration is resolved as in wiggum.sh: `.claude/wiggum.json` in the
//! project, overridden by the WIGGUM_* environment variables.

use crate::eval::{self, Params};
use crate::jq::{self, interp, path, truthy};
use serde_json::Value;
use std::env;
use std::fs;
use std::path::{Path, PathBuf};

/// The settings of one project, as wiggum.sh resolves them.
pub struct Config {
    pub project: PathBuf,
    pub check: String,
    pub mode: String,
    pub idle: String,
    pub same: String,
    pub rules: Value,
    pub events_dir: PathBuf,
    pub check_timeout: String,
    pub on_break: String,
    pub on_break_timeout: String,
    pub on_break_action: String,
    pub handoff_max: u64,
    pub handoff_instruction: String,
    /// How often one loop may be resumed after a break (`wiggum step
    /// --start --resume`).
    pub resume_max: u64,
    /// End the Ralph loop when the check passes (off unless switched on).
    pub stop_on_pass: bool,
    /// Git pathspecs of files the agent must not change (none unless set).
    pub protect: Vec<String>,
    /// `skip`: wiggum:same_failure does not count a terse check output
    /// (terse.rs). Anything else: the frozen behaviour.
    pub terse_check: String,
    /// How far the processes and the disk use of the project may grow above
    /// the baseline of a loop (no limit unless set; resources.rs).
    pub resources: crate::resources::Limits,
}

/// Optional patterns as wiggum.sh accepts them: an object whose values are
/// all objects with a numeric `turns`; anything else counts as none.
fn valid_rules(v: &Value) -> bool {
    v.as_object().is_some_and(|m| {
        m.values().all(|r| {
            r.as_object()
                .is_some_and(|o| o.get("turns").is_some_and(Value::is_number))
        })
    })
}

/// `${VAR:-}`: set and non-empty.
fn env_nonempty(k: &str) -> Option<String> {
    env::var(k).ok().filter(|v| !v.is_empty())
}

impl Config {
    pub fn load(project: Option<PathBuf>) -> Config {
        let project = project
            .or_else(|| env_nonempty("CLAUDE_PROJECT_DIR").map(PathBuf::from))
            .or_else(|| env::current_dir().ok())
            .unwrap_or_else(|| PathBuf::from("."));
        let file: Option<Value> = fs::read_to_string(project.join(".claude/wiggum.json"))
            .ok()
            .and_then(|t| serde_json::from_str(&t).ok());
        // `jq -r '.[$k] // empty'`, then `${v:-default}`
        let cfg = |k: &str, default: &str| -> String {
            let v = file
                .as_ref()
                .and_then(|f| f.get(k))
                .filter(|v| truthy(v))
                .map(jq::raw)
                .unwrap_or_default();
            if v.is_empty() {
                default.to_string()
            } else {
                v
            }
        };
        // WIGGUM_CHECK wins even when set to the empty string (`${VAR-...}`).
        let check = env::var("WIGGUM_CHECK").unwrap_or_else(|_| cfg("check", ""));
        let mode = env_nonempty("WIGGUM_MODE").unwrap_or_else(|| cfg("mode", "enforce"));
        let idle = env_nonempty("WIGGUM_IDLE_TURNS").unwrap_or_else(|| cfg("idle_turns", "2"));
        let same = env_nonempty("WIGGUM_SAME_OUTPUT_TURNS")
            .unwrap_or_else(|| cfg("same_output_turns", "3"));
        let rules_text = env_nonempty("WIGGUM_RULES").unwrap_or_else(|| cfg("rules", ""));
        let rules = serde_json::from_str::<Value>(&rules_text)
            .ok()
            .filter(valid_rules)
            .unwrap_or(Value::Null);
        let events_dir = env_nonempty("WIGGUM_EVENTS_DIR")
            .map(|d| project.join(d))
            .unwrap_or_else(|| project.join(".claude/wiggum"));
        let check_timeout =
            env_nonempty("WIGGUM_CHECK_TIMEOUT").unwrap_or_else(|| cfg("check_timeout", "300"));
        let on_break = env::var("WIGGUM_ON_BREAK").unwrap_or_else(|_| cfg("on_break", ""));
        let on_break_timeout = env_nonempty("WIGGUM_ON_BREAK_TIMEOUT")
            .unwrap_or_else(|| cfg("on_break_timeout", "60"));
        let on_break_action = env_nonempty("WIGGUM_ON_BREAK_ACTION")
            .unwrap_or_else(|| cfg("on_break_action", "stop"));
        let handoff_max =
            env_nonempty("WIGGUM_HANDOFF_MAX").unwrap_or_else(|| cfg("handoff_max", "1"));
        // wiggum.sh: anything but digits means 1
        let handoff_max =
            if !handoff_max.is_empty() && handoff_max.bytes().all(|b| b.is_ascii_digit()) {
                handoff_max.parse().unwrap_or(u64::MAX)
            } else {
                1
            };
        let handoff_instruction = env::var("WIGGUM_HANDOFF_INSTRUCTION")
            .unwrap_or_else(|_| cfg("handoff_instruction", ""));
        let resume_max = env_nonempty("WIGGUM_RESUME_MAX")
            .unwrap_or_else(|| cfg("resume_max", "1"))
            .parse()
            .unwrap_or(1);
        let stop_on_pass = matches!(
            env_nonempty("WIGGUM_STOP_ON_PASS")
                .unwrap_or_else(|| cfg("stop_on_pass", "false"))
                .as_str(),
            "true" | "1"
        );
        // WIGGUM_PROTECT is a JSON array like the `protect` of the file.
        let protect = match env_nonempty("WIGGUM_PROTECT") {
            Some(t) => serde_json::from_str::<Value>(&t).unwrap_or(Value::Null),
            None => file
                .as_ref()
                .and_then(|f| f.get("protect"))
                .cloned()
                .unwrap_or(Value::Null),
        };
        let protect = crate::protect::specs(&protect);
        let terse_check =
            env_nonempty("WIGGUM_TERSE_CHECK").unwrap_or_else(|| cfg("terse_check", "count"));
        // WIGGUM_RESOURCES is a JSON object like the `resources` of the file.
        let resources = match env_nonempty("WIGGUM_RESOURCES") {
            Some(t) => serde_json::from_str::<Value>(&t).unwrap_or(Value::Null),
            None => file
                .as_ref()
                .and_then(|f| f.get("resources"))
                .cloned()
                .unwrap_or(Value::Null),
        };
        let resources = crate::resources::limits(&resources);
        Config {
            project,
            check,
            mode,
            idle,
            same,
            rules,
            events_dir,
            check_timeout,
            on_break,
            on_break_timeout,
            on_break_action,
            handoff_max,
            handoff_instruction,
            resume_max,
            stop_on_pass,
            protect,
            terse_check,
            resources,
        }
    }
}

pub fn read_json(p: &Path) -> Result<Value, String> {
    let t = fs::read_to_string(p).map_err(|e| format!("{}: {e}", p.display()))?;
    serde_json::from_str(&t).map_err(|e| format!("{}: {e}", p.display()))
}

/// The lines of the summary; errors go to stderr as wiggum.sh's jq would
/// print them, and the summary stops where wiggum.sh's would.
pub fn status(cfg: &Config, out: &mut Vec<String>, err: &mut Vec<String>) {
    if !cfg.project.is_dir() {
        // wiggum.sh: `cd "$PROJECT" || exit 0`
        return;
    }
    let current_path = cfg.events_dir.join("current");
    if !current_path.is_file() {
        out.push("Wiggum: no loop recorded in this project yet.".into());
        return;
    }
    let current = match read_json(&current_path) {
        Ok(v) => v,
        Err(e) => {
            err.push(e);
            Value::Null
        }
    };
    let log_name = current
        .get("log")
        .map(jq::raw)
        .unwrap_or_else(|| "null".into());
    let check = if cfg.check.is_empty() {
        "<none, progress cannot be judged>"
    } else {
        &cfg.check
    };
    out.push(format!("Wiggum mode: {}; check: {check}", cfg.mode));
    let open = if truthy(current.get("open").unwrap_or(&Value::Null)) {
        "open"
    } else {
        "closed"
    };
    out.push(format!("Log: {log_name} ({open})"));
    let log = cfg.project.join(&log_name);
    if !log.is_file() {
        return;
    }
    let events = match fs::read_to_string(&log)
        .map_err(|e| e.to_string())
        .and_then(|t| eval::parse_events(&t))
    {
        Ok(e) => e,
        Err(e) => {
            err.push(e);
            return;
        }
    };
    if let Err(e) = summary(&events, out) {
        err.push(e);
    }
    let params = (|| -> Result<Params, String> {
        Ok(Params {
            idle: serde_json::from_str(&cfg.idle).map_err(|e| format!("idle_turns: {e}"))?,
            same: serde_json::from_str(&cfg.same).map_err(|e| format!("same_output_turns: {e}"))?,
            rules: cfg.rules.clone(),
        })
    })();
    match params.and_then(|p| eval::evaluate(&events, &p)) {
        Ok(v) => {
            let signals = v["signals"]
                .as_object()
                .map(|m| {
                    m.iter()
                        .map(|(k, v)| format!("{k}={}", interp(v)))
                        .collect::<Vec<_>>()
                        .join(", ")
                })
                .unwrap_or_default();
            out.push(format!("Signals: {signals}"));
        }
        Err(e) => err.push(e),
    }
}

fn of_type<'a>(events: &'a [Value], t: &str) -> Result<Vec<&'a Value>, String> {
    let mut v = Vec::new();
    for e in events {
        if jq::index(e, "type")?.as_str() == Some(t) {
            v.push(e);
        }
    }
    Ok(v)
}

/// Lines are pushed one by one: where jq fails part way, the lines before
/// the failure have been printed, as with wiggum.sh.
fn summary(events: &[Value], lines: &mut Vec<String>) -> Result<(), String> {
    let checks = of_type(events, "check.result")?
        .into_iter()
        .map(|c| {
            Ok(if truthy(path(c, &["data", "passed"])?) {
                "pass"
            } else {
                "fail"
            })
        })
        .collect::<Result<Vec<_>, String>>()?
        .join(" ");
    let warnings = of_type(events, "guard.warning")?;
    let brk = of_type(events, "wiggum.break")?.last().copied();
    lines.push(format!(
        "Iterations: {}",
        of_type(events, "loop.iteration")?.len()
    ));
    lines.push(format!(
        "Checks: {}",
        if checks.is_empty() { "-" } else { &checks }
    ));
    for w in warnings {
        lines.push(format!(
            "Warning (iteration {}): {}",
            interp(path(w, &["data", "iteration"])?),
            interp(path(w, &["data", "message"])?)
        ));
    }
    if let Some(b) = brk {
        lines.push(format!(
            "Wiggum Break at iteration {} ({}): {}",
            interp(path(b, &["data", "iteration"])?),
            interp(path(b, &["data", "mode"])?),
            interp(path(b, &["data", "message"])?)
        ));
    }
    if let Some(c) = of_type(events, "wiggum.callback")?.last() {
        let timed_out = if truthy(path(c, &["data", "timed_out"])?) {
            " (timed out)"
        } else {
            ""
        };
        lines.push(format!(
            "On break: exit {}{timed_out} after {} ms: {}",
            interp(path(c, &["data", "exit"])?),
            interp(path(c, &["data", "duration_ms"])?),
            interp(path(c, &["data", "command"])?)
        ));
    }
    if let Some(h) = of_type(events, "wiggum.handoff")?.last() {
        lines.push(format!(
            "Handover after iteration {}: {} of {} in this session",
            interp(path(h, &["data", "iteration"])?),
            interp(path(h, &["data", "number"])?),
            interp(path(h, &["data", "max"])?)
        ));
    }
    if let Some(p) = of_type(events, "wiggum.pass")?.last() {
        lines.push(format!(
            "Check passed at iteration {} ({})",
            interp(path(p, &["data", "iteration"])?),
            interp(path(p, &["data", "mode"])?)
        ));
    }
    Ok(())
}
