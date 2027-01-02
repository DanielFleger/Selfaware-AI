"""Deterministic stdlib-only YAML 1.2 subset emitter & strict parser for UCP 3.0.8 files.

Handles the exact constructs used across UCP 3.0.8 `definition.yml`, `options.yml`,
`config.yml`, and `ucp-config.yml`:
- Nested block mappings and block sequences (including sequences of mappings)
- Flow lists (`[a, b, c]`) and empty flow containers (`{}`, `[]`)
- Single- and double-quoted strings, unquoted strings, booleans, ints, floats, null
- Comments (`# ...`) outside quoted strings
- Simple YAML anchors (`&name`) and aliases (`*name`)
"""

from __future__ import annotations

import copy
import re
from collections.abc import Mapping, Sequence
from typing import Any

_INT_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)$")
_FLOAT_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?$")
_SAFE_UNQUOTED_RE = re.compile(r"^[A-Za-z0-9_./+=-][A-Za-z0-9_./+=-]*$")
_YAML_BOOL_LITERALS = frozenset({"true", "false", "yes", "no", "on", "off", "null", "~"})


class YamlParseError(ValueError):
    """Raised on malformed YAML syntax."""


def _needs_quotes(s: str) -> bool:
    if not s:
        return True
    if s.lower() in _YAML_BOOL_LITERALS:
        return True
    if _INT_RE.match(s) or _FLOAT_RE.match(s):
        return True
    if s[0] in (
        "-",
        "?",
        ":",
        "{",
        "}",
        "[",
        "]",
        ",",
        "&",
        "*",
        "!",
        "|",
        ">",
        "'",
        '"',
        "%",
        "@",
        "`",
        "^",
        "=",
        "<",
        ">",
        "#",
    ):
        return True
    if any(ch in s for ch in (":", "#", "\n", "\r", "\t", "[", "]", "{", "}", ",")):
        return True
    if not _SAFE_UNQUOTED_RE.match(s):
        return True
    return False


def _format_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        text = repr(value)
        return text if "." in text or "e" in text or "E" in text else f"{text}.0"
    if isinstance(value, str):
        if _needs_quotes(value):
            escaped = value.replace("\\", "\\\\").replace('"', '\\"')
            return f'"{escaped}"'
        return value
    raise TypeError(f"Unsupported YAML scalar type: {type(value).__name__}")


def _is_simple_scalar(value: Any) -> bool:
    return value is None or isinstance(value, (bool, int, float, str))


