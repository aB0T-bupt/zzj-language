"""User-facing errors produced by the ZZJ toolchain."""

from __future__ import annotations

from .token import Token


class ZZJError(Exception):
    category = "ZZJError"

    def __init__(
        self,
        message: str,
        *,
        source: str = "<source>",
        line: int = 1,
        column: int = 1,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.source = source
        self.line = line
        self.column = column
        self.snapshot = None
        self.frames: list[dict] = []

    @classmethod
    def at_token(cls, token: Token, message: str, source: str) -> "ZZJError":
        error = cls(message, source=token.source.name if token.source else source,
                    line=token.line, column=token.column)
        error.snapshot = token.source
        return error

    def __str__(self) -> str:
        return (
            f"{self.source}:{self.line}:{self.column}: "
            f"{self.category}: {self.message}"
        )


class LexerError(ZZJError):
    category = "LexerError"


class ParserError(ZZJError):
    category = "ParserError"


class RuntimeZZJError(ZZJError):
    category = "RuntimeError"
