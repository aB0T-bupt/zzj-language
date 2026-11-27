"""Tree-walking interpreter for ZZJ."""

from __future__ import annotations

from typing import Any, Callable
from pathlib import Path

from . import ast_nodes as ast
from .builtins import standard_builtins
from .environment import Environment
from .errors import RuntimeZZJError
from .token import Token, TokenType
from .module_loader import ModuleLoader, ModuleValue
from .values import (
    BreakSignal,
    ContinueSignal,
    ReturnSignal,
    UserFunction,
    ZZJCallable,
)


class Interpreter:
    def __init__(
        self,
        source_name: str = "<source>",
        *,
        input_fn: Callable[[str], str] = input,
        output_fn: Callable[[str], None] = print,
    ) -> None:
        self.data_root = Path(source_name).resolve().parent if not source_name.startswith("<") else Path.cwd()
        self.source_name = source_name
        self.input_fn = input_fn
        self.output_fn = output_fn
        self.globals = Environment(source_name)
        for name, function in standard_builtins().items():
            self.globals.define_builtin(name, function)
        self.builtin_environment = Environment("<builtins>")
        self.builtin_environment.values.update(self.globals.values)
        self.session_directory = Path.cwd()
        self.modules = ModuleLoader()
        self.exports: set[str] = set()
        self.debugger = None
        self.call_frames = []
        self.environment = self.globals

    def interpret(self, program: ast.Program) -> Any:
        result = None
        for statement in program.statements:
            result = self.execute(statement)
        return result

    def execute(self, statement: ast.Stmt) -> Any:
        if self.debugger is not None:
            self.debugger.event(self, statement, "statement")
        if isinstance(statement, ast.ImportStmt):
            module = self.modules.load(self, statement.path)
            self.environment.define(statement.alias, module)
            return None
        if isinstance(statement, ast.ExportDecl):
            self.execute(statement.declaration)
            self.exports.add(statement.declaration.name.lexeme)
            return None
        if isinstance(statement, ast.ExpressionStmt):
            return self.evaluate(statement.expression)
        if isinstance(statement, ast.LetStmt):
            value = self.evaluate(statement.initializer)
            self.environment.define(statement.name, value)
            return None
        if isinstance(statement, ast.BlockStmt):
            return self.execute_block(
                statement.statements, Environment(self.source_name, self.environment)
            )
        if isinstance(statement, ast.IfStmt):
            if self.is_truthy(self.evaluate(statement.condition)):
                return self.execute(statement.then_branch)
            if statement.else_branch is not None:
                return self.execute(statement.else_branch)
            return None
        if isinstance(statement, ast.ForStmt):
            iterable = self.evaluate(statement.iterable)
            if not isinstance(iterable, (list, str)):
                self._error(statement.keyword, "for-in expects an array or string")
            # Snapshot membership, retaining shared references to element objects.
            for value in list(iterable):
                if self.debugger is not None:
                    self.debugger.event(self, statement, "iteration")
                iteration = Environment(self.source_name, self.environment)
                iteration.define(statement.name, value)
                try:
                    self.execute_block(statement.body.statements, iteration)
                except ContinueSignal:
                    continue
                except BreakSignal:
                    break
            return None
        if isinstance(statement, ast.WhileStmt):
            result = None
            while self._loop_condition(statement):
                try:
                    result = self.execute(statement.body)
                except ContinueSignal:
                    continue
                except BreakSignal:
                    break
            return result
        if isinstance(statement, ast.FunctionStmt):
            function = UserFunction(statement, self.environment)
            self.environment.define(statement.name, function)
            return None
        if isinstance(statement, ast.ReturnStmt):
            raise ReturnSignal(self.evaluate(statement.value))
        if isinstance(statement, ast.BreakStmt):
            raise BreakSignal()
        if isinstance(statement, ast.ContinueStmt):
            raise ContinueSignal()
        raise AssertionError(f"unknown statement: {statement!r}")

    def _loop_condition(self, statement):
        if self.debugger is not None:
            self.debugger.event(self, statement, "condition")
        return self.is_truthy(self.evaluate(statement.condition))

    # Restore the caller's scope even when return or a runtime error unwinds the block.
    def execute_block(self, statements: list[ast.Stmt], environment: Environment) -> Any:
        previous = self.environment
        result = None
        try:
            self.environment = environment
            for statement in statements:
                result = self.execute(statement)
            return result
        finally:
            self.environment = previous

    # Expressions produce values. Statements can use these values to update runtime state.
    def evaluate(self, expression: ast.Expr) -> Any:
        if isinstance(expression, ast.Literal):
            return expression.value
        if isinstance(expression, ast.Variable):
            return self.environment.get(expression.name)
        if isinstance(expression, ast.Unary):
            right = self.evaluate(expression.right)
            if expression.operator.type in (TokenType.BANG, TokenType.NOT):
                return not self.is_truthy(right)
            self._require_int(expression.operator, right)
            return -right
        if isinstance(expression, ast.Binary):
            left = self.evaluate(expression.left)
            right = self.evaluate(expression.right)
            return self._binary(expression.operator, left, right)
        if isinstance(expression, ast.Logical):
            left = self.evaluate(expression.left)
            if expression.operator.type is TokenType.OR:
                return left if self.is_truthy(left) else self.evaluate(expression.right)
            return self.evaluate(expression.right) if self.is_truthy(left) else left
        if isinstance(expression, ast.ArrayLiteral):
            return [self.evaluate(element) for element in expression.elements]
        if isinstance(expression, ast.RecordLiteral):
            record: dict[str, Any] = {}
            for key, value_expression in expression.fields:
                field_name = key.literal if key.type is TokenType.STRING else key.lexeme
                if field_name in record:
                    self._error(key, f"duplicate record field '{field_name}'")
                record[field_name] = self.evaluate(value_expression)
            return record
        if isinstance(expression, ast.Call):
            callee = self.evaluate(expression.callee)
            arguments = [self.evaluate(item) for item in expression.arguments]
            if not isinstance(callee, ZZJCallable):
                self._error(expression.paren, "value is not callable")
            if not callee.accepts_arity(len(arguments)):
                self._error(
                    expression.paren,
                    f"expected {callee.arity_description()} arguments but got {len(arguments)}",
                )
            return callee.call(self, expression.paren, arguments)
        if isinstance(expression, ast.Index):
            target = self.evaluate(expression.target)
            index = self.evaluate(expression.index)
            return self._get_index(expression.bracket, target, index)
        if isinstance(expression, ast.Get):
            target = self.evaluate(expression.target)
            if isinstance(target, ModuleValue):
                return target.get(expression.name)
            if not isinstance(target, dict):
                self._error(expression.name, "field access expects a record")
            if expression.name.lexeme not in target:
                self._error(
                    expression.name,
                    f"record has no field '{expression.name.lexeme}'",
                )
            return target[expression.name.lexeme]
        if isinstance(expression, ast.Assign):
            value = self.evaluate(expression.value)
            target = expression.target
            if isinstance(target, ast.Variable):
                self.environment.assign(target.name, value)
            elif isinstance(target, ast.Index):
                collection = self.evaluate(target.target)
                index = self.evaluate(target.index)
                self._set_index(target.bracket, collection, index, value)
            elif isinstance(target, ast.Get):
                record = self.evaluate(target.target)
                if isinstance(record, ModuleValue):
                    self._error(target.name, "module exports cannot be reassigned")
                if not isinstance(record, dict):
                    self._error(target.name, "field assignment expects a record")
                record[target.name.lexeme] = value
            return value
        raise AssertionError(f"unknown expression: {expression!r}")

    def _binary(self, operator: Token, left: Any, right: Any) -> Any:
        token_type = operator.type
        if token_type is TokenType.PLUS:
            if type(left) is int and type(right) is int:
                return left + right
            if isinstance(left, str) and isinstance(right, str):
                return left + right
            self._error(operator, "'+' expects two integers or two strings")
        if token_type in (TokenType.MINUS, TokenType.STAR, TokenType.SLASH, TokenType.PERCENT):
            self._require_int(operator, left, right)
            if token_type is TokenType.MINUS:
                return left - right
            if token_type is TokenType.STAR:
                return left * right
            if right == 0:
                self._error(operator, "division by zero")
            if token_type is TokenType.PERCENT:
                quotient = self._truncate_division(left, right)
                return left - quotient * right
            return self._truncate_division(left, right)
        if token_type in (
            TokenType.GREATER,
            TokenType.GREATER_EQUAL,
            TokenType.LESS,
            TokenType.LESS_EQUAL,
        ):
            self._require_int(operator, left, right)
            if token_type is TokenType.GREATER:
                return left > right
            if token_type is TokenType.GREATER_EQUAL:
                return left >= right
            if token_type is TokenType.LESS:
                return left < right
            return left <= right
        if token_type is TokenType.EQUAL_EQUAL:
            return self._equal(left, right)
        if token_type is TokenType.BANG_EQUAL:
            return not self._equal(left, right)
        raise AssertionError(f"unknown binary operator: {operator.lexeme}")

    @staticmethod
    def _truncate_division(left: int, right: int) -> int:
        quotient = abs(left) // abs(right)
        return -quotient if (left < 0) != (right < 0) else quotient

    def _get_index(self, token: Token, target: Any, index: Any) -> Any:
        if not isinstance(target, list):
            self._error(token, "index access expects an array")
        self._validate_index(token, target, index)
        return target[index]

    def _set_index(self, token: Token, target: Any, index: Any, value: Any) -> None:
        if not isinstance(target, list):
            self._error(token, "index assignment expects an array")
        self._validate_index(token, target, index)
        target[index] = value

    def _validate_index(self, token: Token, target: list[Any], index: Any) -> None:
        if type(index) is not int:
            self._error(token, "array index must be an integer")
        if index < 0 or index >= len(target):
            self._error(token, f"array index {index} is out of range")

    def _require_int(self, token: Token, *values: Any) -> None:
        if not all(type(value) is int for value in values):
            self._error(token, f"'{token.lexeme}' expects integer operands")

    @staticmethod
    def _equal(left: Any, right: Any) -> bool:
        if type(left) is not type(right):
            return False
        if isinstance(left, (list, dict)):
            return left is right
        return left == right

    @staticmethod
    def is_truthy(value: Any) -> bool:
        return value is not None and value is not False

    def stringify(self, value: Any) -> str:
        if value is None:
            return "null"
        if value is True:
            return "true"
        if value is False:
            return "false"
        if isinstance(value, list):
            return "[" + ", ".join(self.stringify(item) for item in value) + "]"
        if isinstance(value, dict):
            fields = ", ".join(
                f"{key}: {self.stringify(item)}" for key, item in value.items()
            )
            return "@{" + fields + "}"
        return str(value)

    def _error(self, token: Token, message: str) -> None:
        raise RuntimeZZJError.at_token(token, message, self.source_name)
