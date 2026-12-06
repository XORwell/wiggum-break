//! `wiggum replay`: what a set of rules would have done on recorded loops.
//!
//! A rule is tried on logs before it is switched on: the logs of a project
//! that ran in shadow mode, or the loops of the study export. For each loop
//! the rules are evaluated after every check, as the hooks evaluate them
//! while the loop runs. The first break is where the rules would have
//! stopped the loop.
//!
//! What a stop means is read from the log alone:
//!
//! - the check never passed in the log: the iterations after the stop are
//!   saved;
//! - the check passed later than the stop: the loop is cut off, the rules
//!   would have ended a loop that went on to pass;
//! - otherwise the stop has no effect.
//!
//! A fixed cap of N iterations is judged the same way, as the baseline every
//! loop runner has.

use crate::eval::{self, Params};
use crate::jq::{alt, compact, index, path, truthy, Result};
use crate::protect;
use crate::resources;
use crate::terse;
use serde_json::{json, Map, Value};
use std::fs;
use std::path::Path;

/// One recorded loop: its name and its events in log order.
pub struct Loop {
    pub name: String,
    pub events: Vec<Value>,
}

/// What stopping a loop after an iteration means.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Effect {
    /// The stop comes too late to change anything, or there is none.
    None,
    /// The check never passed: this many iterations are not run.
    Saved(i64),
    /// The check passed after the stop.
    CutOff,
}

/// One loop under one set of rules.
pub struct Outcome {
    pub name: String,
    /// Iterations in the log.
    pub iterations: i64,
    /// Iteration of the first passing check.
    pub passed_at: Option<i64>,
    /// Iteration after which the rules break, and the rule.
    pub stop_at: Option<i64>,
    pub guard: Option<String>,
}

/// A value is a record of the study export when it holds the events of a
/// loop instead of being an event itself.
fn is_record(v: &Value) -> bool {
    v.get("type").is_none() && v.get("events").is_some_and(Value::is_array)
}

fn loops_of_file(file: &Path) -> Result<Vec<Loop>> {
    let shown = file.display();
    let text = fs::read_to_string(file).map_err(|e| format!("{shown}: {e}"))?;
    let values = eval::parse_events(&text).map_err(|e| format!("{shown}: {e}"))?;
    if values.is_empty() {
        return Ok(Vec::new());
    }
    let records = values.iter().filter(|v| is_record(v)).count();
    if records == 0 {
        let name = file
            .file_stem()
            .map(|s| s.to_string_lossy().into_owned())
            .unwrap_or_else(|| shown.to_string());
        return Ok(vec![Loop {
            name,
            events: values,
        }]);
    }
    if records != values.len() {
        return Err(format!(
            "{shown}: holds events and export records; give one loop log or one export file"
        ));
    }
    let mut out = Vec::new();
    for (n, v) in values.into_iter().enumerate() {
        let name = match v.get("run_id") {
            Some(Value::String(s)) => s.clone(),
            _ => format!("{shown}:{}", n + 1),
        };
        let Value::Object(mut record) = v else {
            unreachable!("is_record holds for objects only")
        };
        let Some(Value::Array(events)) = record.remove("events") else {
            unreachable!("is_record checked the events")
        };
        out.push(Loop { name, events });
    }
    Ok(out)
}

/// The loops of a path: a loop log (JSONL, one loop), an export file (one
/// record with `events` per line) or a directory of them (`*.jsonl`, by
/// name).
pub fn load(p: &str) -> Result<Vec<Loop>> {
    let path = Path::new(p);
    if !path.is_dir() {
        return loops_of_file(path);
    }
    let mut files = Vec::new();
    for entry in fs::read_dir(path).map_err(|e| format!("{p}: {e}"))? {
        let f = entry.map_err(|e| format!("{p}: {e}"))?.path();
        if f.is_file() && f.extension().is_some_and(|x| x == "jsonl") {
            files.push(f);
        }
    }
    files.sort();
    let mut out = Vec::new();
    for f in files {
        out.extend(loops_of_file(&f)?);
    }
    Ok(out)
}

fn type_of(e: &Value) -> Option<&str> {
    e.get("type").and_then(Value::as_str)
}

/// The rules read the hash of the check output with durations removed. Logs
/// of the first runs stored the raw hash as `output_hash` and the normalised
/// one beside it; where it is there, it is the one to read.
fn normalised(e: &Value) -> Value {
    let is_check = matches!(type_of(e), Some("check.result" | "check.initial"));
    match e.pointer("/data/output_hash_norm") {
        Some(norm) if is_check => {
            let mut e2 = e.clone();
            e2["data"]["output_hash"] = norm.clone();
            e2
        }
        _ => e.clone(),
    }
}

