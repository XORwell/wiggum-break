//! The parts of jq's value semantics that `eval.jq` relies on.
//!
//! The Rust verdict must equal the jq verdict on every input, including the
//! inputs on which jq fails (the hook then skips the iteration). These helpers
//! reproduce jq 1.7 for the operations the script uses: truthiness and `//`,
//! `==`, `>=` across types, `.key` on non-objects and string interpolation.

use serde_json::Value;
use std::cmp::Ordering;

/// Error with the text jq would print, so failures are recognisable.
pub type Result<T> = std::result::Result<T, String>;

/// jq truthiness: everything except `null` and `false`.
pub fn truthy(v: &Value) -> bool {
    !matches!(v, Value::Null | Value::Bool(false))
}

/// `a // b` for a single value.
pub fn alt<'a>(a: &'a Value, b: &'a Value) -> &'a Value {
    if truthy(a) {
        a
    } else {
        b
    }
}

static NULL: Value = Value::Null;

fn type_name(v: &Value) -> &'static str {
    match v {
        Value::Null => "null",
        Value::Bool(_) => "boolean",
        Value::Number(_) => "number",
        Value::String(_) => "string",
        Value::Array(_) => "array",
        Value::Object(_) => "object",
    }
}

/// `.key`: null on null and on a missing key, an error on non-objects.
pub fn index<'a>(v: &'a Value, key: &str) -> Result<&'a Value> {
    match v {
        Value::Null => Ok(&NULL),
        Value::Object(m) => Ok(m.get(key).unwrap_or(&NULL)),
        other => Err(format!(
            "Cannot index {} with string \"{}\"",
            type_name(other),
            key
        )),
    }
}

/// `.a.b`
pub fn path<'a>(v: &'a Value, keys: &[&str]) -> Result<&'a Value> {
    let mut cur = v;
    for k in keys {
        cur = index(cur, k)?;
    }
    Ok(cur)
}

/// A string for a regex filter (`test`, `gsub`, `match`), which jq refuses
/// on anything else.
pub fn as_str(v: &Value) -> Result<&str> {
    match v {
        Value::String(s) => Ok(s),
        other => Err(format!(
            "{} ({}) cannot be matched, as it is not a string",
            type_name(other),
            compact(other)
        )),
    }
}

fn rank(v: &Value) -> u8 {
    match v {
        Value::Null => 0,
        Value::Bool(false) => 1,
        Value::Bool(true) => 2,
        Value::Number(_) => 3,
        Value::String(_) => 4,
        Value::Array(_) => 5,
        Value::Object(_) => 6,
    }
}

fn num(v: &Value) -> f64 {
    v.as_f64().unwrap_or(f64::NAN)
}

/// jq's total order on values.
pub fn cmp(a: &Value, b: &Value) -> Ordering {
    let (ra, rb) = (rank(a), rank(b));
    if ra != rb {
        return ra.cmp(&rb);
    }
    match (a, b) {
        (Value::Number(_), Value::Number(_)) => {
            num(a).partial_cmp(&num(b)).unwrap_or(Ordering::Equal)
        }
        (Value::String(x), Value::String(y)) => x.cmp(y),
        (Value::Array(x), Value::Array(y)) => {
            for (p, q) in x.iter().zip(y) {
                let o = cmp(p, q);
                if o != Ordering::Equal {
                    return o;
                }
            }
            x.len().cmp(&y.len())
        }
        (Value::Object(x), Value::Object(y)) => {
            // jq compares the sorted key sets first, then the values key by key.
            let mut kx: Vec<&String> = x.keys().collect();
            let mut ky: Vec<&String> = y.keys().collect();
            kx.sort();
            ky.sort();
            let o = kx.cmp(&ky);
            if o != Ordering::Equal {
                return o;
            }
            for k in kx {
                let o = cmp(&x[k.as_str()], &y[k.as_str()]);
                if o != Ordering::Equal {
                    return o;
                }
            }
            Ordering::Equal
        }
        _ => Ordering::Equal,
    }
}

/// `a == b` (numbers compare by value: `1 == 1.0`).
pub fn eq(a: &Value, b: &Value) -> bool {
    cmp(a, b) == Ordering::Equal
}

/// `n >= v` for a streak count against a threshold of any JSON type.
pub fn ge(n: i64, v: &Value) -> bool {
    cmp(&Value::from(n), v) != Ordering::Less
}

/// Compact JSON as jq -c prints it.
pub fn compact(v: &Value) -> String {
    serde_json::to_string(v).unwrap_or_default()
}

/// `"\(v)"`: strings as they are, everything else as compact JSON.
pub fn interp(v: &Value) -> String {
    match v {
        Value::String(s) => s.clone(),
        other => compact(other),
    }
}

/// `jq -r` output of one value: strings raw, everything else as jq prints it
/// (pretty, two spaces).
pub fn raw(v: &Value) -> String {
    match v {
        Value::String(s) => s.clone(),
        Value::Array(a) if a.is_empty() => "[]".into(),
        Value::Object(o) if o.is_empty() => "{}".into(),
        other => serde_json::to_string_pretty(other).unwrap_or_default(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn truthiness_and_alt() {
        assert!(!truthy(&json!(null)));
        assert!(!truthy(&json!(false)));
        assert!(truthy(&json!(0)));
        assert!(truthy(&json!("")));
        assert_eq!(alt(&json!(false), &json!("x")), &json!("x"));
        assert_eq!(alt(&json!(0), &json!("x")), &json!(0));
    }

    #[test]
    fn ge_follows_jq_type_order() {
        // jq: 3 >= null, 3 >= true are true; 3 >= "a", 3 >= [1] are false
        assert!(ge(3, &json!(null)));
        assert!(ge(3, &json!(true)));
        assert!(!ge(3, &json!("a")));
        assert!(!ge(3, &json!([1])));
        assert!(ge(3, &json!(2.5)));
        assert!(ge(3, &json!(3)));
        assert!(!ge(2, &json!(3)));
    }

    #[test]
    fn eq_numbers_by_value() {
        assert!(eq(&json!(1), &json!(1.0)));
        assert!(!eq(&json!("1"), &json!(1)));
        assert!(eq(&json!(null), &json!(null)));
        assert!(eq(&json!({"a": [1, 2]}), &json!({"a": [1.0, 2]})));
    }

    #[test]
    fn index_errors_like_jq() {
        assert_eq!(index(&json!(null), "a").unwrap(), &json!(null));
        assert_eq!(index(&json!({"a": 1}), "b").unwrap(), &json!(null));
        assert_eq!(
            index(&json!("s"), "type").unwrap_err(),
            "Cannot index string with string \"type\""
        );
    }

    #[test]
    fn interp_and_raw() {
        assert_eq!(interp(&json!("x")), "x");
        assert_eq!(interp(&json!(3)), "3");
        assert_eq!(interp(&json!(null)), "null");
        assert_eq!(raw(&json!({"a": 1})), "{\n  \"a\": 1\n}");
        assert_eq!(raw(&json!(2)), "2");
    }
}