def _dump_lines(
    value: Any, indent: int, flow_keys: frozenset[str], current_key: str | None = None
) -> list[str]:
    pad = " " * indent
    if isinstance(value, Mapping):
        if not value:
            return [f"{pad}{{}}"]
        lines: list[str] = []
        for k, v in value.items():
            key_str = _format_scalar(str(k))
            if isinstance(v, Mapping) and not v:
                lines.append(f"{pad}{key_str}: {{}}")
            elif isinstance(v, (list, tuple)) and not v:
                lines.append(f"{pad}{key_str}: []")
            elif (
                isinstance(v, (list, tuple))
                and str(k) in flow_keys
                and all(_is_simple_scalar(item) for item in v)
            ):
                flow = ", ".join(_format_scalar(item) for item in v)
                lines.append(f"{pad}{key_str}: [{flow}]")
            elif _is_simple_scalar(v):
                lines.append(f"{pad}{key_str}: {_format_scalar(v)}")
            else:
                lines.append(f"{pad}{key_str}:")
                lines.extend(_dump_lines(v, indent + 2, flow_keys, str(k)))
        return lines

    if isinstance(value, (list, tuple)):
        if not value:
            return [f"{pad}[]"]
        lines = []
        for item in value:
            if _is_simple_scalar(item):
                lines.append(f"{pad}- {_format_scalar(item)}")
            elif isinstance(item, Mapping):
                if not item:
                    lines.append(f"{pad}- {{}}")
                else:
                    items = list(item.items())
                    first_k, first_v = items[0]
                    fk_str = _format_scalar(str(first_k))
                    if _is_simple_scalar(first_v):
                        lines.append(f"{pad}- {fk_str}: {_format_scalar(first_v)}")
                    elif (
                        isinstance(first_v, (list, tuple))
                        and str(first_k) in flow_keys
                        and all(_is_simple_scalar(x) for x in first_v)
                    ):
                        flow = ", ".join(_format_scalar(x) for x in first_v)
                        lines.append(f"{pad}- {fk_str}: [{flow}]")
                    elif isinstance(first_v, Mapping) and not first_v:
                        lines.append(f"{pad}- {fk_str}: {{}}")
                    elif isinstance(first_v, (list, tuple)) and not first_v:
                        lines.append(f"{pad}- {fk_str}: []")
                    else:
                        lines.append(f"{pad}- {fk_str}:")
                        lines.extend(_dump_lines(first_v, indent + 4, flow_keys, str(first_k)))
                    for rest_k, rest_v in items[1:]:
                        rk_str = _format_scalar(str(rest_k))
                        if _is_simple_scalar(rest_v):
                            lines.append(f"{pad}  {rk_str}: {_format_scalar(rest_v)}")
                        elif (
                            isinstance(rest_v, (list, tuple))
                            and str(rest_k) in flow_keys
                            and all(_is_simple_scalar(x) for x in rest_v)
                        ):
                            flow = ", ".join(_format_scalar(x) for x in rest_v)
                            lines.append(f"{pad}  {rk_str}: [{flow}]")
                        elif isinstance(rest_v, Mapping) and not rest_v:
                            lines.append(f"{pad}  {rk_str}: {{}}")
                        elif isinstance(rest_v, (list, tuple)) and not rest_v:
                            lines.append(f"{pad}  {rk_str}: []")
                        else:
                            lines.append(f"{pad}  {rk_str}:")
                            lines.extend(_dump_lines(rest_v, indent + 4, flow_keys, str(rest_k)))
            else:
                lines.append(f"{pad}-")
                lines.extend(_dump_lines(item, indent + 2, flow_keys, current_key))
        return lines

    return [f"{pad}{_format_scalar(value)}"]


DEFAULT_FLOW_KEYS: frozenset[str] = frozenset({"game", "tags", "members", "category"})


def dump_yaml(data: Any, *, flow_keys: Sequence[str] | frozenset[str] = DEFAULT_FLOW_KEYS) -> str:
    """Serialize `data` into canonical UCP 3.0.8 YAML ending with a newline."""
    lines = _dump_lines(data, 0, frozenset(flow_keys))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Strict YAML Subset Parser
# ---------------------------------------------------------------------------


def _strip_comment(line: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx]
    return line


def _find_colon(text: str) -> int:
    in_single = False
    in_double = False
    bracket_depth = 0
    brace_depth = 0
    escaped = False
    for idx, ch in enumerate(text):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif not in_single and not in_double:
            if ch == "[":
                bracket_depth += 1
            elif ch == "]":
                bracket_depth = max(0, bracket_depth - 1)
            elif ch == "{":
                brace_depth += 1
            elif ch == "}":
                brace_depth = max(0, brace_depth - 1)
            elif ch == ":" and bracket_depth == 0 and brace_depth == 0:
                if idx + 1 == len(text) or text[idx + 1].isspace():
                    return idx
    return -1


def _split_flow_items(inner: str) -> list[str]:
    items: list[str] = []
    cur: list[str] = []
    in_single = False
    in_double = False
    depth = 0
    escaped = False
    for ch in inner:
        if escaped:
            cur.append(ch)
            escaped = False
            continue
        if ch == "\\" and in_double:
            cur.append(ch)
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            cur.append(ch)
        elif ch == '"' and not in_single:
            in_double = not in_double
            cur.append(ch)
        elif not in_single and not in_double:
            if ch in "[{":
                depth += 1
                cur.append(ch)
            elif ch in "]}":
                depth = max(0, depth - 1)
                cur.append(ch)
            elif ch == "," and depth == 0:
                items.append("".join(cur).strip())
                cur = []
            else:
                cur.append(ch)
        else:
            cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        items.append(tail)
    return items


