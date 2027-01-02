//! Zero-dependency RFC 8259 JSON parser and serializer for `samurai-core`.
//!
//! Designed to stay 100% pure Rust `std` (zero external crates) while cleanly handling
//! `ai.json` v2 personality profiles, live balance overlays (`LiveRuleset`), and match
//! snapshot interchange with full Unicode escape & surrogate pair support.

use std::fmt;

const MAX_DEPTH: usize = 128;

/// Dynamic JSON value tree.
#[derive(Debug, Clone, PartialEq)]
pub enum Json {
    Null,
    Bool(bool),
    Num(f64),
    Str(String),
    Arr(Vec<Json>),
    Obj(Vec<(String, Json)>),
}

/// Parses a JSON document from a UTF-8 string slice.
pub fn parse(input: &str) -> Result<Json, String> {
    Json::parse(input)
}

impl Json {
    /// Parses a JSON document from a UTF-8 string slice.
    pub fn parse(input: &str) -> Result<Json, String> {
        let mut p = Parser::new(input);
        let value = p.parse_value(0)?;
        p.skip_ws();
        if !p.is_eof() {
            return Err(format!("trailing characters at byte {}", p.pos));
        }
        Ok(value)
    }

    /// Convenience constructor for a JSON object.
    pub fn object<K: Into<String>>(pairs: Vec<(K, Json)>) -> Json {
        Json::Obj(pairs.into_iter().map(|(k, v)| (k.into(), v)).collect())
    }

    /// Convenience constructor for a JSON array.
    pub fn array(items: Vec<Json>) -> Json {
        Json::Arr(items)
    }

    /// Serializes this value into a compact valid RFC 8259 JSON string.
    pub fn to_json_string(&self) -> String {
        let mut out = String::new();
        self.write_json(&mut out);
        out
    }

    fn write_json(&self, out: &mut String) {
        match self {
            Json::Null => out.push_str("null"),
            Json::Bool(true) => out.push_str("true"),
            Json::Bool(false) => out.push_str("false"),
            Json::Num(n) => {
                if !n.is_finite() {
                    out.push_str("null");
                } else if *n == 0.0 {
                    out.push('0');
                } else if n.fract() == 0.0 && n.abs() < 9_007_199_254_740_992.0 {
                    out.push_str(&(*n as i64).to_string());
                } else {
                    out.push_str(&n.to_string());
                }
            }
            Json::Str(s) => write_escaped_str(s, out),
            Json::Arr(items) => {
                out.push('[');
                for (i, item) in items.iter().enumerate() {
                    if i > 0 {
                        out.push(',');
                    }
                    item.write_json(out);
                }
                out.push(']');
            }
            Json::Obj(pairs) => {
                out.push('{');
                for (i, (k, v)) in pairs.iter().enumerate() {
                    if i > 0 {
                        out.push(',');
                    }
                    write_escaped_str(k, out);
                    out.push(':');
                    v.write_json(out);
                }
                out.push('}');
            }
        }
    }

    #[inline]
    pub fn is_null(&self) -> bool {
        matches!(self, Json::Null)
    }

    /// Looks up a field on a `Json::Obj` (last matching key wins if duplicates exist, matching standard JSON).
    pub fn get(&self, key: &str) -> Option<&Json> {
        match self {
            Json::Obj(pairs) => pairs.iter().rev().find(|(k, _)| k == key).map(|(_, v)| v),
            _ => None,
        }
    }

    /// Mutably looks up a field on a `Json::Obj`.
    pub fn get_mut(&mut self, key: &str) -> Option<&mut Json> {
        match self {
            Json::Obj(pairs) => pairs
                .iter_mut()
                .rev()
                .find(|(k, _)| k == key)
                .map(|(_, v)| v),
            _ => None,
        }
    }

    /// Looks up an element by index on a `Json::Arr`.
    pub fn get_index(&self, idx: usize) -> Option<&Json> {
        match self {
            Json::Arr(items) => items.get(idx),
            _ => None,
        }
    }

    /// Traverses a sequence of nested object keys.
    pub fn get_path(&self, path: &[&str]) -> Option<&Json> {
        let mut cur = self;
        for &key in path {
            cur = cur.get(key)?;
        }
        Some(cur)
    }

    #[inline]
    pub fn as_f64(&self) -> Option<f64> {
        match self {
            Json::Num(n) if n.is_finite() => Some(*n),
            _ => None,
        }
    }

