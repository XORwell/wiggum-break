//! `terse_check`: what to do with a check that does not say how far the
//! task is.
//!
//! `wiggum:same_failure` reads an unchanged failing output as "nothing
//! moves". A check that prints one word ("FAILED") prints the same word
//! while the task advances, and the rule cuts the loop off. With
//! `terse_check` set to `skip`, `same_failure` does not count such an
//! output; `wiggum:no_progress`, which also needs an unchanged working tree,
//! and the optional patterns stay as they are. Anything but `skip` means
//! `count`, the frozen behaviour.
//!
//! Terse: the output, without the white space around it, is one line without
//! a digit. An empty output is not terse: its hash is null, and the rules do
//! not count it at all. `eval.jq` and `wiggum eval` do not know the option;
//! the hooks, `wiggum step` and `wiggum replay` apply it to their verdict.

use crate::eval::{self, Params};
use crate::jq::Result;
use serde_json::{json, Value};

pub const SAME_FAILURE: &str = "wiggum:same_failure";

/// A threshold no streak reaches: `same_failure` switched off.
const NEVER: i64 = 1_000_000_000;

/// `terse_check` as the configuration gives it.
pub fn skip(setting: &str) -> bool {
    setting == "skip"
}

/// One line without a digit, white space around it ignored.
pub fn is_terse(output: &str) -> bool {
    let t = output.trim_matches(|c: char| c.is_ascii_whitespace());
    !t.is_empty() && !t.contains('\n') && !t.bytes().any(|b| b.is_ascii_digit())
}

/// Is the output of the last check of the log terse? Read from
/// `output_tail`; a log that did not record it gives false.
pub fn last_check_is_terse(events: &[Value]) -> bool {
    events
        .iter()
        .rfind(|e| e.get("type").and_then(Value::as_str) == Some("check.result"))
        .and_then(|e| e.pointer("/data/output_tail"))
        .and_then(Value::as_str)
        .is_some_and(is_terse)
}

/// The verdict of the rules; with `skip`, without `same_failure` when the
/// check output it fired on is terse.
pub fn evaluate(events: &[Value], p: &Params, skip: bool) -> Result<Value> {
    let verdict = eval::evaluate(events, p)?;
    let fired_same = verdict
        .get("fired")
        .and_then(Value::as_array)
        .is_some_and(|f| {
            f.iter()
                .any(|x| x.get("guard").and_then(Value::as_str) == Some(SAME_FAILURE))
        });
    if !(skip && fired_same && last_check_is_terse(events)) {
        return Ok(verdict);
    }
    let without = Params {
        idle: p.idle.clone(),
        same: json!(NEVER),
        rules: p.rules.clone(),
    };
    eval::evaluate(events, &without)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn check(i: i64, tail: &str) -> Vec<Value> {
        vec![
            json!({"type": "workspace.state", "data": {"iteration": i, "hash": format!("tree{i}")}}),
            json!({"type": "check.result", "data": {
                "iteration": i, "passed": false, "output_hash": "aaaa", "output_tail": tail}}),
        ]
    }

    fn log(tail: &str, n: i64) -> Vec<Value> {
        (1..=n).flat_map(|i| check(i, tail)).collect()
    }

    #[test]
    fn one_line_without_a_digit_is_terse() {
        assert!(is_terse("FAILED"));
        assert!(is_terse("  INCOMPLETE\n"));
        assert!(is_terse("tests failed, see above"));
        assert!(!is_terse(""));
        assert!(!is_terse(" \n"));
        assert!(!is_terse("FAILED (failures=3)"));
        assert!(!is_terse("FAILED\nsomething else"));
    }

    #[test]
    fn skip_drops_same_failure_on_a_terse_output() {
        let events = log("FAILED", 3);
        let p = Params::default();
        let frozen = evaluate(&events, &p, false).unwrap();
        assert_eq!(frozen["break"], json!(true));
        assert_eq!(frozen["guard"], json!(SAME_FAILURE));
        let skipped = evaluate(&events, &p, true).unwrap();
        assert_eq!(skipped["break"], json!(false));
    }

    #[test]
    fn skip_keeps_same_failure_on_an_output_that_says_something() {
        let events = log("Ran 4 tests\nFAILED (failures=4)", 3);
        let v = evaluate(&events, &Params::default(), true).unwrap();
        assert_eq!(v["guard"], json!(SAME_FAILURE));
    }

    #[test]
    fn skip_keeps_no_progress_on_a_terse_output() {
        // the tree does not change either: no_progress fires at its threshold
        let mut events = log("FAILED", 1);
        for i in 2..=3 {
            events.push(
                json!({"type": "workspace.state", "data": {"iteration": i, "hash": "tree1"}}),
            );
            events.push(json!({"type": "check.result", "data": {
                "iteration": i, "passed": false, "output_hash": "aaaa", "output_tail": "FAILED"}}));
        }
        let v = evaluate(&events, &Params::default(), true).unwrap();
        assert_eq!(v["break"], json!(true));
        assert_eq!(v["guard"], json!("wiggum:no_progress"));
    }

    #[test]
    fn a_log_without_the_output_is_left_to_the_frozen_rules() {
        let events = log("", 3);
        let v = evaluate(&events, &Params::default(), true).unwrap();
        assert_eq!(v["guard"], json!(SAME_FAILURE));
    }
}
