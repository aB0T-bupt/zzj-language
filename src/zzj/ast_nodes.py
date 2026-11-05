"""Abstract syntax tree nodes for ZZJ."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .token import Token


class Expr:
    pass


class Stmt:
    pass


@dataclass(slots=True)
class Literal(Expr):
    token: Token
    value: Any


@dataclass(slots=True)
class Variable(Expr):
    name: Token


@dataclass(slots=True)
class Unary(Expr):
    operator: Token
    right: Expr


@dataclass(slots=True)
class Binary(Expr):
    left: Expr
    operator: Token
    right: Expr


@dataclass(slots=True)
class Logical(Expr):
    left: Expr
    operator: Token
    right: Expr


@dataclass(slots=True)
class ArrayLiteral(Expr):
    bracket: Token
    elements: list[Expr]


@dataclass(slots=True)
class RecordLiteral(Expr):
    at: Token
    fields: list[tuple[Token, Expr]]


@dataclass(slots=True)
class Call(Expr):
    callee: Expr
    paren: Token
    arguments: list[Expr]


@dataclass(slots=True)
class Index(Expr):
    target: Expr
    bracket: Token
    index: Expr


@dataclass(slots=True)
class Get(Expr):
    target: Expr
    name: Token


@dataclass(slots=True)
class Assign(Expr):
    target: Expr
    equals: Token
    value: Expr


@dataclass(slots=True)
class ExpressionStmt(Stmt):
    expression: Expr


@dataclass(slots=True)
class LetStmt(Stmt):
    name: Token
    initializer: Expr


@dataclass(slots=True)
class BlockStmt(Stmt):
    brace: Token
    statements: list[Stmt]


@dataclass(slots=True)
class IfStmt(Stmt):
    keyword: Token
    condition: Expr
    then_branch: BlockStmt
    else_branch: Stmt | None


@dataclass(slots=True)
class WhileStmt(Stmt):
    keyword: Token
    condition: Expr
    body: BlockStmt


@dataclass(slots=True)
class FunctionStmt(Stmt):
    name: Token
    parameters: list[Token]
    body: list[Stmt]


@dataclass(slots=True)
class ReturnStmt(Stmt):
    keyword: Token
    value: Expr


@dataclass(slots=True)
class BreakStmt(Stmt):
    keyword: Token


@dataclass(slots=True)
class ContinueStmt(Stmt):
    keyword: Token


@dataclass(slots=True)
class Program:
    statements: list[Stmt]


@dataclass(slots=True)
class ImportStmt(Stmt):
    path: Token
    alias: Token


@dataclass(slots=True)
class ExportDecl(Stmt):
    declaration: LetStmt | FunctionStmt


@dataclass(slots=True)
class ForStmt(Stmt):
    keyword: Token
    name: Token
    iterable: Expr
    body: BlockStmt
