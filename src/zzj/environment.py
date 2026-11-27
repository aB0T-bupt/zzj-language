"""Lexical environments for ZZJ variables."""

from __future__ import annotations

from typing import Any

from .errors import RuntimeZZJError
from .token import Token


class Environment:
    def __init__(
        self,
        source_name: str,
        enclosing: "Environment | None" = None,
    ) -> None:
        self.source_name = source_name
        self.enclosing = enclosing
        self.values: dict[str, Any] = {}

    def define(self, name: Token, value: Any) -> None:
        if name.lexeme in self.values:
            raise RuntimeZZJError.at_token(
                name,
                f"variable '{name.lexeme}' is already declared in this scope",
                self.source_name,
            )
        self.values[name.lexeme] = value

    def define_builtin(self, name: str, value: Any) -> None:
        self.values[name] = value

    def get(self, name: Token) -> Any:
        if name.lexeme in self.values:
            return self.values[name.lexeme]
        if self.enclosing is not None:
            return self.enclosing.get(name)
        raise RuntimeZZJError.at_token(
            name, f"undefined variable '{name.lexeme}'", self.source_name
        )

    # Update the nearest existing binding, including bindings in enclosing scopes.
    def assign(self, name: Token, value: Any) -> None:
        if name.lexeme in self.values:
            self.values[name.lexeme] = value
            return
        if self.enclosing is not None:
            self.enclosing.assign(name, value)
            return
        raise RuntimeZZJError.at_token(
            name, f"undefined variable '{name.lexeme}'", self.source_name
        )
