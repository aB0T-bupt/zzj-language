"""Callable values and internal control-flow signals."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable

from . import ast_nodes as ast
from .environment import Environment
from .errors import ZZJError, RuntimeZZJError
from .token import Token

if TYPE_CHECKING:
    from .interpreter import Interpreter


class ReturnSignal(Exception):
    def __init__(self, value: Any) -> None:
        super().__init__()
        self.value = value


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


class ZZJCallable:
    def arity_description(self) -> str:
        raise NotImplementedError

    def accepts_arity(self, count: int) -> bool:
        raise NotImplementedError

    def call(
        self,
        interpreter: "Interpreter",
        call_token: Token,
        arguments: list[Any],
    ) -> Any:
        raise NotImplementedError


@dataclass(slots=True)
class NativeFunction(ZZJCallable):
    name: str
    minimum_arity: int
    maximum_arity: int
    implementation: Callable[["Interpreter", Token, list[Any]], Any]

    def arity_description(self) -> str:
        if self.minimum_arity == self.maximum_arity:
            return str(self.minimum_arity)
        return f"{self.minimum_arity}..{self.maximum_arity}"

    def accepts_arity(self, count: int) -> bool:
        return self.minimum_arity <= count <= self.maximum_arity

    def call(
        self,
        interpreter: "Interpreter",
        call_token: Token,
        arguments: list[Any],
    ) -> Any:
        return self.implementation(interpreter, call_token, arguments)

    def __str__(self) -> str:
        return f"<native {self.name}>"


@dataclass(slots=True)
class UserFunction(ZZJCallable):
    declaration: ast.FunctionStmt
    closure: Environment

    def arity_description(self) -> str:
        return str(len(self.declaration.parameters))

    def accepts_arity(self, count: int) -> bool:
        return count == len(self.declaration.parameters)

    def call(
        self,
        interpreter: "Interpreter",
        call_token: Token,
        arguments: list[Any],
    ) -> Any:
        interpreter.call_frames.append({"function": self.declaration.name.lexeme, "token": call_token})
        previous_source = interpreter.source_name
        definition = self.declaration.name.source
        interpreter.source_name = definition.name if definition else previous_source
        environment = Environment(interpreter.source_name, self.closure)
        try:
            for parameter, argument in zip(self.declaration.parameters, arguments):
                environment.define(parameter, argument)
            interpreter.execute_block(self.declaration.body, environment)
        except ReturnSignal as signal:
            return signal.value
        except (ZZJError, RecursionError) as failure:
            if isinstance(failure, RecursionError):
                failure = RuntimeZZJError.at_token(
                    call_token, "maximum recursion depth exceeded", previous_source)
            failure.frames.append({"function": self.declaration.name.lexeme,
                                   "source": call_token.source.name if call_token.source else previous_source,
                                   "line": call_token.line, "column": call_token.column})
            raise failure from None
        finally:
            interpreter.call_frames.pop()
            interpreter.source_name = previous_source
        return None

    def __str__(self) -> str:
        return f"<fun {self.declaration.name.lexeme}>"
