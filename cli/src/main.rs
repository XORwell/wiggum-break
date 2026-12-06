//! wiggum: the Wiggum Break rules as a standalone binary.
//!
//!   wiggum eval [--idle N] [--same N] [--rules JSON] [LOG...]
//!   wiggum replay [--idle N] [--same N] [--rules JSON] [--caps LIST] [PATH...]
//!   wiggum status [--project DIR]
//!   wiggum doctor [--project DIR] [--no-run] [--strict] [--json]
//!   wiggum hook prompt|stop
//!
//! `eval` prints the verdict `jq -s -c -f eval.jq` prints for the same log
//! (stdin when no LOG or `-` is given). `status` prints what
//! `wiggum.sh status` prints. The plugin's hooks stay in bash; this binary is
//! the base for running Wiggum outside Claude Code.

mod doctor;
mod eval;
mod hook;
mod jq;
mod protect;
mod replay;
mod resources;
mod status;
mod terse;

use serde_json::Value;
use std::io::{self, Read, Write};
use std::path::PathBuf;
use std::process::ExitCode;

const USAGE: &str = "\
usage: wiggum eval [--idle N] [--same N] [--rules JSON] [LOG...]
       wiggum replay [--idle N] [--same N] [--rules JSON] [--caps LIST]
                     [--terse-check skip|count] [--all] [--json] [PATH...]
       wiggum status [--project DIR]
       wiggum doctor [--project DIR] [--no-run] [--strict] [--json]
       wiggum hook prompt|stop
       wiggum step --start [--resume]
       wiggum step [--new] [--message TEXT | --message-file FILE]
       wiggum step --break GUARD [--reason TEXT]
       wiggum --version

eval    verdict of the Wiggum Break rules on one loop's event log (JSONL;
        stdin when no LOG is given), as eval.jq computes it
        --idle N      turns without progress for wiggum:no_progress (default 2)
        --same N      equal failing checks for wiggum:same_failure (default 3)
        --rules JSON  optional patterns, e.g. '{\"asks_human\":{\"turns\":2}}'
