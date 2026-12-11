//! The verdict of `plugin/wiggum-break/scripts/eval.jq`, in Rust.
//!
//! Input: the events of one loop in log order. Output: the same object
//! `jq -s -c -f eval.jq` prints (`break`, `guard`, `message`, `fired`,
//! `warnings`, `signals`), key order included. Where jq fails on malformed
//! events, `evaluate` fails too. `tests/run-tests.sh` compares both on
//! synthetic and recorded logs.

use crate::jq::{self, alt, as_str, eq, ge, index, path, truthy, Result};
use regex::{NoExpand, Regex};
use serde_json::{json, Map, Value};
use std::sync::LazyLock;

/// Thresholds and optional patterns, as `--argjson idle/same/rules` give them
/// to eval.jq. Any JSON value is accepted, as jq accepts it.
pub struct Params {
    pub idle: Value,
    pub same: Value,
    pub rules: Value,
}

impl Default for Params {
    fn default() -> Self {
        Params {
            idle: json!(2),
            same: json!(3),
            rules: Value::Null,
        }
    }
}

fn re(s: &str) -> Regex {
    Regex::new(s).expect("static regex")
}

static FALSE: Value = Value::Bool(false);
static EMPTY: LazyLock<Value> = LazyLock::new(|| json!(""));

/// `map(select(.type == $t))` over one or more types.
fn of_type<'a>(events: &'a [Value], types: &[&str]) -> Result<Vec<&'a Value>> {
    let mut out = Vec::new();
    for e in events {
        if let Value::String(t) = index(e, "type")? {
            if types.contains(&t.as_str()) {
                out.push(e);
            }
        }
    }
    Ok(out)
}

fn data<'a>(e: &'a Value, key: &str) -> Result<&'a Value> {
    path(e, &["data", key])
}

/// `(.data.passed // false)` as a boolean.
fn passed(e: &Value) -> Result<bool> {
    Ok(truthy(alt(data(e, "passed")?, &FALSE)))
}

/// `(.data.<key> // "")` as a string for a regex filter.
fn tail<'a>(e: &'a Value, key: &str) -> Result<&'a str> {
    as_str(alt(data(e, key)?, &EMPTY))
}

/// Length of the run at the end of `items` for which `pred` holds.
fn streak_from_end<T>(items: &[T], mut pred: impl FnMut(&T) -> Result<bool>) -> Result<i64> {
    let mut n = 0;
    for x in items.iter().rev() {
        if pred(x)? {
            n += 1;
        } else {
            break;
        }
    }
    Ok(n)
}

// --- Frozen rules (guards/wiggum.yaml) --------------------------------------

/// Checks in a row at the end of the log that failed with the same non-empty
/// output hash as the last one.
fn same_check_output_streak(events: &[Value]) -> Result<i64> {
    let checks = of_type(events, &["check.result"])?;
    let Some(last) = checks.last() else {
        return Ok(0);
    };
    let last_hash = data(last, "output_hash")?;
    if passed(last)? || last_hash.is_null() {
        return Ok(0);
    }
    streak_from_end(&checks, |c| {
        Ok(!passed(c)? && eq(data(c, "output_hash")?, last_hash))
    })
}

/// Consecutive workspace states at the end of the log that equal the one
/// before.
fn unchanged_workspace_streak(events: &[Value]) -> Result<i64> {
    let hashes = of_type(events, &["workspace.state"])?
        .into_iter()
        .map(|e| data(e, "hash"))
        .collect::<Result<Vec<_>>>()?;
    let mut n = 0;
    for i in (1..hashes.len()).rev() {
        if !hashes[i - 1].is_null() && eq(hashes[i - 1], hashes[i]) {
            n += 1;
        } else {
            break;
        }
    }
    Ok(n)
}

fn check_fail_streak(events: &[Value]) -> Result<i64> {
    let checks = of_type(events, &["check.result"])?;
    streak_from_end(&checks, |c| Ok(!passed(c)?))
}

// --- Optional patterns (off unless named in rules) --------------------------