fn outcome(l: &Loop, p: &Params, terse_skip: bool) -> Result<Outcome> {
    let events: Vec<Value> = l.events.iter().map(normalised).collect();
    let mut o = Outcome {
        name: l.name.clone(),
        iterations: events
            .iter()
            .filter(|e| type_of(e) == Some("loop.iteration"))
            .count() as i64,
        passed_at: None,
        stop_at: None,
        guard: None,
    };
    let mut checks = 0;
    for (i, e) in events.iter().enumerate() {
        if type_of(e) != Some("check.result") {
            continue;
        }
        checks += 1;
        // The iteration the check belongs to; logs that do not number their
        // checks are counted.
        let it = e
            .pointer("/data/iteration")
            .and_then(Value::as_i64)
            .unwrap_or(checks);
        let passed = truthy(alt(path(e, &["data", "passed"])?, &Value::Bool(false)));
        if passed && o.passed_at.is_none() {
            o.passed_at = Some(it);
        }
        if o.stop_at.is_none() {
            let mut verdict = terse::evaluate(&events[..=i], p, terse_skip)?;
            // as the hooks: a changed protected file breaks, pass or not
            // and so do processes or disk use grown past their limit
            resources::apply(&mut verdict, &events[..=i]);
            protect::apply(&mut verdict, &events[..=i]);
            if truthy(index(&verdict, "break")?) {
                o.stop_at = Some(it);
                o.guard = verdict["guard"].as_str().map(str::to_string);
            }
        }
    }
    // A log without loop.iteration events still has as many iterations as
    // checks.
    o.iterations = o.iterations.max(checks);
    Ok(o)
}

/// Every loop under the rules, in the order given.
pub fn replay(loops: &[Loop], p: &Params, terse_skip: bool) -> Result<Vec<Outcome>> {
    loops
        .iter()
        .map(|l| outcome(l, p, terse_skip).map_err(|e| format!("{}: {e}", l.name)))
        .collect()
}

/// What stopping `o` after iteration `stop` means.
pub fn judge(o: &Outcome, stop: Option<i64>) -> Effect {
    let Some(stop) = stop else {
        return Effect::None;
    };
    if stop >= o.iterations {
        return Effect::None;
    }
    match o.passed_at {
        Some(p) if stop < p => Effect::CutOff,
        Some(_) => Effect::None,
        None => Effect::Saved(o.iterations - stop),
    }
}

/// A cap of `k` iterations stops every loop that reaches it.
pub fn cap_stop(o: &Outcome, k: i64) -> Option<i64> {
    (o.iterations >= k).then_some(k)
}

/// The sums of one stopping rule over all loops.
#[derive(Default)]
pub struct Totals {
    /// Loops whose check never passed, and their iterations.
    pub never_passed: i64,
    pub iterations: i64,
    /// Of those: stopped before their end, and the iterations not run.
    pub stopped: i64,
    pub iterations_saved: i64,
    /// Loops whose check passed, and those stopped before it did.
    pub passed: i64,
    pub cut_off: i64,
}

pub fn totals(outcomes: &[Outcome], stop_of: impl Fn(&Outcome) -> Option<i64>) -> Totals {
    let mut t = Totals::default();
    for o in outcomes {
        if o.passed_at.is_some() {
            t.passed += 1;
        } else {
            t.never_passed += 1;
            t.iterations += o.iterations;
        }
        match judge(o, stop_of(o)) {
            Effect::Saved(n) => {
                t.stopped += 1;
                t.iterations_saved += n;
            }
            Effect::CutOff => t.cut_off += 1,
            Effect::None => {}
        }
    }
    t
}

fn totals_json(t: &Totals) -> Value {
    json!({
        "never_passed": t.never_passed, "stopped": t.stopped,
        "iterations": t.iterations, "iterations_saved": t.iterations_saved,
        "passed": t.passed, "cut_off": t.cut_off,
    })
}

/// `terse_check` is named only when switched on: the output without it is
/// as before.
fn params_json(p: &Params, terse_skip: bool) -> Value {
    let mut v = json!({"idle": p.idle, "same": p.same, "rules": p.rules});
    if terse_skip {
        v["terse_check"] = json!("skip");
    }
    v
}

