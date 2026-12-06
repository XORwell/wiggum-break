//! `protect`: files the agent must not change (the tests, the check itself).
//!
//! A loop that makes its check pass by editing the tests ends as passed. With
//! `protect` set (git pathspecs, relative to the project), the files they
//! name are hashed before the first iteration and after each one. A change
//! breaks the loop with the guard `wiggum:protected_changed`, also when the
//! check passes: a passing check proves nothing once its tests were edited.
//!
//! In the log: `protect.state` with `files` (path to hash) at the baseline,
//! and with `changed` (the paths that differ from the baseline, added and
//! removed ones included) after each iteration. The rule reads the last of
//! these events; `eval.jq` and `wiggum eval` do not know it, the hooks,
//! `wiggum step` and `wiggum replay` add it to their verdict.

use serde_json::{json, Map, Value};
use std::fs;
use std::path::Path;
use std::process::{Command, Stdio};

pub const GUARD: &str = "wiggum:protected_changed";

/// First 16 hex digits of the SHA-256, as `sha256sum | cut -c1-16`.
fn hash16(bytes: &[u8]) -> String {
    use sha2::{Digest, Sha256};
    Sha256::digest(bytes)
        .iter()
        .take(8)
        .map(|b| format!("{b:02x}"))
        .collect()
}

/// `protect` as the configuration gives it: a non-empty array of non-empty
/// strings without line breaks. Anything else means no protection.
pub fn specs(v: &Value) -> Vec<String> {
    let Some(a) = v.as_array().filter(|a| !a.is_empty()) else {
        return Vec::new();
    };
    let mut out = Vec::new();
    for s in a {
        match s.as_str() {
            Some(s) if !s.is_empty() && !s.contains('\n') => out.push(s.to_string()),
            _ => return Vec::new(),
        }
    }
    out
}

/// The protected files of a project with the hash of their content: every
/// tracked or untracked (not ignored) file the pathspecs name. A tracked file
/// that is gone from the working tree has the hash "absent". None when the
/// project is no git work tree or git cannot read the pathspecs.
pub fn files(dir: &Path, specs: &[String]) -> Option<Map<String, Value>> {
    if specs.is_empty() {
        return None;
    }
    let o = Command::new("git")
        .args([
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
            "--",
        ])
        .args(specs)
        .current_dir(dir)
        .stderr(Stdio::null())
        .output()
        .ok()?;
    if !o.status.success() {
        return None;
    }
    let mut names: Vec<&[u8]> = o
        .stdout
        .split(|b| *b == 0)
        .filter(|f| !f.is_empty())
        .collect();
    names.sort();
    names.dedup();
    let mut out = Map::new();
    for n in names {
        let name = String::from_utf8_lossy(n).into_owned();
        let path = dir.join(&name);
        let hash = match fs::read(&path) {
            Ok(content) if path.is_file() => hash16(&content),
            _ => "absent".to_string(),
        };
        out.insert(name, json!(hash));
    }
    Some(out)
}

/// The paths whose hash differs between two states, or that are in one of
/// them only; sorted.
pub fn changed(base: &Map<String, Value>, now: &Map<String, Value>) -> Vec<String> {
    let mut out: Vec<String> = base
        .keys()
        .chain(now.keys())
        .filter(|k| base.get(*k) != now.get(*k))
        .cloned()
        .collect();
    out.sort();
    out.dedup();
    out
}

/// The baseline of a loop: `files` of its first `protect.state` event that
/// has them.
pub fn baseline(events: &[Value]) -> Option<&Map<String, Value>> {
    events
        .iter()
        .filter(|e| e.get("type").and_then(Value::as_str) == Some("protect.state"))
        .find_map(|e| e.pointer("/data/files").and_then(Value::as_object))
}

/// The break of a changed protected file, read from the last
/// `protect.state` event of the log.
pub fn finding(events: &[Value]) -> Option<Value> {
    let last = events
        .iter()
        .rfind(|e| e.get("type").and_then(Value::as_str) == Some("protect.state"))?;
    let paths: Vec<&str> = last
        .pointer("/data/changed")?
        .as_array()?
        .iter()
        .filter_map(Value::as_str)
        .collect();
    if paths.is_empty() {
        return None;
    }
    let mut message = format!(
        "Protected files were changed: {}",
        paths.iter().take(5).copied().collect::<Vec<_>>().join(", ")
    );
    if paths.len() > 5 {
        message.push_str(&format!(" and {} more", paths.len() - 5));
    }
    Some(json!({"guard": GUARD, "message": message}))
}