    #[inline]
    pub fn as_i64(&self) -> Option<i64> {
        let n = self.as_f64()?;
        if n >= (i64::MIN as f64) && n <= (i64::MAX as f64) {
            Some(n.trunc() as i64)
        } else {
            None
        }
    }

    #[inline]
    pub fn as_u32(&self) -> Option<u32> {
        let n = self.as_f64()?;
        if n >= 0.0 && n <= (u32::MAX as f64) {
            Some(n.trunc() as u32)
        } else {
            None
        }
    }

    #[inline]
    pub fn as_u16(&self) -> Option<u16> {
        let n = self.as_f64()?;
        if n >= 0.0 && n <= (u16::MAX as f64) {
            Some(n.trunc() as u16)
        } else {
            None
        }
    }

    #[inline]
    pub fn as_usize(&self) -> Option<usize> {
        let n = self.as_f64()?;
        if n >= 0.0 && n <= (usize::MAX as f64) {
            Some(n.trunc() as usize)
        } else {
            None
        }
    }

    #[inline]
    pub fn as_i8(&self) -> Option<i8> {
        let n = self.as_f64()?;
        if n >= (i8::MIN as f64) && n <= (i8::MAX as f64) {
            Some(n.trunc() as i8)
        } else {
            None
        }
    }

    #[inline]
    pub fn as_bool(&self) -> Option<bool> {
        match self {
            Json::Bool(b) => Some(*b),
            _ => None,
        }
    }

    #[inline]
    pub fn as_str(&self) -> Option<&str> {
        match self {
            Json::Str(s) => Some(s.as_str()),
            _ => None,
        }
    }

    #[inline]
    pub fn as_arr(&self) -> Option<&[Json]> {
        match self {
            Json::Arr(v) => Some(v.as_slice()),
            _ => None,
        }
    }

    #[inline]
    pub fn as_obj(&self) -> Option<&[(String, Json)]> {
        match self {
            Json::Obj(v) => Some(v.as_slice()),
            _ => None,
        }
    }
}

impl fmt::Display for Json {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.to_json_string())
    }
}

fn write_escaped_str(s: &str, out: &mut String) {
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\u{08}' => out.push_str("\\b"),
            '\u{0C}' => out.push_str("\\f"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => {
                let code = c as u32;
                out.push_str(&format!("\\u{code:04x}"));
            }
            c => out.push(c),
        }
    }
    out.push('"');
}

struct Parser<'a> {
    src: &'a str,
    bytes: &'a [u8],
    pos: usize,
}

impl<'a> Parser<'a> {
    fn new(src: &'a str) -> Self {
        Self {
            src,
            bytes: src.as_bytes(),
            pos: 0,
        }
    }

    #[inline]
    fn is_eof(&self) -> bool {
        self.pos >= self.bytes.len()
    }

    #[inline]
    fn peek(&self) -> Option<u8> {
        self.bytes.get(self.pos).copied()
    }

    fn skip_ws(&mut self) {
        while let Some(b) = self.peek() {
            if matches!(b, b' ' | b'\t' | b'\r' | b'\n') {
                self.pos += 1;
            } else {
                break;
            }
        }
    }

    fn parse_value(&mut self, depth: usize) -> Result<Json, String> {
        if depth > MAX_DEPTH {
            return Err(format!("nesting depth exceeded {MAX_DEPTH} at byte {}", self.pos));
        }
        self.skip_ws();
        let b = self
            .peek()
            .ok_or_else(|| format!("unexpected end of input at byte {}", self.pos))?;
        match b {
            b'n' => self.parse_literal(b"null", Json::Null),
            b't' => self.parse_literal(b"true", Json::Bool(true)),
            b'f' => self.parse_literal(b"false", Json::Bool(false)),
            b'"' => self.parse_string().map(Json::Str),
            b'[' => self.parse_array(depth + 1),
            b'{' => self.parse_object(depth + 1),
            b'-' | b'0'..=b'9' => self.parse_number(),
            other => Err(format!(
                "unexpected byte 0x{other:02x} at byte {}",
                self.pos
            )),
        }
    }

    fn parse_literal(&mut self, expected: &[u8], val: Json) -> Result<Json, String> {
        if self.bytes[self.pos..].starts_with(expected) {
            self.pos += expected.len();
            Ok(val)
        } else {
            Err(format!("invalid literal at byte {}", self.pos))
        }
    }

