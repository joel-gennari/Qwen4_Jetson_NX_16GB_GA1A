"""Bounded, local subset of JSON Schema for reviewed worker plans."""
from decimal import Decimal, InvalidOperation
from itertools import islice
import json


_NUMERIC = {"minimum", "maximum"}
_BOUNDS = (("minimum", "maximum"), ("minLength", "maxLength"), ("minItems", "maxItems"))
_KEYWORDS = {
    "object": {"properties", "required", "additionalProperties"},
    "array": {"items", "minItems", "maxItems"},
    "string": {"minLength", "maxLength", "enum"},
    "integer": _NUMERIC | {"enum"},
    "number": _NUMERIC | {"enum"},
    "boolean": {"enum"},
    "null": {"enum"},
}


def _require(ok):
    if not ok:
        raise ValueError("Invalid or unsupported JSON contract")


def _number(raw):
    _require(len(raw) <= 128)
    try:
        n = Decimal(raw)
    except InvalidOperation:
        raise ValueError("Unsupported JSON number") from None
    _require(n.is_finite() and abs(n.adjusted()) <= 308)
    return n


def plan_float(raw):
    """The private job store round-trips JSON floats. Refuse lossy bounds."""
    value = float(raw)
    _require(_number(raw) == Decimal(str(value)))
    return value


def _scalar(value):
    return _number(str(value)) if type(value) in (int, float) else value


def _matches(kind, value):
    if kind in ("integer", "number"):
        return isinstance(value, Decimal) and (kind == "number" or value == value.to_integral_value())
    return type(value) is {"object": dict, "array": list, "boolean": bool,
                           "null": type(None), "string": str}[kind]


def validate(spec, depth=1):
    """Validate at submission. Every node needs one explicit type."""
    _require(depth <= 12 and isinstance(spec, dict))
    kind = spec.get("type")
    _require(isinstance(kind, str) and kind in _KEYWORDS and spec.keys() <= _KEYWORDS[kind] | {"type"})
    if kind == "object":
        props, required = spec.get("properties", {}), spec.get("required", [])
        _require(isinstance(props, dict) and len(props) <= 64)
        _require(isinstance(required, list) and all(isinstance(k, str) and k in props for k in required)
                 and len(set(required)) == len(required))
        _require(type(spec.get("additionalProperties", True)) is bool)
        for key, child in props.items():
            _require(isinstance(key, str) and len(key) <= 64 and key.isprintable())
            validate(child, depth + 1)
    if "items" in spec:
        validate(spec["items"], depth + 1)
    for low, high in _BOUNDS:
        for key in (low, high):
            if key in spec:
                v = spec[key]
                _require(type(v) in (int, float) if key in _NUMERIC else type(v) is int and v >= 0)
                _scalar(v)
        if low in spec and high in spec:
            _require(_scalar(spec[low]) <= _scalar(spec[high]))
    if "enum" in spec:
        values = spec["enum"]
        _require(isinstance(values, list) and 1 <= len(values) <= 64)
        _require(all(_matches(kind, _scalar(v)) for v in values))
        _require(len(set(map(_scalar, values))) == len(values))


def _bounded(value, depth=1):
    # Bound even additional properties and array elements with no item rule.
    _require(depth <= 32)
    if isinstance(value, dict):
        for k, item in value.items():
            k.encode("utf-8")
            _bounded(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _bounded(item, depth + 1)
    elif isinstance(value, str):
        value.encode("utf-8")


def _issues(spec, value, path=""):
    kind = spec["type"]
    if not _matches(kind, value):
        yield path, "type"
        return
    if "enum" in spec and all(value != _scalar(v) for v in spec["enum"]):
        yield path, "enum"
    for low, high in _BOUNDS:
        if low in spec and (value if low in _NUMERIC else len(value)) < _scalar(spec[low]):
            yield path, low
        if high in spec and (value if high in _NUMERIC else len(value)) > _scalar(spec[high]):
            yield path, high
    if kind == "object":
        props = spec.get("properties", {})
        if not spec.get("additionalProperties", True) and any(k not in props for k in value):
            yield path, "additionalProperties"  # Never echo untrusted field names.
        for key, child in props.items():
            pointer = path + "/" + key.replace("~", "~0").replace("/", "~1")
            if key in value:
                yield from _issues(child, value[key], pointer)
            elif key in spec.get("required", ()):
                yield pointer, "required"
    if "items" in spec:
        for i, item in enumerate(value):
            yield from _issues(spec["items"], item, f"{path}/{i}")


def review(text, rule, schemas, unique):
    """Return only plan-owned field paths, array indices and failed keywords."""
    spec = schemas[rule["schema_id"]]
    try:
        _require(len(text.encode()) <= 1024 * 1024)
        value = json.loads(text, object_pairs_hook=unique, parse_int=_number,
                           parse_float=_number, parse_constant=_number)
        _bounded(value)
    except (ValueError, RecursionError):
        return [dict(rule=rule["id"], path="", keyword="json")]
    return [dict(rule=rule["id"], path=path, keyword=keyword)
            for path, keyword in islice(_issues(spec, value), 3)]
