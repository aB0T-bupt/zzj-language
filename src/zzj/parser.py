"""Recursive-descent parser for ZZJ."""

from __future__ import annotations

from . import ast_nodes as ast
from .errors import ParserError
from .token import Token, TokenType


class Parser:
    def __init__(self, tokens: list[Token], source_name: str = "<source>") -> None:
        self.tokens = tokens
        self.source_name = source_name
        self.current = 0
        self.block_depth = 0
        self.loop_depth = 0
        self.function_depth = 0

    def parse(self) -> ast.Program:
        statements: list[ast.Stmt] = []
        while not self._at_end():
            statements.append(self._declaration())
        return ast.Program(statements)

    def _declaration(self) -> ast.Stmt:
        if self._match(TokenType.IMPORT, TokenType.EXPORT):
            keyword = self._previous()
            if self.block_depth:
                self._error(keyword, "import/export is only allowed at file top level")
            if keyword.type is TokenType.IMPORT:
                path = self._consume(TokenType.STRING, "expected module path string")
                self._consume(TokenType.AS, "expected 'as' after module path")
                alias = self._consume(TokenType.IDENTIFIER, "expected module alias")
                self._match(TokenType.SEMICOLON)
                return ast.ImportStmt(path, alias)
            if self._match(TokenType.FUN):
                return ast.ExportDecl(self._function_declaration())
            if self._match(TokenType.LET):
                return ast.ExportDecl(self._let_declaration())
            self._error(self._peek(), "export expects fun or let declaration")
        if self._match(TokenType.FUN):
            return self._function_declaration()
        if self._match(TokenType.LET):
            return self._let_declaration()
        return self._statement()

    def _function_declaration(self) -> ast.FunctionStmt:
        name = self._consume(TokenType.IDENTIFIER, "expected function name")
        self._consume(TokenType.LEFT_PAREN, "expected '(' after function name")
        parameters: list[Token] = []
        if not self._check(TokenType.RIGHT_PAREN):
            while True:
                if len(parameters) >= 255:
                    self._error(self._peek(), "a function cannot have more than 255 parameters")
                parameters.append(self._consume(TokenType.IDENTIFIER, "expected parameter name"))
                if not self._match(TokenType.COMMA):
                    break
        self._consume(TokenType.RIGHT_PAREN, "expected ')' after parameters")
        brace = self._consume(TokenType.LEFT_BRACE, "expected '{' before function body")
        previous_depth = self.function_depth
        previous_loop_depth = self.loop_depth
        self.function_depth += 1
        self.loop_depth = 0
        try:
            body = self._block_contents()
        finally:
            self.function_depth = previous_depth
            self.loop_depth = previous_loop_depth
        return ast.FunctionStmt(name, parameters, body)

    def _let_declaration(self) -> ast.LetStmt:
        name = self._consume(TokenType.IDENTIFIER, "expected variable name")
        self._consume(TokenType.EQUAL, "expected '=' after variable name")
        initializer = self._expression()
        self._match(TokenType.SEMICOLON)
        return ast.LetStmt(name, initializer)

    def _statement(self) -> ast.Stmt:
        if self._match(TokenType.IF):
            return self._if_statement(self._previous())
        if self._match(TokenType.FOR):
            return self._for_statement(self._previous())
        if self._match(TokenType.WHILE):
            return self._while_statement(self._previous())
        if self._match(TokenType.RETURN):
            keyword = self._previous()
            if self.function_depth == 0:
                self._error(keyword, "'return' can only appear inside a function")
            value = self._expression()
            self._match(TokenType.SEMICOLON)
            return ast.ReturnStmt(keyword, value)
        if self._match(TokenType.BREAK):
            keyword = self._previous()
            if self.loop_depth == 0:
                self._error(keyword, "'break' can only appear inside a loop")
            self._match(TokenType.SEMICOLON)
            return ast.BreakStmt(keyword)
        if self._match(TokenType.CONTINUE):
            keyword = self._previous()
            if self.loop_depth == 0:
                self._error(keyword, "'continue' can only appear inside a loop")
            self._match(TokenType.SEMICOLON)
            return ast.ContinueStmt(keyword)
        if self._match(TokenType.LEFT_BRACE):
            return ast.BlockStmt(self._previous(), self._block_contents())
        expression = self._expression()
        self._match(TokenType.SEMICOLON)
        return ast.ExpressionStmt(expression)

    def _if_statement(self, keyword: Token) -> ast.IfStmt:
        condition = self._expression()
        brace = self._consume(TokenType.LEFT_BRACE, "expected '{' after if condition")
        then_branch = ast.BlockStmt(brace, self._block_contents())
        else_branch: ast.Stmt | None = None
        if self._match(TokenType.ELSE):
            if self._match(TokenType.IF):
                else_branch = self._if_statement(self._previous())
            else:
                else_brace = self._consume(TokenType.LEFT_BRACE, "expected '{' after else")
                else_branch = ast.BlockStmt(else_brace, self._block_contents())
        return ast.IfStmt(keyword, condition, then_branch, else_branch)

    def _for_statement(self, keyword: Token) -> ast.ForStmt:
        name = self._consume(TokenType.IDENTIFIER, "expected loop variable")
        self._consume(TokenType.IN, "expected 'in' after loop variable")
        iterable = self._expression()
        brace = self._consume(TokenType.LEFT_BRACE, "expected '{' after iterable")
        self.loop_depth += 1
        try:
            body = ast.BlockStmt(brace, self._block_contents())
        finally:
            self.loop_depth -= 1
        return ast.ForStmt(keyword, name, iterable, body)

    def _while_statement(self, keyword: Token) -> ast.WhileStmt:
        condition = self._expression()
        brace = self._consume(TokenType.LEFT_BRACE, "expected '{' after while condition")
        previous_depth = self.loop_depth
        self.loop_depth += 1
        try:
            body = ast.BlockStmt(brace, self._block_contents())
        finally:
            self.loop_depth = previous_depth
        return ast.WhileStmt(keyword, condition, body)

    def _block_contents(self) -> list[ast.Stmt]:
        self.block_depth += 1
        try:
            return self._nested_block_contents()
        finally:
            self.block_depth -= 1

    def _nested_block_contents(self) -> list[ast.Stmt]:
        statements: list[ast.Stmt] = []
        while not self._check(TokenType.RIGHT_BRACE) and not self._at_end():
            statements.append(self._declaration())
        self._consume(TokenType.RIGHT_BRACE, "expected '}' after block")
        return statements

    def _expression(self) -> ast.Expr:
        return self._assignment()

    # Expression rules descend from lower to higher precedence.
    def _assignment(self) -> ast.Expr:
        expression = self._or()
        if self._match(TokenType.EQUAL):
            equals = self._previous()
            value = self._assignment()
            if not isinstance(expression, (ast.Variable, ast.Index, ast.Get)):
                self._error(equals, "invalid assignment target")
            return ast.Assign(expression, equals, value)
        return expression

    def _or(self) -> ast.Expr:
        expression = self._and()
        while self._match(TokenType.OR):
            expression = ast.Logical(expression, self._previous(), self._and())
        return expression

    def _and(self) -> ast.Expr:
        expression = self._equality()
        while self._match(TokenType.AND):
            expression = ast.Logical(expression, self._previous(), self._equality())
        return expression

    def _equality(self) -> ast.Expr:
        expression = self._comparison()
        while self._match(TokenType.BANG_EQUAL, TokenType.EQUAL_EQUAL):
            expression = ast.Binary(expression, self._previous(), self._comparison())
        return expression

    def _comparison(self) -> ast.Expr:
        expression = self._term()
        while self._match(
            TokenType.GREATER,
            TokenType.GREATER_EQUAL,
            TokenType.LESS,
            TokenType.LESS_EQUAL,
        ):
            expression = ast.Binary(expression, self._previous(), self._term())
        return expression

    def _term(self) -> ast.Expr:
        expression = self._factor()
        while self._match(TokenType.PLUS, TokenType.MINUS):
            expression = ast.Binary(expression, self._previous(), self._factor())
        return expression

    def _factor(self) -> ast.Expr:
        expression = self._unary()
        while self._match(TokenType.STAR, TokenType.SLASH, TokenType.PERCENT):
            expression = ast.Binary(expression, self._previous(), self._unary())
        return expression

    def _unary(self) -> ast.Expr:
        if self._match(TokenType.BANG, TokenType.NOT, TokenType.MINUS):
            operator = self._previous()
            return ast.Unary(operator, self._unary())
        return self._postfix()

    # Repeated suffixes allow chains such as module.load()[0].title.
    def _postfix(self) -> ast.Expr:
        expression = self._primary()
        while True:
            if self._match(TokenType.LEFT_PAREN):
                arguments: list[ast.Expr] = []
                if not self._check(TokenType.RIGHT_PAREN):
                    while True:
                        if len(arguments) >= 255:
                            self._error(self._peek(), "a call cannot have more than 255 arguments")
                        arguments.append(self._expression())
                        if not self._match(TokenType.COMMA):
                            break
                paren = self._consume(TokenType.RIGHT_PAREN, "expected ')' after arguments")
                expression = ast.Call(expression, paren, arguments)
            elif self._match(TokenType.LEFT_BRACKET):
                bracket = self._previous()
                index = self._expression()
                self._consume(TokenType.RIGHT_BRACKET, "expected ']' after index")
                expression = ast.Index(expression, bracket, index)
            elif self._match(TokenType.DOT):
                name = self._consume(TokenType.IDENTIFIER, "expected field name after '.'")
                expression = ast.Get(expression, name)
            else:
                break
        return expression

    def _primary(self) -> ast.Expr:
        if self._match(TokenType.FALSE):
            return ast.Literal(self._previous(), False)
        if self._match(TokenType.TRUE):
            return ast.Literal(self._previous(), True)
        if self._match(TokenType.NULL):
            return ast.Literal(self._previous(), None)
        if self._match(TokenType.INTEGER, TokenType.STRING):
            token = self._previous()
            return ast.Literal(token, token.literal)
        if self._match(TokenType.IDENTIFIER):
            return ast.Variable(self._previous())
        if self._match(TokenType.LEFT_PAREN):
            expression = self._expression()
            self._consume(TokenType.RIGHT_PAREN, "expected ')' after expression")
            return expression
        if self._match(TokenType.LEFT_BRACKET):
            bracket = self._previous()
            elements: list[ast.Expr] = []
            if not self._check(TokenType.RIGHT_BRACKET):
                while True:
                    elements.append(self._expression())
                    if not self._match(TokenType.COMMA):
                        break
            self._consume(TokenType.RIGHT_BRACKET, "expected ']' after array")
            return ast.ArrayLiteral(bracket, elements)
        if self._match(TokenType.AT):
            at = self._previous()
            self._consume(TokenType.LEFT_BRACE, "expected '{' after '@'")
            fields: list[tuple[Token, ast.Expr]] = []
            if not self._check(TokenType.RIGHT_BRACE):
                while True:
                    if self._match(TokenType.IDENTIFIER, TokenType.STRING):
                        key = self._previous()
                    else:
                        self._error(self._peek(), "expected record field name")
                    self._consume(TokenType.COLON, "expected ':' after record field name")
                    fields.append((key, self._expression()))
                    if not self._match(TokenType.COMMA):
                        break
            self._consume(TokenType.RIGHT_BRACE, "expected '}' after record")
            return ast.RecordLiteral(at, fields)
        self._error(self._peek(), "expected expression")

    def _match(self, *types: TokenType) -> bool:
        for token_type in types:
            if self._check(token_type):
                self._advance()
                return True
        return False

    def _consume(self, token_type: TokenType, message: str) -> Token:
        if self._check(token_type):
            return self._advance()
        self._error(self._peek(), message)

    def _check(self, token_type: TokenType) -> bool:
        return self._peek().type is token_type

    def _advance(self) -> Token:
        if not self._at_end():
            self.current += 1
        return self._previous()

    def _at_end(self) -> bool:
        return self._peek().type is TokenType.EOF

    def _peek(self) -> Token:
        return self.tokens[self.current]

    def _previous(self) -> Token:
        return self.tokens[self.current - 1]

    def _error(self, token: Token, message: str) -> None:
        raise ParserError.at_token(token, message, self.source_name)