def _parse_scalar(raw: str, anchors: dict[str, Any]) -> Any:
    text = raw.strip()
    if not text:
        return None
    if text.startswith("*"):
        alias = text[1:].strip()
        if alias not in anchors:
            raise YamlParseError(f"Unknown YAML alias '*{alias}'")
        return copy.deepcopy(anchors[alias])
    if text.startswith("&"):
        parts = text.split(None, 1)
        anchor_name = parts[0][1:]
        if len(parts) == 1:
            return ("__ANCHOR_ONLY__", anchor_name)
        val = _parse_scalar(parts[1], anchors)
        anchors[anchor_name] = copy.deepcopy(val)
        return val
    if text == "{}":
        return {}
    if text == "[]":
        return []
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part, anchors) for part in _split_flow_items(inner)]
    if text.startswith("{") and text.endswith("}"):
        inner = text[1:-1].strip()
        if not inner:
            return {}
        out: dict[str, Any] = {}
        for part in _split_flow_items(inner):
            c_idx = _find_colon(part)
            if c_idx < 0:
                raise YamlParseError(f"Malformed flow mapping entry: {part!r}")
            k = str(_parse_scalar(part[:c_idx], anchors))
            v = _parse_scalar(part[c_idx + 1 :], anchors)
            out[k] = v
        return out
    if (text.startswith('"') and text.endswith('"')) or (
        text.startswith("'") and text.endswith("'")
    ):
        if len(text) < 2:
            raise YamlParseError(f"Unterminated quoted string: {text!r}")
        quote = text[0]
        body = text[1:-1]
        if quote == '"':
            return (
                body.replace('\\"', '"')
                .replace("\\n", "\n")
                .replace("\\t", "\t")
                .replace("\\\\", "\\")
            )
        return body.replace("''", "'")
    low = text.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "~"):
        return None
    if _INT_RE.match(text):
        return int(text)
    if _FLOAT_RE.match(text):
        return float(text)
    return text


def _tokenize_lines(text: str) -> list[tuple[int, int, str]]:
    tokens: list[tuple[int, int, str]] = []
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        if "\t" in raw_line[: len(raw_line) - len(raw_line.lstrip(" \t"))]:
            raise YamlParseError(f"Line {lineno}: tabs are not allowed for YAML indentation")
        cleaned = _strip_comment(raw_line).rstrip()
        if not cleaned.strip():
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        tokens.append((lineno, indent, cleaned[indent:]))
    return tokens


def _parse_block(
    tokens: list[tuple[int, int, str]],
    pos: int,
    min_indent: int,
    anchors: dict[str, Any],
) -> tuple[Any, int]:
    if pos >= len(tokens):
        return None, pos
    lineno, indent, content = tokens[pos]
    if indent < min_indent:
        return None, pos
    if content == "-" or content.startswith("- "):
        return _parse_sequence(tokens, pos, indent, anchors)
    if _find_colon(content) >= 0:
        return _parse_mapping(tokens, pos, indent, anchors)
    return _parse_scalar(content, anchors), pos + 1