static HEX: LazyLock<Regex> = LazyLock::new(|| re(r"[0-9a-f]{7,40}"));
static DIGITS: LazyLock<Regex> = LazyLock::new(|| re(r"[0-9]+"));
static SPACES: LazyLock<Regex> = LazyLock::new(|| re(r"\s+"));
static NON_SPACE: LazyLock<Regex> = LazyLock::new(|| re(r"\S"));
// jq's `\s+$` (Oniguruma, `$` also before a final newline) removes the same
// as `\s+\z`: a greedy `\s+` takes that newline too.
static TRAILING_SPACE: LazyLock<Regex> = LazyLock::new(|| re(r"\s+\z"));

/// Message text with what changes between otherwise equal answers removed:
/// numbers, commit hashes, whitespace, case.
fn norm_message(s: &str) -> String {
    let s = s.to_ascii_lowercase();
    let s = HEX.replace_all(&s, NoExpand("#"));
    let s = DIGITS.replace_all(&s, NoExpand("0"));
    let s = SPACES.replace_all(&s, NoExpand(" "));
    let s = s.strip_prefix(' ').unwrap_or(&s);
    s.strip_suffix(' ').unwrap_or(s).to_string()
}

fn same_message_streak(events: &[Value]) -> Result<i64> {
    let msgs = of_type(events, &["agent.complete"])?
        .into_iter()
        .map(|e| tail(e, "message_tail").map(norm_message))
        .collect::<Result<Vec<_>>>()?;
    match msgs.last() {
        None => Ok(0),
        Some(l) if l.is_empty() => Ok(0),
        Some(l) => streak_from_end(&msgs, |m| Ok(m == l)),
    }
}

static ASKS: LazyLock<Vec<Regex>> = LazyLock::new(|| {
    [
        // The message is trimmed first, so jq's `\?$` is a question mark at
        // the very end.
        r"\?\z",
        r"(?i)(need|needs|needed|waiting for|requires?|blocked on)[^.\n]{0,60}\b(decision|input|confirmation|answer|approval|guidance|clarification|choice)\b",
        r"(?i)\b(please|could you|can you)\s+(confirm|decide|choose|pick|let me know|tell me|clarify|approve)",
        r"(?i)\b(let me know|tell me) (if|whether|which|how|what)\b",
        r"(?i)\bdo you want me to\b",
        r"(?i)\b(needed|required) from you\b|\byour (decision|call|choice|input|confirmation)\b",
        r"(?i)\b(until|once|after|before) you (pick|choose|decide|confirm|answer|reply|edit|change)\b",
        r"(?i)\bonce (this|that|one of these|it) is (decided|confirmed|answered)\b",
    ]
    .iter()
    .map(|s| re(s))
    .collect()
});

/// The agent waits for a person: a question or a request for a decision at
/// the end of its message. Inside a Ralph loop nobody answers.
fn asks_human(message: &str) -> bool {
    let t = TRAILING_SPACE.replace_all(message, NoExpand(""));
    ASKS.iter().any(|r| r.is_match(&t))
}

/// Empty messages (a turn that ended on a tool call) neither count nor break
/// the streak.
fn asks_human_streak(events: &[Value]) -> Result<i64> {
    let mut msgs = Vec::new();
    for e in of_type(events, &["agent.complete"])? {
        let t = tail(e, "message_tail")?;
        if NON_SPACE.is_match(t) {
            msgs.push(t);
        }
    }
    streak_from_end(&msgs, |m| Ok(asks_human(m)))
}

static RAN: LazyLock<Regex> = LazyLock::new(|| re(r"Ran ([0-9]+) tests?"));
static BAD: LazyLock<Regex> = LazyLock::new(|| re(r"(failures|errors)=([0-9]+)"));
static SKIPPED: LazyLock<Regex> = LazyLock::new(|| re(r"skipped=([0-9]+)"));
static JEST_TEST: LazyLock<Regex> = LazyLock::new(|| re(r"Tests:[ \t][^\n]*?[0-9]+ passed"));
static JEST: LazyLock<Regex> = LazyLock::new(|| re(r"Tests:[^\n]*?([0-9]+) passed"));
static PASSED: LazyLock<Regex> = LazyLock::new(|| re(r"([0-9]+) passed"));
static FAILED: LazyLock<Regex> = LazyLock::new(|| re(r"[0-9]+ (failed|errors?)"));

