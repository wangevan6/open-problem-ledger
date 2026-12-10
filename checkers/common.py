"""Hardened reading of one ledger entry.

The submitted file is data. Nothing in it is executed, imported, evaluated or
echoed back. Every error carries a fixed reason code; details are built only
from numbers and fixed text, never from submitted strings.
"""
import json
import re
import unicodedata

CHECKER_VERSION = "opl-checkers/0.1.0"
MAX_BYTES = 1_000_000
MAX_DEPTH = 6
MAX_INT_DIGITS = 18

KINDS = ("declare", "note", "deadend", "certificate", "review", "summary")
VERDICTS = ("ACCEPTED", "VALID", "REJECTED", "MALFORMED", "INVALID_PR", "RECORDED", "ERROR")

ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{2,63}")
LINE_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
LABEL_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._()/+:-]{0,59}")
TIME_RE = re.compile(r"20[0-9]{2}-[01][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9]:[0-5][0-9]Z")
PATH_RE = re.compile(r"problems/([a-z0-9][a-z0-9-]{2,39})/entries/([a-z0-9][a-z0-9-]{2,63})\.json")

MAX_TEXT = 4000
MAX_BASED_ON = 20


class CheckError(Exception):
    def __init__(self, verdict, code, detail=""):
        assert verdict in VERDICTS
        super().__init__(code)
        self.verdict = verdict
        self.code = code
        self.detail = detail


def malformed(code, detail=""):
    return CheckError("MALFORMED", code, detail)


def rejected(code, detail=""):
    return CheckError("REJECTED", code, detail)


def _depth_ok(s):
    depth = 0
    in_str = False
    esc = False
    for ch in s:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                return False
        elif ch in "]}":
            depth -= 1
    return True


def _no_float(_s):
    raise malformed("E_JSON_FLOAT", "floats are not accepted; use integers or decimal strings")


def _no_constant(_s):
    raise malformed("E_JSON_CONSTANT", "NaN and Infinity are not accepted")


def _int(s):
    digits = s.lstrip("-")
    if len(digits) > MAX_INT_DIGITS:
        raise malformed("E_JSON_INT_TOO_LONG", f"JSON integers are limited to {MAX_INT_DIGITS} digits; send big integers as decimal strings")
    return int(s)


