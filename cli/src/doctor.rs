//! `wiggum doctor`: checks a project before a loop runs.
//!
//! The hooks never fail a session: a setting they cannot read is ignored,
//! and a check they cannot judge means no break. That is right while a loop
//! runs and leaves mistakes unseen. The doctor names them beforehand:
//!
//! - the project: a git work tree (the working tree is hashed with git);
//! - `.claude/wiggum.json`: not JSON, keys the hooks do not know, values
//!   they would replace or ignore without a word;
//! - the check, run twice on the unchanged project: its time against the
//!   limit; no output, an output that differs between the two runs or a
//!   check that changes the working tree (in each case a default rule can
//!   never fire); a terse output (`wiggum:same_failure` cuts off a loop
//!   that advances, see terse.rs).
//!
//! Levels: `fail` Wiggum cannot work as configured, `warn` something weakens
//! it, `info` and `ok` for the record. Exit status 1 when anything fails
//! (with `--strict` also on a warning).

use crate::hook::{hash16, in_work_tree, normalize, parse_duration, run_shell, tree_hash};
use crate::jq::compact;
use crate::protect;
use crate::resources;
use crate::status::Config;
use crate::terse;
use serde_json::{json, Value};
use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Level {
    Ok,
    Info,
    Warn,
    Fail,
}

impl Level {
    fn label(self) -> &'static str {
        match self {
            Level::Ok => "ok",
            Level::Info => "info",
            Level::Warn => "warn",
            Level::Fail => "fail",
        }
    }
}

#[derive(Debug)]
pub struct Finding {
    pub level: Level,
    /// A stable name for scripts and tests.
    pub id: &'static str,
    pub message: String,
}

pub struct Options {
    pub project: Option<PathBuf>,
    /// Run the check (twice). Without it only the configuration is read.
    pub run_check: bool,
}

/// The keys of `.claude/wiggum.json` the hooks read.
const KEYS: &[&str] = &[
    "check",
    "mode",
    "idle_turns",
    "same_output_turns",
    "check_timeout",
    "on_break",
    "on_break_timeout",
    "on_break_action",
    "handoff_max",
    "handoff_instruction",
    "rules",
    "stop_on_pass",
    "protect",
    "terse_check",
    "resume_max",
    "resources",
];

/// The optional patterns the rules know.
const PATTERNS: &[&str] = &[
    "cycle",
    "no_count_gain",
    "asks_human",
    "same_message",
    "output_cycle",
    "first_repeat",
];

/// Environment variables that override the file.
const ENV: &[&str] = &[
    "WIGGUM_CHECK",
    "WIGGUM_MODE",
    "WIGGUM_IDLE_TURNS",
    "WIGGUM_SAME_OUTPUT_TURNS",
    "WIGGUM_CHECK_TIMEOUT",
    "WIGGUM_ON_BREAK",
    "WIGGUM_ON_BREAK_TIMEOUT",
    "WIGGUM_ON_BREAK_ACTION",
    "WIGGUM_HANDOFF_MAX",
    "WIGGUM_HANDOFF_INSTRUCTION",
    "WIGGUM_RULES",
    "WIGGUM_STOP_ON_PASS",
    "WIGGUM_PROTECT",
    "WIGGUM_TERSE_CHECK",
    "WIGGUM_RESUME_MAX",
    "WIGGUM_RESOURCES",
    "WIGGUM_EVENTS_DIR",
];

/// Edit distance, for "did you mean".
fn distance(a: &str, b: &str) -> usize {
    let (a, b): (Vec<char>, Vec<char>) = (a.chars().collect(), b.chars().collect());
    let mut row: Vec<usize> = (0..=b.len()).collect();
    for i in 1..=a.len() {
        let mut prev = row[0];
        row[0] = i;
        for j in 1..=b.len() {
            let cur = row[j];
            row[j] = (prev + usize::from(a[i - 1] != b[j - 1]))
                .min(row[j] + 1)
                .min(row[j - 1] + 1);
            prev = cur;
        }
    }
    row[b.len()]
}