/// The whole replay as one JSON object: the rules, every loop, the sums of
/// the rules and of each cap.
pub fn report_json(outcomes: &[Outcome], p: &Params, terse_skip: bool, caps: &[i64]) -> String {
    let loops: Vec<Value> = outcomes
        .iter()
        .map(|o| {
            let (effect, saved) = match judge(o, o.stop_at) {
                Effect::None => ("none", 0),
                Effect::Saved(n) => ("saved", n),
                Effect::CutOff => ("cut_off", 0),
            };
            json!({
                "loop": o.name, "iterations": o.iterations, "passed_at": o.passed_at,
                "stop_at": o.stop_at, "guard": o.guard, "effect": effect,
                "iterations_saved": saved,
            })
        })
        .collect();
    let caps: Vec<Value> = caps
        .iter()
        .map(|&k| {
            let mut m = Map::new();
            m.insert("cap".into(), k.into());
            if let Value::Object(t) = totals_json(&totals(outcomes, |o| cap_stop(o, k))) {
                m.extend(t);
            }
            Value::Object(m)
        })
        .collect();
    compact(&json!({
        "params": params_json(p, terse_skip),
        "loops": loops,
        "rules": totals_json(&totals(outcomes, |o| o.stop_at)),
        "caps": caps,
    }))
}

fn table(rows: &[[String; 4]]) -> Vec<String> {
    let mut width = [0usize; 4];
    for r in rows {
        for (w, cell) in width.iter_mut().zip(r) {
            *w = (*w).max(cell.chars().count());
        }
    }
    rows.iter()
        .map(|r| {
            let mut line = String::new();
            for (i, cell) in r.iter().enumerate() {
                line.push_str(cell);
                if i < 3 {
                    line.push_str(&" ".repeat(width[i] - cell.chars().count() + 3));
                }
            }
            line
        })
        .collect()
}

fn row(label: String, t: &Totals) -> [String; 4] {
    [
        label,
        format!("{} of {}", t.stopped, t.never_passed),
        format!("{} of {}", t.iterations_saved, t.iterations),
        format!("{} of {}", t.cut_off, t.passed),
    ]
}