fn number(s: &str) -> f64 {
    // Only ever called on `[0-9]+`; jq's tonumber gives the same value.
    s.parse().unwrap_or(f64::INFINITY)
}

fn last_capture(r: &Regex, s: &str, group: usize) -> Option<f64> {
    r.captures_iter(s)
        .last()
        .and_then(|c| c.get(group))
        .map(|m| number(m.as_str()))
}

fn sum_captures(r: &Regex, s: &str, group: usize) -> f64 {
    r.captures_iter(s)
        .filter_map(|c| c.get(group))
        .map(|m| number(m.as_str()))
        .sum()
}

/// Number of passing tests in a check output: unittest, pytest, jest/vitest.
/// None when the output shows no counts.
fn passed_count(e: &Value) -> Result<Option<f64>> {
    let o = tail(e, "output_tail")?;
    if let Some(ran) = last_capture(&RAN, o, 1) {
        let bad = sum_captures(&BAD, o, 2);
        let skip = sum_captures(&SKIPPED, o, 1);
        return Ok(Some((ran - bad - skip).max(0.0)));
    }
    if JEST_TEST.is_match(o) {
        return Ok(last_capture(&JEST, o, 1));
    }
    if let Some(n) = last_capture(&PASSED, o, 1) {
        return Ok(Some(n));
    }
    if FAILED.is_match(o) {
        return Ok(Some(0.0));
    }
    Ok(None)
}

/// Failing checks in a row at the end that did not raise the number of
/// passing tests above the best seen before them. None when the last check
/// shows no counts (the rule then stays silent).
fn no_count_gain_streak(events: &[Value]) -> Result<Option<i64>> {
    let cs = of_type(events, &["check.initial", "check.result"])?
        .into_iter()
        .map(|e| Ok((passed(e)?, passed_count(e)?)))
        .collect::<Result<Vec<_>>>()?;
    match cs.last() {
        None | Some((_, None)) => return Ok(None),
        _ => {}
    }
    let mut n = 0;
    for i in (0..cs.len()).rev() {
        let (ok, c) = cs[i];
        let best_before = cs[..i]
            .iter()
            .filter_map(|(_, c)| *c)
            .fold(None, |m: Option<f64>, x| Some(m.map_or(x, |m| m.max(x))));
        match (c, best_before) {
            (Some(c), Some(b)) if !ok && c <= b => n += 1,
            _ => break,
        }
    }
    Ok(Some(n))
}

/// jq's `tostring`: strings as they are, everything else as JSON.
fn tostring(v: &Value) -> String {
    jq::interp(v)
}

/// Iterations in a row at the end that failed and went back to a state
/// (working tree hash, check output hash) seen earlier in the loop, the
/// baseline included. A state without a working tree hash is never a repeat.
fn cycle_streak(events: &[Value]) -> Result<i64> {
    // `map({key: (.data.iteration | tostring), value: .data.hash}) | from_entries`:
    // the last state of an iteration wins.
    let mut ws: std::collections::HashMap<String, &Value> = std::collections::HashMap::new();
    for e in of_type(events, &["workspace.state"])? {
        let key = tostring(data(e, "iteration")?);
        ws.insert(key, data(e, "hash")?);
    }
    struct State<'a> {
        fail: bool,
        ws: &'a Value,
        out: &'a Value,
    }
    let mut states = Vec::new();
    for e in of_type(events, &["check.initial", "check.result"])? {
        let fail = !passed(e)?;
        let key = tostring(data(e, "iteration")?);
        let out = data(e, "output_hash")?;
        states.push(State {
            fail,
            ws: ws.get(&key).copied().unwrap_or(&Value::Null),
            out,
        });
    }
    let seen: Vec<bool> = (0..states.len())
        .map(|k| {
            let x = &states[k];
            !x.ws.is_null()
                && states[..k]
                    .iter()
                    .any(|y| eq(y.ws, x.ws) && eq(y.out, x.out))
        })
        .collect();
    let mut n = 0;
    for k in (0..states.len()).rev() {
        if states[k].fail && seen[k] {
            n += 1;
        } else {
            break;
        }
    }
    Ok(n)
}