/// The known name closest to `name`, when it is close enough to be a typo.
fn nearest<'a>(name: &str, known: &[&'a str]) -> Option<&'a str> {
    known
        .iter()
        .map(|k| (distance(&name.to_lowercase(), k), *k))
        .min()
        .filter(|(d, k)| *d <= 2.max(k.len() / 4))
        .map(|(_, k)| k)
}

fn shorten(s: &str, n: usize) -> String {
    if s.chars().count() <= n {
        s.to_string()
    } else {
        format!("{}...", s.chars().take(n).collect::<String>())
    }
}

struct Doctor {
    findings: Vec<Finding>,
}

impl Doctor {
    fn add(&mut self, level: Level, id: &'static str, message: String) {
        self.findings.push(Finding { level, id, message });
    }
}

/// A setting as the hooks get it: the environment variable when it is set
/// and not empty, else the value in the file.
fn raw_setting(file: Option<&Value>, key: &str, var: &str) -> Option<Value> {
    if let Some(v) = env::var(var).ok().filter(|v| !v.is_empty()) {
        return Some(Value::String(v));
    }
    file.and_then(|f| f.get(key))
        .filter(|v| !v.is_null())
        .cloned()
}

fn as_text(v: &Value) -> String {
    match v {
        Value::String(s) => s.clone(),
        other => compact(other),
    }
}

/// A threshold of the rules: a whole number of at least 1.
fn threshold(d: &mut Doctor, id: &'static str, key: &str, value: &str) {
    match serde_json::from_str::<Value>(value) {
        Ok(v) if v.as_i64().is_some_and(|n| n >= 1) => {}
        Ok(_) => d.add(
            Level::Fail,
            id,
            format!("{key} is {value}: it must be a whole number of at least 1, or the rules do not fire as meant"),
        ),
        Err(_) => d.add(
            Level::Fail,
            id,
            format!("{key} is {value:?}, not a number: the rules cannot be evaluated and no loop is ever stopped"),
        ),
    }
}

fn duration_ok(s: &str) -> bool {
    let s = s.trim();
    let num = s.strip_suffix(['s', 'm', 'h', 'd']).unwrap_or(s);
    num.parse::<f64>().is_ok_and(|v| v.is_finite() && v > 0.0)
}

fn on_path(tool: &str) -> bool {
    env::var_os("PATH").is_some_and(|p| env::split_paths(&p).any(|d| d.join(tool).is_file()))
}

/// Paths `git status` names: changed or untracked, `.claude/` left out.
fn dirty_paths(dir: &Path) -> Vec<String> {
    Command::new("git")
        .args([
            "status",
            "--porcelain",
            "--untracked-files=all",
            "--",
            ".",
            ":(exclude).claude",
        ])
        .current_dir(dir)
        .stderr(Stdio::null())
        .output()
        .map(|o| {
            String::from_utf8_lossy(&o.stdout)
                .lines()
                .filter_map(|l| l.get(3..).map(str::to_string))
                .collect()
        })
        .unwrap_or_default()
}

fn config_file(d: &mut Doctor, project: &Path) -> Option<Value> {
    let path = project.join(".claude/wiggum.json");
    let Ok(text) = fs::read_to_string(&path) else {
        d.add(
            Level::Info,
            "config.absent",
            "no .claude/wiggum.json: the defaults apply".into(),
        );
        return None;
    };
    let value = match serde_json::from_str::<Value>(&text) {
        Ok(v) => v,
        Err(e) => {
            d.add(
                Level::Fail,
                "config.json",
                format!(
                    ".claude/wiggum.json is not valid JSON ({e}): the hooks ignore the whole file"
                ),
            );
            return None;
        }
    };
    let Some(map) = value.as_object() else {
        d.add(
            Level::Fail,
            "config.json",
            ".claude/wiggum.json is not a JSON object: the hooks ignore the whole file".into(),
        );
        return None;
    };
    let mut unknown = false;
    for key in map.keys().filter(|k| !KEYS.contains(&k.as_str())) {
        unknown = true;
        let hint = nearest(key, KEYS)
            .map(|k| format!(" (did you mean `{k}`?)"))
            .unwrap_or_default();
        d.add(
            Level::Warn,
            "config.unknown_key",
            format!("unknown key `{key}`{hint}: the hooks ignore it"),
        );
    }
    if !unknown {
        d.add(
            Level::Ok,
            "config.file",
            ".claude/wiggum.json: valid JSON, every key known".into(),
        );
    }
    Some(value)
}

