"""Lexer for ZZJ source code."""

from __future__ import annotations

from .errors import LexerError
from .token import KEYWORDS, Token, TokenType
from .source import SourceSnapshot


class Lexer:
    def __init__(self, source_text: str, source_name: str = "<source>") -> None:
        self.source_text = source_text
        self.source_name = source_name
        self.snapshot = SourceSnapshot(source_name, source_text)
        self.tokens: list[Token] = []
        self.start = 0
        self.current = 0
        self.line = 1
        self.column = 1
        self.start_line = 1
        self.start_column = 1

    def scan_tokens(self) -> list[Token]:
        while not self._at_end():
            self.start = self.current
            self.start_line = self.line
            self.start_column = self.column
            self._scan_token()
        self.tokens.append(Token(TokenType.EOF, "", None, self.line, self.column, self.snapshot))
        return self.tokens

    def _scan_token(self) -> None:
        char = self._advance()
        single = {
            "(": TokenType.LEFT_PAREN,
            ")": TokenType.RIGHT_PAREN,
            "{": TokenType.LEFT_BRACE,
            "}": TokenType.RIGHT_BRACE,
            "[": TokenType.LEFT_BRACKET,
            "]": TokenType.RIGHT_BRACKET,
            ",": TokenType.COMMA,
            ".": TokenType.DOT,
            ";": TokenType.SEMICOLON,
            ":": TokenType.COLON,
            "@": TokenType.AT,
            "+": TokenType.PLUS,
            "-": TokenType.MINUS,
            "*": TokenType.STAR,
            "%": TokenType.PERCENT,
        }
        if char in single:
            self._add(single[char])
        elif char == "!":
            self._add(TokenType.BANG_EQUAL if self._match("=") else TokenType.BANG)
        elif char == "=":
            self._add(TokenType.EQUAL_EQUAL if self._match("=") else TokenType.EQUAL)
        elif char == "<":
            self._add(TokenType.LESS_EQUAL if self._match("=") else TokenType.LESS)
        elif char == ">":
            self._add(TokenType.GREATER_EQUAL if self._match("=") else TokenType.GREATER)
        elif char == "/":
            if self._match("/"):
                while self._peek() not in ("\n", "\0"):
                    self._advance()
            elif self._match("*"):
                self._block_comment()
            else:
                self._add(TokenType.SLASH)
        elif char in (" ", "\r", "\t", "\n"):
            return
        elif char == '"':
            self._string()
        elif char.isdigit():
            self._number()
        elif char.isalpha() or char == "_":
            self._identifier()
        else:
            raise LexerError(
                f"unexpected character {char!r}",
                source=self.source_name,
                line=self.start_line,
                column=self.start_column,
            )

    def _block_comment(self) -> None:
        depth = 1
        while depth > 0:
            if self._at_end():
                raise LexerError(
                    "unterminated block comment",
                    source=self.source_name,
                    line=self.start_line,
                    column=self.start_column,
                )
            if self._peek() == "/" and self._peek_next() == "*":
                self._advance()
                self._advance()
                depth += 1
            elif self._peek() == "*" and self._peek_next() == "/":
                self._advance()
                self._advance()
                depth -= 1
            else:
                self._advance()

    def _string(self) -> None:
        value: list[str] = []
        escapes = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\"}
        while not self._at_end() and self._peek() != '"':
            char = self._advance()
            if char == "\\":
                if self._at_end():
                    break
                escaped = self._advance()
                if escaped not in escapes:
                    raise LexerError(
                        f"unknown escape sequence \\{escaped}",
                        source=self.source_name,
                        line=self.line,
                        column=max(1, self.column - 2),
                    )
                value.append(escapes[escaped])
            else:
                value.append(char)
        if self._at_end():
            raise LexerError(
                "unterminated string",
                source=self.source_name,
                line=self.start_line,
                column=self.start_column,
            )
        self._advance()
        self._add(TokenType.STRING, "".join(value))

    def _number(self) -> None:
        while self._peek().isdigit():
            self._advance()
        self._add(TokenType.INTEGER, int(self.source_text[self.start : self.current]))

    def _identifier(self) -> None:
        while self._peek().isalnum() or self._peek() == "_":
            self._advance()
        text = self.source_text[self.start : self.current]
        self._add(KEYWORDS.get(text, TokenType.IDENTIFIER))

    def _advance(self) -> str:
        char = self.source_text[self.current]
        self.current += 1
        if char == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return char

    def _match(self, expected: str) -> bool:
        if self._at_end() or self.source_text[self.current] != expected:
            return False
        self._advance()
        return True

    def _peek(self) -> str:
        return "\0" if self._at_end() else self.source_text[self.current]

    def _peek_next(self) -> str:
        if self.current + 1 >= len(self.source_text):
            return "\0"
        return self.source_text[self.current + 1]

    def _at_end(self) -> bool:
        return self.current >= len(self.source_text)

    def _add(self, token_type: TokenType, literal: object = None) -> None:
        lexeme = self.source_text[self.start : self.current]
        self.tokens.append(
            Token(token_type, lexeme, literal, self.start_line, self.start_column, self.snapshot)
        )