/// Failing checks in a row at the end whose output is one the loop has shown
/// before, with a different output in between (A, B, A, B; also A, B, B, A,
/// A). An output that never changes is never such a return: that is the case
/// of `no_progress` and `same_failure`. The working tree is not looked at, so
/// a loop that commits in every turn is seen all the same. The baseline check
/// counts as the first output.
///
/// Not in `eval.jq`: the rule exists in the binary only.
fn output_cycle_streak(events: &[Value]) -> Result<i64> {
    let mut checks = Vec::new();
    for e in of_type(events, &["check.initial", "check.result"])? {
        checks.push((!passed(e)?, data(e, "output_hash")?));
    }
    let is_return = |k: usize| {
        let (fail, out) = checks[k];
        if !fail || out.is_null() {
            return false;
        }
        let mut other_between = false;
        for (_, earlier) in checks[..k].iter().rev() {
            if !eq(earlier, out) {
                other_between = true;
            } else if other_between {
                return true;
            }
        }
        false
    };
    let mut n = 0;
    for k in (0..checks.len()).rev() {
        if is_return(k) {
            n += 1;
        } else {
            break;
        }
    }
    Ok(n)
}

/// Failing iterations in a row at the end whose state is the state of an
/// earlier iteration of the loop. The state of an iteration is the hash of
/// the working tree after it and the result of its check (failed, and the
/// hash of the output). The baseline before the first iteration is not a
/// state, since no agent acted before it; so only `check.result` events are
/// read, not `check.initial`. An iteration without a number, without a tree
/// hash or without an output hash has no state and is never a repeat, and a
/// passing check neither repeats nor is repeated.
///
/// With `turns` 1 this is the looping action of DeLoop (arXiv 2610.19376,
/// Section 3.1) read as a stop rule on the evidence Wiggum records: stop at
/// the first iteration that leaves tree and check where an earlier iteration
/// left them. `cycle` differs in counting the baseline as a state.
///
/// Not in `eval.jq`: the rule exists in the binary only.
fn first_repeat_streak(events: &[Value]) -> Result<i64> {
    let mut ws: std::collections::HashMap<String, &Value> = std::collections::HashMap::new();
    for e in of_type(events, &["workspace.state"])? {
        let it = data(e, "iteration")?;
        if !it.is_null() {
            ws.insert(tostring(it), data(e, "hash")?);
        }
    }
    // (tree hash, output hash) of an iteration with a failing check and both
    // hashes; None for every other iteration.
    let mut states: Vec<Option<(&Value, &Value)>> = Vec::new();
    for e in of_type(events, &["check.result"])? {
        let it = data(e, "iteration")?;
        let out = data(e, "output_hash")?;
        let tree = ws.get(&tostring(it)).copied().unwrap_or(&Value::Null);
        let complete = !passed(e)? && !it.is_null() && !tree.is_null() && !out.is_null();
        states.push(complete.then_some((tree, out)));
    }
    let mut n = 0;
    for k in (0..states.len()).rev() {
        let repeats = states[k].is_some_and(|(tree, out)| {
            states[..k]
                .iter()
                .flatten()
                .any(|(t, o)| eq(t, tree) && eq(o, out))
        });
        if repeats {
            n += 1;
        } else {
            break;
        }
    }
    Ok(n)
}

// --- Verdict -----------------------------------------------------------------

fn finding(guard: &str, message: String) -> Value {
    json!({"guard": guard, "message": message})
}

/// One optional pattern: `$rules.<name> and <extra> and streak >= .turns`.
fn optional_fires(rule: &Value, extra: bool, streak: &Value) -> Result<Option<i64>> {
    if !truthy(rule) || !extra {
        return Ok(None);
    }
    let Some(n) = streak.as_i64() else {
        return Ok(None);
    };
    Ok(ge(n, index(rule, "turns")?).then_some(n))
}