fn settings(d: &mut Doctor, cfg: &Config, file: Option<&Value>) {
    match cfg.mode.as_str() {
        "enforce" => {}
        "shadow" => d.add(
            Level::Info,
            "mode.shadow",
            "mode shadow: breaks are recorded, the loop is not stopped".into(),
        ),
        "off" => d.add(Level::Warn, "mode.off", "mode off: Wiggum records nothing and stops nothing".into()),
        other => d.add(
            Level::Fail,
            "mode.unknown",
            format!("mode is `{other}`, not enforce, shadow or off: breaks are recorded and the loop is not stopped"),
        ),
    }
    threshold(d, "idle_turns", "idle_turns", &cfg.idle);
    threshold(d, "same_output_turns", "same_output_turns", &cfg.same);

    if let Some(raw) = raw_setting(file, "rules", "WIGGUM_RULES") {
        if cfg.rules.is_null() {
            d.add(
                Level::Fail,
                "rules.malformed",
                format!(
                    "rules is {}: every pattern needs the form {{\"turns\": N}}; the hooks ignore the whole value, so no optional pattern is on",
                    shorten(&as_text(&raw), 80)
                ),
            );
        }
    }
    if let Some(rules) = cfg.rules.as_object() {
        for name in rules.keys().filter(|n| !PATTERNS.contains(&n.as_str())) {
            let hint = nearest(name, PATTERNS)
                .map(|k| format!(" (did you mean `{k}`?)"))
                .unwrap_or_default();
            d.add(
                Level::Warn,
                "rules.unknown",
                format!("unknown pattern `{name}` in rules{hint}: it has no effect"),
            );
        }
    }
    if !matches!(cfg.on_break_action.as_str(), "stop" | "handoff") {
        d.add(
            Level::Warn,
            "on_break_action",
            format!(
                "on_break_action is `{}`, not stop or handoff: a break stops",
                cfg.on_break_action
            ),
        );
    }
    for (id, key, value) in [
        ("check_timeout", "check_timeout", &cfg.check_timeout),
        (
            "on_break_timeout",
            "on_break_timeout",
            &cfg.on_break_timeout,
        ),
    ] {
        if !duration_ok(value) {
            d.add(
                Level::Fail,
                id,
                format!("{key} is `{value}`, not a time in seconds"),
            );
        }
    }
    if let Some(raw) = raw_setting(file, "stop_on_pass", "WIGGUM_STOP_ON_PASS") {
        if !matches!(as_text(&raw).as_str(), "true" | "false" | "1" | "0") {
            d.add(
                Level::Warn,
                "stop_on_pass",
                format!(
                    "stop_on_pass is {}, not true or false: it counts as false",
                    shorten(&as_text(&raw), 40)
                ),
            );
        }
    }
    if let Some(raw) = raw_setting(file, "terse_check", "WIGGUM_TERSE_CHECK") {
        if !matches!(as_text(&raw).as_str(), "skip" | "count") {
            d.add(
                Level::Warn,
                "terse_check",
                format!(
                    "terse_check is {}, not skip or count: it counts as count",
                    shorten(&as_text(&raw), 40)
                ),
            );
        }
    }
    if let Some(raw) = raw_setting(file, "handoff_max", "WIGGUM_HANDOFF_MAX") {
        let t = as_text(&raw);
        if t.is_empty() || !t.bytes().all(|b| b.is_ascii_digit()) {
            d.add(
                Level::Warn,
                "handoff_max",
                format!(
                    "handoff_max is {}, not a number: it counts as 1",
                    shorten(&t, 40)
                ),
            );
        }
    }
    let set: Vec<&str> = ENV
        .iter()
        .copied()
        .filter(|v| env::var_os(v).is_some())
        .collect();
    if !set.is_empty() {
        d.add(
            Level::Info,
            "env",
            format!(
                "set in the environment, overriding the file: {}",
                set.join(", ")
            ),
        );
    }
}