/// Put the break of a changed protected file in front of a verdict of the
/// rules: it is the reason named, whatever else fired and whether or not the
/// check passes.
pub fn apply(verdict: &mut Value, events: &[Value]) {
    let Some(f) = finding(events) else { return };
    let Some(v) = verdict.as_object_mut() else {
        return;
    };
    v.insert("break".into(), json!(true));
    v.insert("guard".into(), f["guard"].clone());
    v.insert("message".into(), f["message"].clone());
    match v.get_mut("fired").and_then(Value::as_array_mut) {
        Some(fired) => fired.insert(0, f),
        None => {
            v.insert("fired".into(), json!([f]));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn map(pairs: &[(&str, &str)]) -> Map<String, Value> {
        pairs
            .iter()
            .map(|(k, v)| (k.to_string(), json!(v)))
            .collect()
    }

    fn state(data: Value) -> Value {
        json!({"type": "protect.state", "data": data})
    }

    #[test]
    fn specs_are_all_or_nothing() {
        assert_eq!(
            specs(&json!(["tests/", "check.sh"])),
            ["tests/", "check.sh"]
        );
        assert!(specs(&json!([])).is_empty());
        assert!(specs(&json!(["tests/", ""])).is_empty());
        assert!(specs(&json!(["tests/", 3])).is_empty());
        assert!(specs(&json!(["a\nb"])).is_empty());
        assert!(specs(&json!("tests/")).is_empty());
        assert!(specs(&Value::Null).is_empty());
    }

    #[test]
    fn changed_names_edits_additions_and_removals() {
        let base = map(&[("a", "1"), ("b", "2"), ("c", "3")]);
        assert!(changed(&base, &base).is_empty());
        let now = map(&[("a", "1"), ("b", "9"), ("d", "4")]);
        assert_eq!(changed(&base, &now), ["b", "c", "d"]);
        let gone = map(&[("a", "absent"), ("b", "2"), ("c", "3")]);
        assert_eq!(changed(&base, &gone), ["a"]);
    }

    #[test]
    fn the_last_state_decides() {
        let base = state(json!({"iteration": 0, "files": {"t.py": "1"}}));
        let same = state(json!({"iteration": 1, "changed": []}));
        let edit = state(json!({"iteration": 2, "changed": ["t.py"]}));
        assert!(finding(std::slice::from_ref(&base)).is_none());
        assert!(finding(&[base.clone(), same.clone()]).is_none());
        let f = finding(&[base.clone(), same.clone(), edit.clone()]).unwrap();
        assert_eq!(f["guard"], GUARD);
        assert_eq!(f["message"], "Protected files were changed: t.py");
        // put back: no longer a break
        assert!(finding(&[base, edit, same]).is_none());
    }

    #[test]
    fn a_long_list_is_cut_in_the_message() {
        let paths: Vec<String> = (1..=8).map(|i| format!("t{i}")).collect();
        let f = finding(&[state(json!({"iteration": 1, "changed": paths}))]).unwrap();
        assert_eq!(
            f["message"],
            "Protected files were changed: t1, t2, t3, t4, t5 and 3 more"
        );
    }

    #[test]
    fn apply_overrides_a_verdict_without_a_break() {
        let events = [state(json!({"iteration": 1, "changed": ["t.py"]}))];
        let mut v = json!({"break": false, "guard": null, "message": null,
            "fired": [], "warnings": [], "signals": {"iterations": 1}});
        apply(&mut v, &events);
        assert_eq!(v["break"], true);
        assert_eq!(v["guard"], GUARD);
        assert_eq!(v["fired"].as_array().unwrap().len(), 1);
        // key order as before, so the verdict still reads like eval.jq's
        let keys: Vec<&String> = v.as_object().unwrap().keys().collect();
        assert_eq!(
            keys,
            ["break", "guard", "message", "fired", "warnings", "signals"]
        );
        // in front of a rule that fired too
        let mut v = json!({"break": true, "guard": "wiggum:no_progress", "message": "m",
            "fired": [{"guard": "wiggum:no_progress", "message": "m"}], "warnings": [], "signals": {}});
        apply(&mut v, &events);
        assert_eq!(v["guard"], GUARD);
        assert_eq!(v["fired"][1]["guard"], "wiggum:no_progress");
        // nothing changed: the verdict stays as it is
        let mut v = json!({"break": false, "fired": []});
        apply(&mut v, &[state(json!({"iteration": 1, "changed": []}))]);
        assert_eq!(v, json!({"break": false, "fired": []}));
    }
}
