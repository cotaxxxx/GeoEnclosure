"""Strict UTF-8 JSON Lines. Reject invalid number lexemes before conversion."""

import json
import re

from ._core import decimal, digits, integer, require, typed

_surrogate = re.compile(r"[\ud800-\udfff]")
_json_integer = re.compile(r"0|[1-9][0-9]*")


def _pairs(items):
    obj = {}
    for key, value in items:
        require(key not in obj, f"duplicate key {key!r}")
        obj[key] = value
    return obj


def _integer(s):
    require(not s.startswith("-"), "negative integer (including -0)")
    require(_json_integer.fullmatch(s), "expected ASCII decimal integer")
    return digits(s)


def _float(s):
    raise ValueError(f"fractional or exponent notation: {s}")


def _constant(s):
    raise ValueError(f"nonfinite number: {s}")


def _unicode(value):
    if isinstance(value, str):
        require(not _surrogate.search(value), "unpaired surrogate")
    elif isinstance(value, dict):
        for key, child in value.items():
            _unicode(key)
            _unicode(child)
    elif isinstance(value, list):
        for child in value:
            _unicode(child)


def load_line(raw):
    require(raw.endswith(b"\n") and b"\r" not in raw and b"\n" not in raw[:-1],
            "expected one LF-terminated record")
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_int=_integer,
                     parse_float=_float, parse_constant=_constant)
    _unicode(obj)
    return typed(obj, dict, "record")


def _encode(value):
    if type(value) is int:
        return decimal(integer(value, "JSON integer"))
    if isinstance(value, dict):
        return "{" + ",".join(_encode(k) + ":" + _encode(v) for k, v in value.items()) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(_encode(x) for x in value) + "]"
    if value is None:
        return "null"
    return json.dumps(typed(value, str, "JSON string"), ensure_ascii=False)


def line(obj):
    return (_encode(obj) + "\n").encode("utf-8")


def keys(obj, names):
    typed(obj, dict, "object")
    expected = set(names.split())
    require(expected == obj.keys(), f"missing or extra keys: {sorted(expected ^ obj.keys())}")
    return obj