fn protected(d: &mut Doctor, cfg: &Config, file: Option<&Value>, git: bool) {
    let Some(raw) = raw_setting(file, "protect", "WIGGUM_PROTECT") else {
        return;
    };
    if cfg.protect.is_empty() {
        d.add(
            Level::Fail,
            "protect.malformed",
            format!(
                "protect is {}, not a list of paths: no file is protected",
                shorten(&as_text(&raw), 80)
            ),
        );
        return;
    }
    if !git {
        d.add(
            Level::Fail,
            "protect.no_git",
            "protect needs a git work tree: no file is protected".into(),
        );
        return;
    }
    let mut all = 0;
    for spec in &cfg.protect {
        let n = protect::files(&cfg.project, std::slice::from_ref(spec)).map_or(0, |m| m.len());
        all += n;
        if n == 0 {
            d.add(
                Level::Warn,
                "protect.no_match",
                format!("protect: `{spec}` names no file"),
            );
        }
    }
    if all > 0 {
        d.add(
            Level::Ok,
            "protect",
            format!("protect: {all} file(s) watched"),
        );
    }
}

/// `resources`: is the setting read, and can the two numbers be taken here?
fn resource_limits(d: &mut Doctor, cfg: &Config, file: Option<&Value>) {
    let Some(raw) = raw_setting(file, "resources", "WIGGUM_RESOURCES") else {
        return;
    };
    let limits = cfg.resources;
    if limits.is_empty() {
        d.add(
            Level::Fail,
            "resources.malformed",
            format!(
                "resources is {}, not an object with `processes`, `disk_mb` or both as whole numbers: nothing is limited",
                shorten(&as_text(&raw), 80)
            ),
        );
        return;
    }
    if let Some(limit) = limits.processes {
        match resources::processes(&cfg.project) {
            Some(p) => d.add(
                Level::Ok,
                "resources.processes",
                format!(
                    "resources: {} process(es) work in the project now; a loop breaks at {limit} more than at its start",
                    p.len()
                ),
            ),
            None => d.add(
                Level::Warn,
                "resources.no_proc",
                "resources: this system has no /proc, so processes are not counted and their limit never fires".into(),
            ),
        }
    }
    if let Some(limit) = limits.disk_mb {
        let start = std::time::Instant::now();
        match resources::disk_kb(&cfg.project, resources::DISK_WALK_LIMIT) {
            Some(kb) => d.add(
                Level::Ok,
                "resources.disk",
                format!(
                    "resources: the project directory holds {} MB (measured in {} ms, once per iteration); a loop breaks at {limit} MB more than at its start",
                    kb / 1024,
                    start.elapsed().as_millis()
                ),
            ),
            None => d.add(
                Level::Warn,
                "resources.disk_slow",
                format!(
                    "resources: measuring the project directory takes longer than {} s, so its size is not known and the disk limit never fires",
                    resources::DISK_WALK_LIMIT.as_secs()
                ),
            ),
        }
    }
}

/// The first line that differs between two outputs, both sides shortened.
fn first_difference(a: &str, b: &str) -> String {
    let (mut la, mut lb) = (a.lines(), b.lines());
    loop {
        match (la.next(), lb.next()) {
            (Some(x), Some(y)) if x == y => continue,
            (x, y) => {
                return format!(
                    "`{}` and `{}`",
                    shorten(x.unwrap_or("<end of output>"), 70),
                    shorten(y.unwrap_or("<end of output>"), 70)
                )
            }
        }
    }
}

