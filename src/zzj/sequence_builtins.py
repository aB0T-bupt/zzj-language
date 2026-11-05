"""Bounded integer ranges and strict string helpers."""
from .errors import RuntimeZZJError
from .values import NativeFunction

MAX_RANGE_ITEMS = 100_000


def fail(runtime, token, message):
    raise RuntimeZZJError.at_token(token, message, runtime.source_name)


def integer_range(runtime, token, args):
    if any(type(value) is not int for value in args):
        fail(runtime, token, "range expects integer arguments")
    start, stop, step = (0, args[0], 1) if len(args) == 1 else (
        args[0], args[1], args[2] if len(args) == 3 else 1)
    if step == 0:
        fail(runtime, token, "range step cannot be zero")
    distance = stop - start if step > 0 else start - stop
    count = max(0, (distance + abs(step) - 1) // abs(step))
    if count > MAX_RANGE_ITEMS:
        fail(runtime, token, f"range exceeds {MAX_RANGE_ITEMS} items")
    return list(range(start, stop, step))


def strings(name, function):
    def call(runtime, token, args):
        if any(not isinstance(value, str) for value in args):
            fail(runtime, token, f"{name} expects string arguments")
        if name in ("split", "replace") and args[1] == "":
            fail(runtime, token, f"{name} separator cannot be empty")
        return function(*args)
    return call


def join(runtime, token, args):
    parts, separator = args
    if not isinstance(parts, list) or any(not isinstance(p, str) for p in parts) or not isinstance(separator, str):
        fail(runtime, token, "join expects a string array and string separator")
    return separator.join(parts)


def sequence_builtins():
    functions = {
        "range": NativeFunction("range", 1, 3, integer_range),
        "join": NativeFunction("join", 2, 2, join),
    }
    for name, arity, function in (
        ("trim", 1, str.strip), ("split", 2, str.split),
        ("contains", 2, lambda text, part: part in text),
        ("replace", 3, str.replace), ("lower", 1, str.lower),
    ):
        functions[name] = NativeFunction(name, arity, arity, strings(name, function))
    return functions
