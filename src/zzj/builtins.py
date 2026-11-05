"""Standard built-in functions for ZZJ."""

from __future__ import annotations

import time
from typing import Any

from .errors import RuntimeZZJError
from .io_builtins import io_builtins
from .sequence_builtins import sequence_builtins
from .token import Token
from .values import NativeFunction


def _runtime(interpreter: Any, token: Token, message: str) -> RuntimeZZJError:
    return RuntimeZZJError.at_token(token, message, interpreter.source_name)


def _say(interpreter: Any, token: Token, arguments: list[Any]) -> None:
    interpreter.output_fn(interpreter.stringify(arguments[0]))
    return None


def _ask(interpreter: Any, token: Token, arguments: list[Any]) -> str:
    prompt = interpreter.stringify(arguments[0])
    try:
        return interpreter.input_fn(prompt)
    except (EOFError, StopIteration):
        raise _runtime(interpreter, token, "input reached end-of-file") from None


def _len(interpreter: Any, token: Token, arguments: list[Any]) -> int:
    value = arguments[0]
    if isinstance(value, (str, list, dict)):
        return len(value)
    raise _runtime(interpreter, token, "len expects a string, array, or record")


def _push(interpreter: Any, token: Token, arguments: list[Any]) -> int:
    target, value = arguments
    if not isinstance(target, list):
        raise _runtime(interpreter, token, "push expects an array as its first argument")
    target.append(value)
    return len(target)


def _pop(interpreter: Any, token: Token, arguments: list[Any]) -> Any:
    target = arguments[0]
    if not isinstance(target, list):
        raise _runtime(interpreter, token, "pop expects an array")
    if not target:
        raise _runtime(interpreter, token, "cannot pop an empty array")
    return target.pop()


def _remove(interpreter: Any, token: Token, arguments: list[Any]) -> Any:
    target, index = arguments
    if not isinstance(target, list):
        raise _runtime(interpreter, token, "remove expects an array as its first argument")
    if type(index) is not int:
        raise _runtime(interpreter, token, "array index must be an integer")
    if index < 0 or index >= len(target):
        raise _runtime(interpreter, token, f"array index {index} is out of range")
    return target.pop(index)


def _str(interpreter: Any, token: Token, arguments: list[Any]) -> str:
    return interpreter.stringify(arguments[0])


def _int(interpreter: Any, token: Token, arguments: list[Any]) -> int:
    value = arguments[0]
    if type(value) is int:
        return value
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            pass
    raise _runtime(interpreter, token, "int expects an integer or an integer string")


def _type(interpreter: Any, token: Token, arguments: list[Any]) -> str:
    value = arguments[0]
    from .module_loader import ModuleValue
    if isinstance(value, ModuleValue):
        return "module"
    if value is None:
        return "null"
    if type(value) is bool:
        return "bool"
    if type(value) is int:
        return "int"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "record"
    if hasattr(value, "call"):
        return "function"
    return "unknown"


def _clock(interpreter: Any, token: Token, arguments: list[Any]) -> int:
    return time.time_ns() // 1_000_000


def standard_builtins() -> dict[str, NativeFunction]:
    return {
        **io_builtins(),
        **sequence_builtins(),
        "say": NativeFunction("say", 1, 1, _say),
        "ask": NativeFunction("ask", 1, 1, _ask),
        "len": NativeFunction("len", 1, 1, _len),
        "push": NativeFunction("push", 2, 2, _push),
        "pop": NativeFunction("pop", 1, 1, _pop),
        "remove": NativeFunction("remove", 2, 2, _remove),
        "str": NativeFunction("str", 1, 1, _str),
        "int": NativeFunction("int", 1, 1, _int),
        "type": NativeFunction("type", 1, 1, _type),
        "clock": NativeFunction("clock", 0, 0, _clock),
    }