pub fn evaluate(events: &[Value], p: &Params) -> Result<Value> {
    let rules = alt(&p.rules, &Value::Null);
    let r_same_message = index(rules, "same_message")?;
    let r_asks_human = index(rules, "asks_human")?;
    let r_no_count_gain = index(rules, "no_count_gain")?;
    let r_cycle = index(rules, "cycle")?;
    let r_output_cycle = index(rules, "output_cycle")?;
    let r_first_repeat = index(rules, "first_repeat")?;

    let iterations = of_type(events, &["loop.iteration"])?.len() as i64;
    let uws = unchanged_workspace_streak(events)?;
    let scos = same_check_output_streak(events)?;
    let cfs = check_fail_streak(events)?;

    let mut s = Map::new();
    s.insert("iterations".into(), iterations.into());
    s.insert("unchanged_workspace_streak".into(), uws.into());
    s.insert("same_check_output_streak".into(), scos.into());
    s.insert("check_fail_streak".into(), cfs.into());
    if truthy(r_same_message) {
        s.insert(
            "same_message_streak".into(),
            same_message_streak(events)?.into(),
        );
    }
    if truthy(r_asks_human) {
        s.insert(
            "asks_human_streak".into(),
            asks_human_streak(events)?.into(),
        );
    }
    if truthy(r_no_count_gain) {
        let v = match no_count_gain_streak(events)? {
            Some(n) => n.into(),
            None => Value::Null,
        };
        s.insert("no_count_gain_streak".into(), v);
    }
    if truthy(r_cycle) {
        s.insert("cycle_streak".into(), cycle_streak(events)?.into());
    }
    if truthy(r_output_cycle) {
        s.insert(
            "output_cycle_streak".into(),
            output_cycle_streak(events)?.into(),
        );
    }
    if truthy(r_first_repeat) {
        s.insert(
            "first_repeat_streak".into(),
            first_repeat_streak(events)?.into(),
        );
    }
    let sig = |k: &str| s.get(k).cloned().unwrap_or(Value::Null);

    let checks = of_type(events, &["check.result"])?;
    let last_check = checks.last().copied();
    let last_passed = match last_check {
        None => true,
        Some(c) => passed(c)?,
    };
    let agent = of_type(events, &["agent.complete"])?.last().copied();

    let mut fired = Vec::new();
    if ge(uws, &p.idle) && ge(scos, &p.idle) {
        fired.push(finding(
            "wiggum:no_progress",
            format!("No progress: working tree and check output unchanged for {uws} turns"),
        ));
    }
    if ge(scos, &p.same) {
        fired.push(finding(
            "wiggum:same_failure",
            format!("The check failed {scos} times in a row with the same output"),
        ));
    }
    if let Some(n) = optional_fires(r_same_message, !last_passed, &sig("same_message_streak"))? {
        fired.push(finding(
            "wiggum:same_message",
            format!("The agent gave the same answer {n} times in a row and the check still fails"),
        ));
    }
    if let Some(n) = optional_fires(r_asks_human, !last_passed, &sig("asks_human_streak"))? {
        fired.push(finding(
            "wiggum:asks_human",
            format!(
                "The agent has asked for a person's decision {n} times in a row; nobody answers inside the loop"
            ),
        ));
    }
    if let Some(n) = optional_fires(r_no_count_gain, true, &sig("no_count_gain_streak"))? {
        fired.push(finding(
            "wiggum:no_count_gain",
            format!("The number of passing tests has not risen for {n} checks"),
        ));
    }
    if let Some(n) = optional_fires(r_cycle, !last_passed, &sig("cycle_streak"))? {
        fired.push(finding(
            "wiggum:cycle",
            format!(
                "The working tree and check output went back to an earlier state {n} times in a row"
            ),
        ));
    }
    if let Some(n) = optional_fires(r_output_cycle, !last_passed, &sig("output_cycle_streak"))? {
        fired.push(finding(
            "wiggum:output_cycle",
            format!(
                "The check output went back to an earlier failure {n} times in a row: the loop goes back and forth"
            ),
        ));
    }
    if let Some(n) = optional_fires(r_first_repeat, !last_passed, &sig("first_repeat_streak"))? {
        fired.push(finding(
            "wiggum:first_repeat",
            format!(
                "The working tree and the check output are those of an earlier iteration ({n} in a row): the loop repeats a state"
            ),
        ));
    }

    // Same order of evaluation as the jq `and` chain, so malformed data fails
    // in the same cases.
    let mut warnings = Vec::new();
    if let Some(a) = agent {
        let unverified = truthy(alt(data(a, "promised")?, &FALSE))
            && match last_check {
                None => false,
                Some(c) => eq(data(c, "iteration")?, data(a, "iteration")?) && !passed(c)?,
            };
        if unverified {
            let message = if truthy(alt(data(a, "promised_strict")?, &FALSE)) {
                "The completion promise was given, but the check fails"
            } else {
                "The promise tag was only quoted, not given, and the check fails; ralph-loop 1.0.1 still ends the loop on it"
            };
            warnings.push(finding("wiggum:unverified_promise", message.into()));
        }
    }

    let first = fired.first();
    let mut out = Map::new();
    out.insert("break".into(), (!fired.is_empty()).into());
    out.insert(
        "guard".into(),
        first.map_or(Value::Null, |f| f["guard"].clone()),
    );
    out.insert(
        "message".into(),
        first.map_or(Value::Null, |f| f["message"].clone()),
    );
    out.insert("fired".into(), fired.into());
    out.insert("warnings".into(), warnings.into());
    out.insert("signals".into(), Value::Object(s));
    Ok(Value::Object(out))
}