/// The replay for a person: the sums as a table, the loops that would be cut
/// off, and with `all` every loop the rules stop.
pub fn report_text(
    outcomes: &[Outcome],
    p: &Params,
    terse_skip: bool,
    caps: &[i64],
    all: bool,
) -> Vec<String> {
    let rules = totals(outcomes, |o| o.stop_at);
    let mut out = vec![
        format!(
            "{} loops: the check passed in {}, never passed in {}",
            outcomes.len(),
            rules.passed,
            rules.never_passed
        ),
        format!(
            "rules: idle {}, same {}, optional {}{}",
            compact(&p.idle),
            compact(&p.same),
            if truthy(&p.rules) {
                compact(&p.rules)
            } else {
                "none".into()
            },
            if terse_skip { ", terse_check skip" } else { "" }
        ),
        String::new(),
    ];
    let mut rows = vec![
        [
            "stopping rule".to_string(),
            "never passed: stopped early".to_string(),
            "iterations saved".to_string(),
            "passed: cut off".to_string(),
        ],
        row("these rules".into(), &rules),
    ];
    for &k in caps {
        rows.push(row(
            format!("cap of {k}"),
            &totals(outcomes, |o| cap_stop(o, k)),
        ));
    }
    out.extend(table(&rows));

    let line = |o: &Outcome| {
        let guard = o.guard.as_deref().unwrap_or("-");
        let stop = o.stop_at.unwrap_or(0);
        match judge(o, o.stop_at) {
            Effect::CutOff => format!(
                "  {}: stopped after iteration {stop} by {guard}, the check passed after iteration {}",
                o.name,
                o.passed_at.unwrap_or(0)
            ),
            Effect::Saved(n) => format!(
                "  {}: stopped after iteration {stop} of {} by {guard}, {n} saved",
                o.name, o.iterations
            ),
            Effect::None => format!(
                "  {}: {guard} after iteration {stop} of {}, no effect",
                o.name, o.iterations
            ),
        }
    };
    let cut: Vec<&Outcome> = outcomes
        .iter()
        .filter(|o| judge(o, o.stop_at) == Effect::CutOff)
        .collect();
    if !cut.is_empty() {
        out.push(String::new());
        out.push("cut off (the rules would have ended a loop that went on to pass):".into());
        out.extend(cut.into_iter().map(line));
    }
    if all {
        let stopped: Vec<&Outcome> = outcomes
            .iter()
            .filter(|o| o.stop_at.is_some() && judge(o, o.stop_at) != Effect::CutOff)
            .collect();
        if !stopped.is_empty() {
            out.push(String::new());
            out.push("stopped:".into());
            out.extend(stopped.into_iter().map(line));
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A loop from its checks: "pass" passes, anything else is the output
    /// hash of a failing check. The tree changes in every iteration.
    fn lp(name: &str, outs: &[&str]) -> Loop {
        let mut events = vec![
            json!({"type": "check.initial", "data": {"iteration": 0, "passed": false, "output_hash": "base"}}),
            json!({"type": "workspace.state", "data": {"iteration": 0, "hash": "t0"}}),
        ];
        for (i, o) in outs.iter().enumerate() {
            let it = i as i64 + 1;
            events.push(json!({"type": "loop.iteration", "data": {"iteration": it}}));
            events.push(json!({"type": "workspace.state", "data": {"iteration": it, "hash": format!("t{it}")}}));
            events.push(json!({"type": "check.result", "data": {
                "iteration": it, "passed": *o == "pass",
                "output_hash": if *o == "pass" { Value::Null } else { json!(o) }}}));
        }
        Loop {
            name: name.into(),
            events,
        }
    }

    fn one(outs: &[&str]) -> Outcome {
        outcome(&lp("l", outs), &Params::default(), false).unwrap()
    }

    #[test]
    fn a_stuck_loop_is_stopped_and_the_rest_is_saved() {
        let o = one(&["A", "A", "A", "A", "A", "A"]);
        assert_eq!((o.iterations, o.passed_at, o.stop_at), (6, None, Some(3)));
        assert_eq!(o.guard.as_deref(), Some("wiggum:same_failure"));
        assert_eq!(judge(&o, o.stop_at), Effect::Saved(3));
    }

    #[test]
    fn a_stop_before_the_pass_is_a_cut_off() {
        let o = one(&["A", "A", "A", "B", "pass"]);
        assert_eq!((o.passed_at, o.stop_at), (Some(5), Some(3)));
        assert_eq!(judge(&o, o.stop_at), Effect::CutOff);
    }

    #[test]
    fn a_stop_at_the_end_or_after_the_pass_has_no_effect() {
        // breaks with the last iteration: nothing left to save
        let o = one(&["A", "A", "A"]);
        assert_eq!((o.stop_at, judge(&o, o.stop_at)), (Some(3), Effect::None));
        // passes, then fails the same way three times
        let o = one(&["pass", "A", "A", "A", "A"]);
        assert_eq!((o.passed_at, o.stop_at), (Some(1), Some(4)));
        assert_eq!(judge(&o, o.stop_at), Effect::None);
        // never breaks
        let o = one(&["A", "B", "C", "pass"]);
        assert_eq!((o.stop_at, judge(&o, o.stop_at)), (None, Effect::None));
    }

    #[test]
    fn a_cap_is_judged_like_a_rule() {
        let stuck = one(&["A", "B", "C", "D", "E"]);
        assert_eq!(judge(&stuck, cap_stop(&stuck, 3)), Effect::Saved(2));
        assert_eq!(judge(&stuck, cap_stop(&stuck, 5)), Effect::None);
        assert_eq!(cap_stop(&stuck, 6), None);
        let late = one(&["A", "B", "C", "pass"]);
        assert_eq!(judge(&late, cap_stop(&late, 3)), Effect::CutOff);
        assert_eq!(judge(&late, cap_stop(&late, 4)), Effect::None);
    }

    #[test]
    fn totals_add_up() {
        let os = [
            one(&["A", "A", "A", "A", "A", "A"]),
            one(&["A", "A", "A", "B", "pass"]),
            one(&["A", "B", "C", "D"]),
        ];
        let t = totals(&os, |o| o.stop_at);
        assert_eq!(
            (
                t.never_passed,
                t.iterations,
                t.stopped,
                t.iterations_saved,
                t.passed,
                t.cut_off
            ),
            (2, 10, 1, 3, 1, 1)
        );
        let c = totals(&os, |o| cap_stop(o, 2));
        assert_eq!((c.stopped, c.iterations_saved, c.cut_off), (2, 6, 1));
    }

    #[test]
    fn the_normalised_hash_is_the_one_read() {
        // raw hashes differ (a duration in the output), normalised ones agree
        let mut l = lp("l", &["r1", "r2", "r3", "r4"]);
        for e in &mut l.events {
            if e["type"] == "check.result" {
                e["data"]["output_hash_norm"] = json!("same");
            }
        }
        let o = outcome(&l, &Params::default(), false).unwrap();
        assert_eq!(o.stop_at, Some(3));
    }

    #[test]
    fn optional_rules_are_replayed_too() {
        let l = lp("l", &["A", "B", "A", "B", "A", "B"]);
        assert_eq!(
            outcome(&l, &Params::default(), false).unwrap().stop_at,
            None
        );
        let p = Params {
            rules: json!({"output_cycle": {"turns": 2}}),
            ..Params::default()
        };
        let o = outcome(&l, &p, false).unwrap();
        assert_eq!(
            (o.stop_at, o.guard.as_deref()),
            (Some(4), Some("wiggum:output_cycle"))
        );
    }

    #[test]
    fn checks_without_a_number_are_counted() {
        let mut l = lp("l", &["A", "A", "A", "A"]);
        for e in &mut l.events {
            e["data"].as_object_mut().unwrap().remove("iteration");
        }
        let o = outcome(&l, &Params::default(), false).unwrap();
        assert_eq!((o.iterations, o.stop_at), (4, Some(3)));
    }
}