replay  what a set of rules would have done on recorded loops, to try a
        rule before it is switched on. The rules are evaluated after every
        check of every loop, as the hooks do while a loop runs. Printed: how
        many loops whose check never passed are stopped early and how many
        iterations that saves, how many loops are cut off before their check
        passed, and the same for fixed caps
        PATH          a loop log, a directory of loop logs (*.jsonl) or a
                      file of the study export (data/runs/*.jsonl); default:
                      the loop logs of the project (.claude/wiggum/)
        --idle, --same, --rules   as for eval
        --terse-check skip   as the setting terse_check: wiggum:same_failure
                      does not count a failing check whose output is one line
                      without a number (default count: it does)
        --caps LIST   caps to compare with (default 3,5,8; none: no caps)
        --all         also list every loop the rules stop
        --json        one JSON object: the rules, every loop, the sums
status  summary of the latest loop log of a project (default: the
        CLAUDE_PROJECT_DIR or the current directory)
doctor  checks a project before a loop runs: a git work tree, the settings
        in .claude/wiggum.json (not JSON, unknown keys, values the hooks
        would ignore without a word) and the check, which is run twice: its
        time against the limit, no output, an output that differs between
        the two runs, a check that changes the working tree (in each case a
        default rule can never fire), an output of one line without a number
        (wiggum:same_failure then cuts off a loop that advances). Lines
        start with ok, info, warn or fail; exit status 1 when one fails
        --no-run   do not run the check, read the settings only
        --strict   exit status 1 on a warning too
        --json     one JSON object: findings (level, id, message), fail, warn
hook    the plugin's UserPromptSubmit (prompt) and Stop (stop) hooks, as
        wiggum.sh runs them: hook input on stdin, hook output on stdout
step    one iteration of any agent loop, called after each iteration: runs
        the check, hashes the tree, applies the rules (configuration as for
        the plugin: .claude/wiggum.json, WIGGUM_*); prints one JSON line;
        exit status 3 when Wiggum breaks the loop
        --start         before the first iteration: open a new loop log and
                        take the baseline (tree and check), no iteration
        --resume        with --start: go on after a Wiggum Break, once
                        something was done about its cause. The new log names
                        the broken loop (run.start: resumed_from, resume); a
                        loop is resumed at most resume_max times
                        (WIGGUM_RESUME_MAX, default 1), then the answer is a
                        break with the guard wiggum:resume_limit and status 3
        --new           start a new loop log with this iteration (the
                        baseline is then the state after it)
        --message TEXT  the agent's last message (for the optional patterns)
        --break GUARD   a rule that is not Wiggum's ends the loop after the
                        iteration recorded last (e.g. a guard of ArcheFlow:
                        `archeflow guards check` on this log). Recorded as
                        Wiggum's own breaks are: event, break record,
                        on_break, closed log; so it can be diagnosed and
                        resumed the same way. --reason TEXT says why.
                        Status 3; ids starting with wiggum: are refused

exit status: 0 verdict or summary printed, 1 the log could not be evaluated
(doctor: a finding fails), 2 usage error, 3 (step) Wiggum breaks the loop";

enum Failure {
    Usage(String),
    Eval(String),
}

fn json_arg(name: &str, v: Option<String>) -> Result<Value, Failure> {
    let v = v.ok_or_else(|| Failure::Usage(format!("{name} needs a value")))?;
    serde_json::from_str(&v).map_err(|e| Failure::Usage(format!("{name}: not JSON: {e}")))
}

fn cmd_eval(mut args: impl Iterator<Item = String>) -> Result<(), Failure> {
    let mut p = eval::Params::default();
    let mut files = Vec::new();
    while let Some(a) = args.next() {
        match a.as_str() {
            "--idle" => p.idle = json_arg("--idle", args.next())?,
            "--same" => p.same = json_arg("--same", args.next())?,
            "--rules" => p.rules = json_arg("--rules", args.next())?,
            "-" => files.push(a),
            s if s.starts_with('-') => return Err(Failure::Usage(format!("unknown option: {s}"))),
            _ => files.push(a),
        }
    }
    if files.is_empty() {
        files.push("-".into());
    }
    let mut text = String::new();
    for f in &files {
        if f == "-" {
            io::stdin()
                .read_to_string(&mut text)
                .map_err(|e| Failure::Eval(format!("stdin: {e}")))?;
        } else {
            text.push_str(
                &std::fs::read_to_string(f).map_err(|e| Failure::Eval(format!("{f}: {e}")))?,
            );
        }
        // Files are read as one stream, as `jq -s` reads several files.
        text.push('\n');
    }
    let events = eval::parse_events(&text).map_err(Failure::Eval)?;
    let verdict = eval::evaluate(&events, &p).map_err(Failure::Eval)?;
    println!("{}", eval::render(&verdict));
    Ok(())
}

fn cmd_replay(mut args: impl Iterator<Item = String>) -> Result<(), Failure> {
    let mut p = eval::Params::default();
    let (mut paths, mut caps, mut all, mut json) = (Vec::new(), vec![3, 5, 8], false, false);
    let mut terse_skip = false;
    while let Some(a) = args.next() {
        match a.as_str() {
            "--idle" => p.idle = json_arg("--idle", args.next())?,
            "--same" => p.same = json_arg("--same", args.next())?,
            "--rules" => p.rules = json_arg("--rules", args.next())?,
            "--caps" => {
                let list = args
                    .next()
                    .ok_or_else(|| Failure::Usage("--caps needs a value".into()))?;
                caps.clear();
                for c in list.split(',').filter(|c| !c.is_empty() && *c != "none") {
                    match c.trim().parse::<i64>() {
                        Ok(k) if k >= 1 => caps.push(k),
                        _ => return Err(Failure::Usage(format!("--caps: not a cap: {c}"))),
                    }
                }
            }
            "--terse-check" => match args.next().as_deref() {
                Some("skip") => terse_skip = true,
                Some("count") => terse_skip = false,
                _ => return Err(Failure::Usage("--terse-check needs skip or count".into())),
            },
            "--all" => all = true,
            "--json" => json = true,
            s if s.starts_with('-') => return Err(Failure::Usage(format!("unknown option: {s}"))),
            _ => paths.push(a),
        }
    }
    if paths.is_empty() {
        paths.push(
            status::Config::load(None)
                .events_dir
                .to_string_lossy()
                .into_owned(),
        );
    }
    let mut loops = Vec::new();
    for path in &paths {
        loops.extend(replay::load(path).map_err(Failure::Eval)?);
    }
    if loops.is_empty() {
        return Err(Failure::Eval(format!(
            "no loop logs in {}",
            paths.join(", ")
        )));
    }
    let outcomes = replay::replay(&loops, &p, terse_skip).map_err(Failure::Eval)?;
    let mut stdout = io::stdout().lock();
    if json {
        let _ = writeln!(
            stdout,
            "{}",
            replay::report_json(&outcomes, &p, terse_skip, &caps)
        );
    } else {
        for l in replay::report_text(&outcomes, &p, terse_skip, &caps, all) {
            let _ = writeln!(stdout, "{l}");
        }
    }
    Ok(())
}

fn cmd_status(mut args: impl Iterator<Item = String>) -> Result<(), Failure> {
    let mut project = None;
    while let Some(a) = args.next() {
        match a.as_str() {
            "--project" => {
                project =
                    Some(PathBuf::from(args.next().ok_or_else(|| {
                        Failure::Usage("--project needs a value".into())
                    })?))
            }
            s => return Err(Failure::Usage(format!("unknown option: {s}"))),
        }
    }
    let cfg = status::Config::load(project);
    let (mut out, mut err) = (Vec::new(), Vec::new());
    status::status(&cfg, &mut out, &mut err);
    let mut stdout = io::stdout().lock();
    for l in out {
        let _ = writeln!(stdout, "{l}");
    }
    for e in err {
        eprintln!("wiggum: {e}");
    }
    // Like wiggum.sh status: a summary that stops early is not a failure.
    Ok(())
}

fn cmd_doctor(mut args: impl Iterator<Item = String>) -> ExitCode {
    let mut opt = doctor::Options {
        project: None,
        run_check: true,
    };
    let (mut strict, mut json) = (false, false);
    while let Some(a) = args.next() {
        match a.as_str() {
            "--project" => match args.next() {
                Some(p) => opt.project = Some(PathBuf::from(p)),
                None => {
                    eprintln!("wiggum: --project needs a value\n\n{USAGE}");
                    return ExitCode::from(2);
                }
            },
            "--no-run" => opt.run_check = false,
            "--strict" => strict = true,
            "--json" => json = true,
            other => {
                eprintln!("wiggum: unknown option: {other}\n\n{USAGE}");
                return ExitCode::from(2);
            }
        }
    }
    let findings = doctor::examine(&opt);
    let mut stdout = io::stdout().lock();
    if json {
        let _ = writeln!(stdout, "{}", doctor::report_json(&findings));
    } else {
        for l in doctor::report_text(&findings) {
            let _ = writeln!(stdout, "{l}");
        }
    }
    ExitCode::from(doctor::status(&findings, strict))
}

fn cmd_step(mut args: impl Iterator<Item = String>) -> ExitCode {
    let (mut message, mut new, mut start, mut resume) = (String::new(), false, false, false);
    let (mut guard, mut reason): (Option<String>, Option<String>) = (None, None);
    let usage = |m: String| {
        eprintln!("wiggum: {m}\n\n{USAGE}");
        ExitCode::from(2)
    };
    while let Some(a) = args.next() {
        match a.as_str() {
            "--new" => new = true,
            "--start" => start = true,
            "--resume" => resume = true,
            "--break" => match args.next() {
                Some(g) => guard = Some(g),
                None => return usage("--break needs the id of the rule".into()),
            },
            "--reason" => match args.next() {
                Some(r) => reason = Some(r),
                None => return usage("--reason needs a value".into()),
            },
            "--message" => match args.next() {
                Some(m) => message = m,
                None => return usage("--message needs a value".into()),
            },
            "--message-file" => match args.next().map(std::fs::read_to_string) {
                Some(Ok(m)) => message = m,
                Some(Err(e)) => return usage(format!("--message-file: {e}")),
                None => return usage("--message-file needs a value".into()),
            },
            other => return usage(format!("unknown option: {other}")),
        }
    }
    if let Some(guard) = guard {
        if new || start || resume || !message.is_empty() {
            return usage("--break takes only --reason".into());
        }
        return ExitCode::from(hook::step_break(&guard, reason.as_deref().unwrap_or("")) as u8);
    }
    if reason.is_some() {
        return usage("--reason needs --break".into());
    }
    if start {
        if new || !message.is_empty() {
            return usage("--start takes no other option".into());
        }
        if resume {
            return ExitCode::from(hook::step_resume() as u8);
        }
        return ExitCode::from(hook::step_start() as u8);
    }
    if resume {
        return usage("--resume needs --start".into());
    }
    ExitCode::from(hook::step(&message, new) as u8)
}

fn main() -> ExitCode {
    let mut args = std::env::args().skip(1);
    let result = match args.next().as_deref() {
        Some("eval") => cmd_eval(args),
        Some("replay") => cmd_replay(args),
        Some("status") => cmd_status(args),
        Some("step") => return cmd_step(args),
        Some("doctor") => return cmd_doctor(args),
        Some("hook") => match args.next().as_deref() {
            Some(w @ ("prompt" | "stop")) => {
                hook::run(w);
                Ok(())
            }
            _ => Err(Failure::Usage("hook needs prompt or stop".into())),
        },
        Some("--version" | "-V") => {
            println!("wiggum {}", env!("CARGO_PKG_VERSION"));
            Ok(())
        }
        Some("--help" | "-h" | "help") => {
            println!("{USAGE}");
            Ok(())
        }
        Some(other) => Err(Failure::Usage(format!("unknown command: {other}"))),
        None => Err(Failure::Usage("no command given".into())),
    };
    match result {
        Ok(()) => ExitCode::SUCCESS,
        Err(Failure::Usage(m)) => {
            eprintln!("wiggum: {m}\n\n{USAGE}");
            ExitCode::from(2)
        }
        Err(Failure::Eval(m)) => {
            eprintln!("wiggum: {m}");
            ExitCode::from(1)
        }
    }
}