    fn parse_string(&mut self) -> Result<String, String> {
        if self.peek() != Some(b'"') {
            return Err(format!("expected '\"' at byte {}", self.pos));
        }
        self.pos += 1;
        let mut out = String::new();
        let mut chunk_start = self.pos;

        while self.pos < self.bytes.len() {
            let b = self.bytes[self.pos];
            if b == b'"' {
                out.push_str(&self.src[chunk_start..self.pos]);
                self.pos += 1;
                return Ok(out);
            }
            if b == b'\\' {
                out.push_str(&self.src[chunk_start..self.pos]);
                self.pos += 1;
                let esc = self
                    .peek()
                    .ok_or_else(|| format!("unterminated escape at byte {}", self.pos))?;
                self.pos += 1;
                match esc {
                    b'"' => out.push('"'),
                    b'\\' => out.push('\\'),
                    b'/' => out.push('/'),
                    b'b' => out.push('\u{08}'),
                    b'f' => out.push('\u{0C}'),
                    b'n' => out.push('\n'),
                    b'r' => out.push('\r'),
                    b't' => out.push('\t'),
                    b'u' => {
                        let code = self.parse_hex4()?;
                        if (0xD800..=0xDBFF).contains(&code) {
                            if !self.bytes[self.pos..].starts_with(b"\\u") {
                                return Err(format!(
                                    "missing low surrogate after \\u{code:04x} at byte {}",
                                    self.pos
                                ));
                            }
                            self.pos += 2;
                            let low = self.parse_hex4()?;
                            if !(0xDC00..=0xDFFF).contains(&low) {
                                return Err(format!(
                                    "invalid low surrogate \\u{low:04x} at byte {}",
                                    self.pos
                                ));
                            }
                            let cp = 0x10000
                                + (((code as u32 - 0xD800) << 10) | (low as u32 - 0xDC00));
                            let ch = char::from_u32(cp)
                                .ok_or_else(|| format!("invalid unicode scalar 0x{cp:x}"))?;
                            out.push(ch);
                        } else if (0xDC00..=0xDFFF).contains(&code) {
                            return Err(format!(
                                "unpaired low surrogate \\u{code:04x} at byte {}",
                                self.pos
                            ));
                        } else {
                            let ch = char::from_u32(code as u32)
                                .ok_or_else(|| format!("invalid unicode scalar 0x{code:x}"))?;
                            out.push(ch);
                        }
                    }
                    other => {
                        return Err(format!(
                            "invalid escape '\\{}' at byte {}",
                            other as char, self.pos
                        ));
                    }
                }
                chunk_start = self.pos;
            } else if b < 0x20 {
                return Err(format!(
                    "unescaped control character 0x{b:02x} in string at byte {}",
                    self.pos
                ));
            } else {
                self.pos += 1;
            }
        }
        Err("unterminated string".to_string())
    }

    fn parse_hex4(&mut self) -> Result<u16, String> {
        if self.pos + 4 > self.bytes.len() {
            return Err(format!("truncated \\u escape at byte {}", self.pos));
        }
        let hex = &self.src[self.pos..self.pos + 4];
        self.pos += 4;
        u16::from_str_radix(hex, 16)
            .map_err(|_| format!("invalid hex escape '\\u{hex}' at byte {}", self.pos - 4))
    }

    fn parse_number(&mut self) -> Result<Json, String> {
        let start = self.pos;
        if self.peek() == Some(b'-') {
            self.pos += 1;
        }
        match self.peek() {
            Some(b'0') => {
                self.pos += 1;
                if matches!(self.peek(), Some(b'0'..=b'9')) {
                    return Err(format!("leading zero in number at byte {start}"));
                }
            }
            Some(b'1'..=b'9') => {
                self.pos += 1;
                while matches!(self.peek(), Some(b'0'..=b'9')) {
                    self.pos += 1;
                }
            }
            _ => return Err(format!("invalid number at byte {start}")),
        }

        if self.peek() == Some(b'.') {
            self.pos += 1;
            if !matches!(self.peek(), Some(b'0'..=b'9')) {
                return Err(format!("missing fractional digits at byte {}", self.pos));
            }
            while matches!(self.peek(), Some(b'0'..=b'9')) {
                self.pos += 1;
            }
        }

        if matches!(self.peek(), Some(b'e' | b'E')) {
            self.pos += 1;
            if matches!(self.peek(), Some(b'+' | b'-')) {
                self.pos += 1;
            }
            if !matches!(self.peek(), Some(b'0'..=b'9')) {
                return Err(format!("missing exponent digits at byte {}", self.pos));
            }
            while matches!(self.peek(), Some(b'0'..=b'9')) {
                self.pos += 1;
            }
        }

        let slice = &self.src[start..self.pos];
        let num: f64 = slice
            .parse()
            .map_err(|_| format!("failed to parse number '{slice}' at byte {start}"))?;
        if !num.is_finite() {
            return Err(format!("non-finite number '{slice}' at byte {start}"));
        }
        Ok(Json::Num(num))
    }