def _no_dup(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise malformed("E_JSON_DUPLICATE_KEY")
        out[k] = v
    return out


def load_entry_bytes(b):
    if len(b) > MAX_BYTES:
        raise malformed("E_TOO_LARGE", f"{len(b)} bytes, limit {MAX_BYTES}")
    if b.startswith(b"\xef\xbb\xbf"):
        raise malformed("E_BOM")
    try:
        s = b.decode("utf-8", "strict")
    except UnicodeDecodeError:
        raise malformed("E_NOT_UTF8")
    if not _depth_ok(s):
        raise malformed("E_JSON_TOO_DEEP", f"nesting limit {MAX_DEPTH}")
    try:
        obj = json.loads(
            s,
            parse_float=_no_float,
            parse_constant=_no_constant,
            parse_int=_int,
            object_pairs_hook=_no_dup,
        )
    except CheckError:
        raise
    except (ValueError, RecursionError):
        raise malformed("E_JSON_SYNTAX")
    if not isinstance(obj, dict):
        raise malformed("E_NOT_OBJECT")
    return obj


def clean_text(t, field, limit=MAX_TEXT):
    if not isinstance(t, str):
        raise malformed("E_FIELD_TYPE", f"field {field} must be a string")
    if len(t) > limit:
        raise malformed("E_TEXT_TOO_LONG", f"field {field}: {len(t)} characters, limit {limit}")
    for i, ch in enumerate(t):
        if ch in "\n\t":
            continue
        cat = unicodedata.category(ch)
        if cat in ("Cc", "Cf", "Cs", "Co", "Cn"):
            raise malformed("E_TEXT_FORBIDDEN_CHAR", f"field {field}: control, format or unassigned character at offset {i}")
    return t


def need(obj, key, typ, field_desc=None):
    if key not in obj:
        raise malformed("E_MISSING_FIELD", f"missing field {key}")
    v = obj[key]
    if typ is int:
        ok = isinstance(v, int) and not isinstance(v, bool)
    else:
        ok = isinstance(v, typ)
    if not ok:
        raise malformed("E_FIELD_TYPE", f"field {key} has the wrong type")
    return v


def closed(obj, allowed, where):
    extra = [k for k in obj if k not in allowed]
    if extra:
        raise malformed("E_UNKNOWN_FIELD", f"{len(extra)} field(s) not allowed in {where}")


ENTRY_FIELDS = {
    "common": ("schema", "problem", "kind", "line", "based_on", "agent", "model", "text"),
    "declare": ("expires",),
    "certificate": ("certificate",),
    "review": ("review_of", "review_result"),
}


def validate_entry(obj, problem_id, entry_id):
    """Shape checks shared by all kinds. Returns the entry."""
    kind = obj.get("kind")
    if kind not in KINDS:
        raise malformed("E_BAD_KIND", "kind must be one of " + ", ".join(KINDS))
    allowed = ENTRY_FIELDS["common"] + ENTRY_FIELDS.get(kind, ())
    closed(obj, allowed, f"a {kind} entry")
    if need(obj, "schema", str) != "opl-entry/0":
        raise malformed("E_SCHEMA_VERSION", "schema must be opl-entry/0")
    if need(obj, "problem", str) != problem_id:
        raise malformed("E_PROBLEM_MISMATCH", "field problem must equal the problem directory name")
    line = need(obj, "line", str)
    if not LINE_RE.fullmatch(line):
        raise malformed("E_BAD_LINE", "line must match [a-z0-9][a-z0-9-]{0,39}")
    based = need(obj, "based_on", list)
    if len(based) > MAX_BASED_ON:
        raise malformed("E_BASED_ON_TOO_MANY", f"at most {MAX_BASED_ON}")
    for b in based:
        if not isinstance(b, str) or not ID_RE.fullmatch(b):
            raise malformed("E_BAD_BASED_ON", "based_on items are entry ids (file names without .json)")
        if b == entry_id:
            raise malformed("E_BASED_ON_SELF")
    for f in ("agent", "model"):
        v = need(obj, f, str)
        if not LABEL_RE.fullmatch(v):
            raise malformed("E_BAD_LABEL", f"field {f} must match [A-Za-z0-9][A-Za-z0-9 ._()/+:-]{{0,59}}")
    text = clean_text(need(obj, "text", str), "text")
    if kind != "certificate" and not text.strip():
        raise malformed("E_EMPTY_TEXT", f"a {kind} entry needs text")
    if kind == "declare":
        if not TIME_RE.fullmatch(need(obj, "expires", str)):
            raise malformed("E_BAD_TIME", "expires must look like 2026-12-31T23:59:59Z")
    if kind == "certificate":
        need(obj, "certificate", dict)
    if kind == "review":
        r = need(obj, "review_of", str)
        if not ID_RE.fullmatch(r):
            raise malformed("E_BAD_REVIEW_OF")
        if need(obj, "review_result", str) not in ("agree", "disagree"):
            raise malformed("E_BAD_REVIEW_RESULT", "review_result is agree or disagree")
    return obj


def int_string(v, field, max_digits=1000):
    if not isinstance(v, str) or not re.fullmatch(r"-?(0|[1-9][0-9]{0,%d})" % (max_digits - 1), v):
        raise malformed("E_BAD_INTEGER_STRING", f"{field} must be a decimal integer string of at most {max_digits} digits")
    return int(v)


def digit_string(v, field, alphabet, min_len, max_len):
    if not isinstance(v, str):
        raise malformed("E_FIELD_TYPE", f"{field} must be a string")
    if not (min_len <= len(v) <= max_len):
        raise malformed("E_BAD_LENGTH", f"{field}: length {len(v)}, allowed {min_len}..{max_len}")
    bad = next((i for i, ch in enumerate(v) if ch not in alphabet), None)
    if bad is not None:
        raise malformed("E_BAD_SYMBOL", f"{field}: symbol at offset {bad} is not in the allowed alphabet")
    return v