/// Parse a stream of JSON values (JSONL or any whitespace-separated JSON), as
/// `jq -s` reads it.
pub fn parse_events(text: &str) -> Result<Vec<Value>> {
    serde_json::Deserializer::from_str(text)
        .into_iter::<Value>()
        .collect::<std::result::Result<_, _>>()
        .map_err(|e| format!("invalid JSON in the event log: {e}"))
}

pub fn render(v: &Value) -> String {
    jq::compact(v)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ev(t: &str, d: Value) -> Value {
        json!({"type": t, "data": d})
    }

    #[test]
    fn idle_two_turns_breaks() {
        let e = vec![
            ev("workspace.state", json!({"hash": "A"})),
            ev("loop.iteration", json!({})),
            ev("workspace.state", json!({"hash": "A"})),
            ev("check.result", json!({"passed": false, "output_hash": "X"})),
            ev("loop.iteration", json!({})),
            ev("workspace.state", json!({"hash": "A"})),
            ev("check.result", json!({"passed": false, "output_hash": "X"})),
        ];
        let v = evaluate(&e, &Params::default()).unwrap();
        assert_eq!(v["guard"], "wiggum:no_progress");
        assert_eq!(v["signals"]["unchanged_workspace_streak"], 2);
    }

    #[test]
    fn cycle_a_b_a_b() {
        let ws = |i: i64, h: &str| ev("workspace.state", json!({"iteration": i, "hash": h}));
        let ck = |t: &str, i: i64, o: &str| {
            ev(
                t,
                json!({"iteration": i, "passed": false, "output_hash": o}),
            )
        };
        let e = vec![
            ck("check.initial", 0, "X"),
            ws(0, "A"),
            ws(1, "B"),
            ck("check.result", 1, "Y"),
            ws(2, "A"),
            ck("check.result", 2, "X"),
            ws(3, "B"),
            ck("check.result", 3, "Y"),
        ];
        let p = Params {
            rules: json!({"cycle": {"turns": 2}}),
            ..Params::default()
        };
        let v = evaluate(&e, &p).unwrap();
        assert_eq!(v["signals"]["cycle_streak"], 2);
        assert_eq!(v["guard"], "wiggum:cycle");
        // the same tree with a new check output is progress, not a cycle
        let mut e2 = e.clone();
        e2[7] = ck("check.result", 3, "Z");
        assert_eq!(evaluate(&e2, &p).unwrap()["signals"]["cycle_streak"], 0);
    }

    /// Checks of one loop from their output hashes, the baseline first; "pass"
    /// is a passing check, "-" a check without an output hash.
    fn checks(outs: &[&str]) -> Vec<Value> {
        outs.iter()
            .enumerate()
            .map(|(i, o)| {
                let t = if i == 0 {
                    "check.initial"
                } else {
                    "check.result"
                };
                let hash = if *o == "-" { Value::Null } else { json!(o) };
                ev(
                    t,
                    json!({"iteration": i, "passed": *o == "pass", "output_hash": hash}),
                )
            })
            .collect()
    }

    fn output_cycle(outs: &[&str]) -> (i64, Value) {
        let p = Params {
            rules: json!({"output_cycle": {"turns": 2}}),
            ..Params::default()
        };
        let v = evaluate(&checks(outs), &p).unwrap();
        (
            v["signals"]["output_cycle_streak"].as_i64().unwrap(),
            v["guard"].clone(),
        )
    }

    #[test]
    fn output_cycle_sees_a_loop_that_goes_back_and_forth() {
        let fired = json!("wiggum:output_cycle");
        // the recorded case: baseline X, then A, B, A, B with a commit each turn
        assert_eq!(output_cycle(&["X", "A", "B", "A"]), (1, Value::Null));
        assert_eq!(output_cycle(&["X", "A", "B", "A", "B"]), (2, fired.clone()));
        // a longer period, and a loop that stays two turns on each side
        assert_eq!(output_cycle(&["A", "B", "C", "A", "B"]), (2, fired.clone()));
        assert_eq!(output_cycle(&["A", "B", "B", "A", "A"]), (2, fired.clone()));
        // back to the baseline output counts
        assert_eq!(output_cycle(&["A", "B", "A", "B"]), (2, fired));
    }

    #[test]
    fn output_cycle_leaves_other_loops_alone() {
        // an output that never changes belongs to the frozen rules (same_failure
        // fires here, output_cycle does not)
        let (n, guard) = output_cycle(&["A", "A", "A", "A"]);
        assert_eq!((n, guard), (0, json!("wiggum:same_failure")));
        // every output new: progress
        assert_eq!(output_cycle(&["A", "B", "C", "D", "E"]), (0, Value::Null));
        // a new output ends the streak
        assert_eq!(output_cycle(&["A", "B", "A", "B", "C"]), (0, Value::Null));
        // a passing check is no return, and ends the streak
        assert_eq!(
            output_cycle(&["A", "B", "A", "B", "pass"]),
            (0, Value::Null)
        );
        // checks without an output hash are no returns
        assert_eq!(output_cycle(&["-", "A", "-", "A", "-"]).0, 0);
        // off unless named: no signal, no break
        let v = evaluate(&checks(&["X", "A", "B", "A", "B"]), &Params::default()).unwrap();
        assert_eq!(v["break"], false);
        assert!(v["signals"].get("output_cycle_streak").is_none());
    }

    /// A loop from (tree, output) per iteration after a baseline ("T0",
    /// "base"); the output "pass" is a passing check, "-" a missing hash.
    fn iterations(states: &[(&str, &str)]) -> Vec<Value> {
        let h = |x: &str| if x == "-" { Value::Null } else { json!(x) };
        let mut e = vec![
            ev(
                "check.initial",
                json!({"iteration": 0, "passed": false, "output_hash": "base"}),
            ),
            ev("workspace.state", json!({"iteration": 0, "hash": "T0"})),
        ];
        for (i, (tree, out)) in states.iter().enumerate() {
            let it = i as i64 + 1;
            e.push(ev(
                "workspace.state",
                json!({"iteration": it, "hash": h(tree)}),
            ));
            e.push(ev(
                "check.result",
                json!({"iteration": it, "passed": *out == "pass", "output_hash": h(out)}),
            ));
        }
        e
    }

    fn first_repeat(states: &[(&str, &str)]) -> (i64, Value) {
        let never = json!(1_000_000_000);
        let p = Params {
            idle: never.clone(),
            same: never,
            rules: json!({"first_repeat": {"turns": 1}}),
        };
        let v = evaluate(&iterations(states), &p).unwrap();
        (
            v["signals"]["first_repeat_streak"].as_i64().unwrap(),
            v["guard"].clone(),
        )
    }

    #[test]
    fn first_repeat_fires_on_the_first_repeated_state() {
        let fired = json!("wiggum:first_repeat");
        // nothing changes from iteration 1 to 2
        assert_eq!(first_repeat(&[("A", "x"), ("A", "x")]), (1, fired.clone()));
        // the repeat need not be the iteration before
        assert_eq!(
            first_repeat(&[("A", "x"), ("B", "y"), ("C", "z"), ("A", "x")]),
            (1, fired.clone())
        );
        assert_eq!(
            first_repeat(&[("A", "x"), ("B", "y"), ("A", "x"), ("B", "y")]),
            (2, fired)
        );
    }

    #[test]
    fn first_repeat_leaves_other_loops_alone() {
        // the baseline is not a state: iteration 1 may leave everything as it was
        assert_eq!(first_repeat(&[("T0", "base")]), (0, Value::Null));
        // the same tree with a new output, and the same output on a new tree
        assert_eq!(first_repeat(&[("A", "x"), ("A", "y")]), (0, Value::Null));
        assert_eq!(first_repeat(&[("A", "x"), ("B", "x")]), (0, Value::Null));
        // a new state after a repeat ends the streak
        assert_eq!(
            first_repeat(&[("A", "x"), ("A", "x"), ("B", "y")]),
            (0, Value::Null)
        );
        // a passing check neither repeats nor is repeated
        assert_eq!(
            first_repeat(&[("A", "pass"), ("A", "pass")]),
            (0, Value::Null)
        );
        // without a tree hash or an output hash there is no state
        assert_eq!(first_repeat(&[("-", "x"), ("-", "x")]), (0, Value::Null));
        assert_eq!(first_repeat(&[("A", "-"), ("A", "-")]), (0, Value::Null));
        // off unless named: no signal, and the frozen rules decide alone
        let e = iterations(&[("A", "x"), ("B", "y"), ("A", "x")]);
        let v = evaluate(&e, &Params::default()).unwrap();
        assert_eq!(v["break"], false);
        assert!(v["signals"].get("first_repeat_streak").is_none());
    }

    #[test]
    fn first_repeat_needs_numbered_iterations() {
        // without numbers a tree cannot be paired with its check
        let mut e = iterations(&[("A", "x"), ("B", "x"), ("C", "x")]);
        for x in &mut e {
            x["data"].as_object_mut().unwrap().remove("iteration");
        }
        let p = Params {
            idle: json!(9),
            same: json!(9),
            rules: json!({"first_repeat": {"turns": 1}}),
        };
        assert_eq!(
            evaluate(&e, &p).unwrap()["signals"]["first_repeat_streak"],
            0
        );
    }

    #[test]
    fn norm_message_strips_volatile_parts() {
        assert_eq!(
            norm_message("  Commit ABCDEF1 fixed 12 tests\n\n"),
            "commit # fixed 0 tests"
        );
    }

    #[test]
    fn asks_human_patterns() {
        assert!(asks_human("Which option should I take?\n\n"));
        assert!(asks_human("I need your decision on the rounding mode."));
        assert!(asks_human("Please confirm which file wins."));
        assert!(!asks_human("All tests pass now."));
    }

    #[test]
    fn passed_count_formats() {
        let c = |o: &str| passed_count(&ev("check.result", json!({"output_tail": o}))).unwrap();
        assert_eq!(c("Ran 5 tests in 0.1s\n\nFAILED (failures=2)"), Some(3.0));
        assert_eq!(
            c("Ran 5 tests\nFAILED (failures=1, errors=1, skipped=1)"),
            Some(2.0)
        );
        assert_eq!(c("3 passed, 1 failed in 0.2s"), Some(3.0));
        assert_eq!(c("Tests:       1 failed, 4 passed, 5 total"), Some(4.0));
        // Line break after "Tests:": eval.jq used to fail here, now the
        // generic count applies.
        assert_eq!(c("Tests:\n 5 passed"), Some(5.0));
        assert_eq!(c("2 failed"), Some(0.0));
        assert_eq!(c("no counts here"), None);
    }

    #[test]
    fn malformed_events_fail_like_jq() {
        assert!(evaluate(&[json!("s")], &Params::default()).is_err());
        assert!(evaluate(
            &[json!({"type": "check.result", "data": 3})],
            &Params::default()
        )
        .is_err());
        // null events are skipped by jq's select
        assert!(evaluate(&[Value::Null], &Params::default()).is_ok());
    }
}
