"""UTF-8 storage and strict JSON conversion for local scripts."""
import json
import os
import tempfile
from pathlib import Path

from .errors import RuntimeZZJError
from .values import NativeFunction


def result(value=None, code="", error=""):
    return {"ok": not code, "value": value, "code": code, "error": error}


def require(runtime, token, value, kind, label):
    if not isinstance(value, kind):
        raise RuntimeZZJError.at_token(token, f"{label} has invalid argument type", runtime.source_name)


def path_for(runtime, path):
    path = Path(path)
    return path if path.is_absolute() else runtime.data_root / path


def read_text(runtime, token, args):
    require(runtime, token, args[0], str, "read_text")
    try:
        return result(path_for(runtime, args[0]).read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        return result(code="NOT_FOUND", error=str(error))
    except (OSError, UnicodeError, ValueError) as error:
        return result(code="IO_ERROR", error=str(error))


def write_text(runtime, token, args):
    for arg in args:
        require(runtime, token, arg, str, "write_text")
    temporary = None
    try:
        target = path_for(runtime, args[0])
        # Do not create missing parent directories implicitly.
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="",
                                         dir=target.parent, delete=False) as stream:
            temporary = stream.name
            stream.write(args[1])
        # Replace the destination only after the complete new contents have been written.
        os.replace(temporary, target)
        return result()
    except (OSError, UnicodeError, ValueError) as error:
        return result(code="IO_ERROR", error=str(error))
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                pass


def reject_number(text):
    raise ValueError("floating-point and non-finite numbers are not supported")


def unique_fields(pairs):
    record = {}
    for key, value in pairs:
        if key in record:
            raise ValueError(f"duplicate JSON key: {key}")
        record[key] = value
    return record


def validate_json(value, active=None, depth=0):
    if depth > 100:
        raise ValueError("JSON nesting exceeds 100 levels")
    if value is None or type(value) in (str, int, bool):
        return
    if type(value) not in (list, dict):
        raise ValueError("value is not representable in ZZJ JSON")
    active = set() if active is None else active
    if id(value) in active:
        raise ValueError("cyclic value cannot be serialized")
    active.add(id(value))
    try:
        if isinstance(value, dict) and any(type(k) is not str for k in value):
            raise ValueError("JSON keys must be strings")
        for child in value.values() if isinstance(value, dict) else value:
            validate_json(child, active, depth + 1)
    finally:
        active.remove(id(value))


def json_parse(runtime, token, args):
    require(runtime, token, args[0], str, "json_parse")
    try:
        value = json.loads(args[0], parse_float=reject_number,
                           parse_constant=reject_number, object_pairs_hook=unique_fields)
        validate_json(value)
        return result(value)
    except (ValueError, RecursionError) as error:
        return result(code="INVALID_JSON", error=str(error))


def json_stringify(runtime, token, args):
    try:
        validate_json(args[0])
        return result(json.dumps(args[0], ensure_ascii=True, indent=2))
    except (ValueError, RecursionError) as error:
        return result(code="INVALID_JSON", error=str(error))


def has_field(runtime, token, args):
    require(runtime, token, args[0], dict, "has_field")
    require(runtime, token, args[1], str, "has_field")
    return args[1] in args[0]


def io_builtins():
    return {name: NativeFunction(name, arity, arity, fn) for name, arity, fn in (
        ("read_text", 1, read_text), ("write_text", 2, write_text),
        ("json_parse", 1, json_parse), ("json_stringify", 1, json_stringify),
        ("has_field", 2, has_field))}