fn check(d: &mut Doctor, cfg: &Config, git: bool, run: bool) {
    if cfg.check.is_empty() {
        d.add(
            Level::Fail,
            "check.none",
            "no check: Wiggum records the loop, cannot judge progress and never stops it. Set one with `/wiggum-break:check <command>` or \"check\" in .claude/wiggum.json".into(),
        );
        return;
    }
    if !run {
        d.add(
            Level::Info,
            "check.not_run",
            format!("check: {} (not run)", shorten(&cfg.check, 100)),
        );
        return;
    }
    let limit = parse_duration(&cfg.check_timeout, 300.0);
    let dirty_before = dirty_paths(&cfg.project);
    let (code, out, ms) = run_shell(&cfg.check, &cfg.project, None, &[], limit);
    if code == 124 {
        d.add(
            Level::Fail,
            "check.timeout",
            format!(
                "the check did not finish within check_timeout ({} s): every check of a loop would count as failed",
                limit.as_secs_f64()
            ),
        );
        return;
    }
    if ms as f64 > limit.as_secs_f64() * 500.0 {
        d.add(
            Level::Warn,
            "check.slow",
            format!(
                "the check took {:.1} s, more than half of check_timeout ({} s): on a loaded machine it is cut off and counts as failed",
                ms as f64 / 1000.0,
                limit.as_secs_f64()
            ),
        );
    }
    if code == 0 {
        d.add(
            Level::Info,
            "check.passes",
            format!("the check passes now (exit 0, {ms} ms): a loop on this state has nothing left to do; its output on a failure could not be looked at"),
        );
        return;
    }
    let tree1 = tree_hash(&cfg.project);
    let (code2, out2, _) = run_shell(&cfg.check, &cfg.project, None, &[], limit);
    let tree2 = tree_hash(&cfg.project);

    let mut sound = true;
    if out.trim().is_empty() {
        sound = false;
        d.add(
            Level::Fail,
            "check.silent",
            format!("the check fails (exit {code}) without any output: the rules compare the output of failing checks, so neither wiggum:no_progress nor wiggum:same_failure can ever fire. Let it print what fails"),
        );
    } else {
        let norm = |c: i32, o: &str| hash16(normalize(&format!("{c}\0{o}")).as_bytes());
        if norm(code, &out) != norm(code2, &out2) {
            sound = false;
            let what = if code != code2 {
                format!("exit {code} and exit {code2}")
            } else {
                first_difference(&normalize(&out), &normalize(&out2))
            };
            d.add(
                Level::Fail,
                "check.unstable",
                format!("two runs of the check on the same files differ ({what}): Wiggum reads every check as a new result, so neither wiggum:no_progress nor wiggum:same_failure can ever fire. Remove what changes from run to run (time stamps, random order, temporary paths, addresses); durations like `0.01s` are already ignored"),
            );
        } else if terse::is_terse(&out) {
            if terse::skip(&cfg.terse_check) {
                d.add(
                    Level::Ok,
                    "check.terse_skipped",
                    format!("the check prints one line without a number (`{}`); terse_check is skip, so wiggum:same_failure does not count it", shorten(out.trim(), 60)),
                );
            } else {
                sound = false;
                d.add(
                    Level::Warn,
                    "check.terse",
                    format!("the check prints one line without a number (`{}`): it prints the same while the task advances, and wiggum:same_failure cuts the loop off after {} equal failures. Let the check print a summary (the last lines of the test runner), or set terse_check to skip", shorten(out.trim(), 60), cfg.same),
                );
            }
        }
    }
    if git && tree1.is_some() && tree1 != tree2 {
        sound = false;
        let new: Vec<String> = dirty_paths(&cfg.project)
            .into_iter()
            .filter(|p| !dirty_before.contains(p))
            .take(5)
            .collect();
        let named = if new.is_empty() {
            String::new()
        } else {
            format!(" (new since the first run: {})", new.join(", "))
        };
        d.add(
            Level::Fail,
            "check.changes_tree",
            format!("every run of the check changes the working tree{named}: Wiggum sees a change in every iteration, so wiggum:no_progress can never fire. Write such files outside the project or add them to .gitignore"),
        );
    }
    if sound {
        d.add(
            Level::Ok,
            "check",
            format!(
                "the check fails (exit {code}, {ms} ms, {} line(s) of output), the same in two runs, and leaves the working tree alone",
                out.trim().lines().count()
            ),
        );
    }
}