def _parse_sequence(
    tokens: list[tuple[int, int, str]],
    pos: int,
    seq_indent: int,
    anchors: dict[str, Any],
) -> tuple[list[Any], int]:
    out: list[Any] = []
    while pos < len(tokens):
        lineno, indent, content = tokens[pos]
        if indent < seq_indent:
            break
        if indent != seq_indent or not (content == "-" or content.startswith("- ")):
            break
        rest = content[1:].strip()
        pos += 1
        if not rest:
            if pos < len(tokens) and tokens[pos][1] > seq_indent:
                item, pos = _parse_block(tokens, pos, seq_indent + 1, anchors)
                out.append(item)
            else:
                out.append(None)
            continue

        c_idx = _find_colon(rest)
        if c_idx >= 0 and not rest.startswith(("{", "[", '"', "'")):
            # Inline mapping start inside a sequence item: `- key: val`
            item_indent = seq_indent + 2
            item_map: dict[str, Any] = {}
            k_raw = rest[:c_idx].strip()
            v_raw = rest[c_idx + 1 :].strip()
            key = str(_parse_scalar(k_raw, anchors))
            if v_raw:
                parsed_v = _parse_scalar(v_raw, anchors)
                if (
                    isinstance(parsed_v, tuple)
                    and len(parsed_v) == 2
                    and parsed_v[0] == "__ANCHOR_ONLY__"
                ):
                    anchor_name = parsed_v[1]
                    if pos < len(tokens) and tokens[pos][1] > item_indent:
                        nested, pos = _parse_block(tokens, pos, item_indent + 1, anchors)
                    else:
                        nested = None
                    anchors[anchor_name] = copy.deepcopy(nested)
                    item_map[key] = nested
                else:
                    item_map[key] = parsed_v
            else:
                if pos < len(tokens) and tokens[pos][1] > item_indent:
                    nested, pos = _parse_block(tokens, pos, item_indent + 1, anchors)
                    item_map[key] = nested
                elif (
                    pos < len(tokens)
                    and tokens[pos][1] == item_indent
                    and (tokens[pos][2] == "-" or tokens[pos][2].startswith("- "))
                ):
                    nested, pos = _parse_sequence(tokens, pos, item_indent, anchors)
                    item_map[key] = nested
                else:
                    item_map[key] = None
            # Consume sibling keys at `item_indent`
            if (
                pos < len(tokens)
                and tokens[pos][1] >= item_indent
                and _find_colon(tokens[pos][2]) >= 0
            ):
                extra_map, pos = _parse_mapping(tokens, pos, tokens[pos][1], anchors)
                item_map.update(extra_map)
            out.append(item_map)
        else:
            out.append(_parse_scalar(rest, anchors))
    return out, pos


def _parse_mapping(
    tokens: list[tuple[int, int, str]],
    pos: int,
    map_indent: int,
    anchors: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    out: dict[str, Any] = {}
    while pos < len(tokens):
        lineno, indent, content = tokens[pos]
        if indent < map_indent:
            break
        if indent != map_indent:
            raise YamlParseError(
                f"Line {lineno}: unexpected indentation {indent} (expected {map_indent}) near {content!r}"
            )
        if content == "-" or content.startswith("- "):
            break
        c_idx = _find_colon(content)
        if c_idx < 0:
            raise YamlParseError(f"Line {lineno}: expected 'key: value', got {content!r}")
        k_raw = content[:c_idx].strip()
        v_raw = content[c_idx + 1 :].strip()
        key = str(_parse_scalar(k_raw, anchors))
        pos += 1
        if v_raw:
            parsed_v = _parse_scalar(v_raw, anchors)
            if (
                isinstance(parsed_v, tuple)
                and len(parsed_v) == 2
                and parsed_v[0] == "__ANCHOR_ONLY__"
            ):
                anchor_name = parsed_v[1]
                if pos < len(tokens) and tokens[pos][1] > map_indent:
                    nested, pos = _parse_block(tokens, pos, map_indent + 1, anchors)
                else:
                    nested = None
                anchors[anchor_name] = copy.deepcopy(nested)
                out[key] = nested
            else:
                out[key] = parsed_v
        else:
            if pos < len(tokens) and tokens[pos][1] > map_indent:
                nested, pos = _parse_block(tokens, pos, map_indent + 1, anchors)
                out[key] = nested
            elif (
                pos < len(tokens)
                and tokens[pos][1] == map_indent
                and (tokens[pos][2] == "-" or tokens[pos][2].startswith("- "))
            ):
                # UCP YAML often writes list items at the same indent as the mapping key (e.g., `load-order:\n- extension: ...`)
                nested, pos = _parse_sequence(tokens, pos, map_indent, anchors)
                out[key] = nested
            else:
                out[key] = None
    return out, pos


def parse_yaml(text: str) -> Any:
    """Strictly parse a UCP 3.0.8 YAML document into plain Python objects."""
    tokens = _tokenize_lines(text)
    if not tokens:
        return {}
    anchors: dict[str, Any] = {}
    value, pos = _parse_block(tokens, 0, 0, anchors)
    if pos < len(tokens):
        lineno, _, content = tokens[pos]
        raise YamlParseError(f"Line {lineno}: trailing unparsed YAML content {content!r}")
    return value