    fn parse_array(&mut self, depth: usize) -> Result<Json, String> {
        self.pos += 1; // '['
        let mut items = Vec::new();
        self.skip_ws();
        if self.peek() == Some(b']') {
            self.pos += 1;
            return Ok(Json::Arr(items));
        }
        loop {
            let val = self.parse_value(depth)?;
            items.push(val);
            self.skip_ws();
            match self.peek() {
                Some(b',') => {
                    self.pos += 1;
                }
                Some(b']') => {
                    self.pos += 1;
                    return Ok(Json::Arr(items));
                }
                _ => {
                    return Err(format!(
                        "expected ',' or ']' in array at byte {}",
                        self.pos
                    ));
                }
            }
        }
    }

    fn parse_object(&mut self, depth: usize) -> Result<Json, String> {
        self.pos += 1; // '{'
        let mut pairs = Vec::new();
        self.skip_ws();
        if self.peek() == Some(b'}') {
            self.pos += 1;
            return Ok(Json::Obj(pairs));
        }
        loop {
            self.skip_ws();
            let key = self.parse_string()?;
            self.skip_ws();
            if self.peek() != Some(b':') {
                return Err(format!("expected ':' after key at byte {}", self.pos));
            }
            self.pos += 1;
            let val = self.parse_value(depth)?;
            pairs.push((key, val));
            self.skip_ws();
            match self.peek() {
                Some(b',') => {
                    self.pos += 1;
                }
                Some(b'}') => {
                    self.pos += 1;
                    return Ok(Json::Obj(pairs));
                }
                _ => {
                    return Err(format!(
                        "expected ',' or '}}' in object at byte {}",
                        self.pos
                    ));
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_roundtrip_complex_document() {
        let raw = r#"{
            "name": "SamurAI",
            "version": 2,
            "negative": -42,
            "float": 0.85,
            "sci": 1.5e2,
            "flag": true,
            "off": false,
            "nothing": null,
            "escaped": "line1\nline2\t\"quoted\"\\slash\u0021\uD83D\uDE80",
            "arr": [1, 2.5, "three", {"nested": [true, null]}]
        }"#;
        let parsed = parse(raw).expect("valid JSON must parse");
        assert_eq!(parsed.get("name").and_then(Json::as_str), Some("SamurAI"));
        assert_eq!(parsed.get("version").and_then(Json::as_u32), Some(2));
        assert_eq!(parsed.get("negative").and_then(Json::as_i64), Some(-42));
        assert_eq!(parsed.get("negative").and_then(Json::as_u32), None);
        assert_eq!(parsed.get("float").and_then(Json::as_f64), Some(0.85));
        assert_eq!(parsed.get("sci").and_then(Json::as_f64), Some(150.0));
        assert_eq!(parsed.get("flag").and_then(Json::as_bool), Some(true));
        assert_eq!(parsed.get("off").and_then(Json::as_bool), Some(false));
        assert!(parsed.get("nothing").is_some_and(Json::is_null));
        assert_eq!(
            parsed.get("escaped").and_then(Json::as_str),
            Some("line1\nline2\t\"quoted\"\\slash!🚀")
        );
        assert_eq!(
            parsed
                .get("arr")
                .and_then(|a| a.get_index(3))
                .and_then(|o| o.get("nested"))
                .and_then(|a| a.get_index(0))
                .and_then(Json::as_bool),
            Some(true)
        );

        let serialized = parsed.to_json_string();
        let reparsed = parse(&serialized).expect("serialized JSON must reparse cleanly");
        assert_eq!(parsed, reparsed);
    }

    #[test]
    fn test_rejects_malformed_inputs() {
        for bad in [
            "",
            "{",
            "[1,]",
            "{\"a\": 1,}",
            "01",
            "-01",
            "1.",
            "1e",
            "\"unterminated",
            "\"bad\ncontrol\"",
            "{\"a\" 1}",
            "true false",
            "\"\\uD800\"",
            "\"\\uDC00\"",
        ] {
            assert!(parse(bad).is_err(), "expected error for input: {bad:?}");
        }
    }

    #[test]
    fn test_depth_limit_prevents_stack_overflow() {
        let deep = "[".repeat(200) + &"]".repeat(200);
        assert!(parse(&deep).is_err());
    }
}