pub fn examine(opt: &Options) -> Vec<Finding> {
    let mut d = Doctor {
        findings: Vec::new(),
    };
    let cfg = Config::load(opt.project.clone());
    if !cfg.project.is_dir() {
        d.add(
            Level::Fail,
            "project",
            format!("{} is not a directory", cfg.project.display()),
        );
        return d.findings;
    }
    for tool in ["git", "bash"] {
        if !on_path(tool) {
            d.add(
                Level::Fail,
                "tools",
                format!("`{tool}` is not on the PATH: Wiggum needs it"),
            );
        }
    }
    let missing: Vec<&str> = ["jq", "perl"].into_iter().filter(|t| !on_path(t)).collect();
    if !missing.is_empty() {
        d.add(
            Level::Info,
            "tools.bash_hooks",
            format!(
                "not on the PATH: {}. The plugin's bash hooks need them; this binary does not",
                missing.join(", ")
            ),
        );
    }
    let git = in_work_tree(&cfg.project);
    if git {
        d.add(
            Level::Ok,
            "git",
            format!("{} is a git work tree", cfg.project.display()),
        );
    } else {
        d.add(
            Level::Fail,
            "git",
            format!("{} is not a git work tree: Wiggum cannot see whether files change, so wiggum:no_progress never fires and protect does nothing. Run `git init`", cfg.project.display()),
        );
    }
    let file = config_file(&mut d, &cfg.project);
    settings(&mut d, &cfg, file.as_ref());
    protected(&mut d, &cfg, file.as_ref(), git);
    resource_limits(&mut d, &cfg, file.as_ref());
    check(&mut d, &cfg, git, opt.run_check);
    d.findings
}

fn count(findings: &[Finding], level: Level) -> usize {
    findings.iter().filter(|f| f.level == level).count()
}

/// Exit status: 1 when a finding fails (with `strict` also on a warning).
pub fn status(findings: &[Finding], strict: bool) -> u8 {
    let bad = count(findings, Level::Fail)
        + if strict {
            count(findings, Level::Warn)
        } else {
            0
        };
    u8::from(bad > 0)
}

pub fn report_text(findings: &[Finding]) -> Vec<String> {
    let mut out: Vec<String> = findings
        .iter()
        .map(|f| format!("{:<5} {}", f.level.label(), f.message))
        .collect();
    let (fails, warns) = (count(findings, Level::Fail), count(findings, Level::Warn));
    out.push(match (fails, warns) {
        (0, 0) => "Wiggum is ready for a loop in this project.".into(),
        (0, w) => format!("Wiggum works in this project; {w} warning(s)."),
        (f, w) => format!("{f} problem(s) to fix before a loop, {w} warning(s)."),
    });
    out
}

pub fn report_json(findings: &[Finding]) -> String {
    let list: Vec<Value> = findings
        .iter()
        .map(|f| json!({"level": f.level.label(), "id": f.id, "message": f.message}))
        .collect();
    compact(&json!({
        "findings": list,
        "fail": count(findings, Level::Fail),
        "warn": count(findings, Level::Warn),
    }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_typo_gets_a_hint_and_another_word_does_not() {
        assert_eq!(nearest("chek", KEYS), Some("check"));
        assert_eq!(nearest("stop_on_Pass", KEYS), Some("stop_on_pass"));
        assert_eq!(nearest("output_cylce", PATTERNS), Some("output_cycle"));
        assert_eq!(nearest("first_repaet", PATTERNS), Some("first_repeat"));
        assert_eq!(nearest("colour", KEYS), None);
    }

    #[test]
    fn durations_as_timeout_reads_them() {
        assert!(duration_ok("300"));
        assert!(duration_ok("2m"));
        assert!(duration_ok("0.5"));
        assert!(!duration_ok("soon"));
        assert!(!duration_ok("0"));
        assert!(!duration_ok(""));
    }

    #[test]
    fn the_first_differing_line_is_named() {
        assert_eq!(first_difference("a\nb\nc", "a\nx\nc"), "`b` and `x`");
        assert_eq!(first_difference("a", "a\nb"), "`<end of output>` and `b`");
    }

    #[test]
    fn the_exit_status_follows_the_worst_finding() {
        let f = |level| Finding {
            level,
            id: "x",
            message: String::new(),
        };
        assert_eq!(status(&[f(Level::Ok), f(Level::Info)], true), 0);
        assert_eq!(status(&[f(Level::Warn)], false), 0);
        assert_eq!(status(&[f(Level::Warn)], true), 1);
        assert_eq!(status(&[f(Level::Fail)], false), 1);
    }
}
