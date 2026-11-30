"""AST to bytecode compiler. No source evaluation or fallback instructions."""
from . import ast_nodes as a
from .bytecode import Code, Instruction
from .debugger import location


class Compiler:
    def __init__(self, name='<program>', parameters=None):
        self.code = Code(name, parameters or [])

    def emit(self, op, arg=None, token=None):
        self.code.instructions.append(Instruction(op, arg, token))
        return len(self.code.instructions)-1

    def patch(self, index, value=None):
        self.code.instructions[index].arg = len(self.code.instructions) if value is None else value

    def const(self, value, token=None):
        self.code.constants.append(value)
        self.emit('CONST', len(self.code.constants)-1, token)

    # Keep one result for the whole sequence, replacing it after each statement.
    def sequence(self, statements):
        if not statements:
            self.const(None)
        for index, statement in enumerate(statements):
            if index:
                self.emit('POP')
            self.statement(statement)

    def compile(self, program):
        self.sequence(program.statements)
        self.emit('HALT')
        return self.code

    def statement(self, node):
        t = location(node)
        if isinstance(node, a.ExportDecl):
            self.statement(node.declaration)
            self.emit('EXPORT', node.declaration.name, t)
            return
        if isinstance(node, a.ImportStmt):
            self.emit('IMPORT', (node.path, node.alias), t)
            self.const(None)
        elif isinstance(node, a.ExpressionStmt):
            self.expression(node.expression)
        elif isinstance(node, a.LetStmt):
            self.expression(node.initializer)
            self.emit('DECLARE', node.name, t)
            self.const(None)
        elif isinstance(node, a.BlockStmt):
            # Nested blocks own their declarations. A block that introduces no
            # bindings can read and update its enclosing environment directly.
            scoped = any(isinstance(stmt, (a.LetStmt, a.FunctionStmt, a.ImportStmt, a.ExportDecl))
                         for stmt in node.statements)
            if scoped:
                self.emit('ENTER', token=t)
            self.sequence(node.statements)
            if scoped:
                self.emit('EXIT', token=t)
        elif isinstance(node, a.FunctionStmt):
            child = Compiler(node.name.lexeme, node.parameters)
            child.sequence(node.body)
            child.emit('POP')
            child.const(None)
            child.emit('RETURN', token=node.name)
            self.emit('FUNCTION', child.code, node.name)
            self.emit('DECLARE', node.name, t)
            self.const(None)
        elif isinstance(node, a.IfStmt):
            self.expression(node.condition)
            false = self.emit('JFALSE', token=t)
            self.statement(node.then_branch)
            end = self.emit('JUMP')
            # Fill in the branch target once the then-branch length is known.
            self.patch(false)
            if node.else_branch:
                self.statement(node.else_branch)
            else:
                self.const(None)
            self.patch(end)
        elif isinstance(node, (a.WhileStmt, a.ForStmt)):
            self.const(None)
            if isinstance(node, a.ForStmt):
                self.expression(node.iterable)
            loop = self.emit('LOOP', token=t)
            start = len(self.code.instructions)
            if isinstance(node, a.WhileStmt):
                self.expression(node.condition)
                endtest = self.emit('JFALSE', token=t)
                self.statement(node.body)
                self.emit('LOOP_RESULT')
            else:
                endtest = self.emit('FOR_NEXT', node.name, t)
                self.sequence(node.body.statements)
                self.emit('POP')
                self.emit('EXIT')
            self.emit('JUMP', start)
            # Normal loop completion runs END_LOOP before reaching the exit target.
            cleanup = len(self.code.instructions)
            self.emit('END_LOOP')
            end = len(self.code.instructions)
            self.code.instructions[loop].arg = (start, end, isinstance(node, a.ForStmt))
            if isinstance(node, a.WhileStmt):
                self.patch(endtest, cleanup)
            else:
                self.code.instructions[endtest].arg = (node.name, cleanup)
        elif isinstance(node, a.ReturnStmt):
            self.expression(node.value)
            self.emit('RETURN', token=t)
        elif isinstance(node, a.BreakStmt):
            self.emit('BREAK', token=t)
        elif isinstance(node, a.ContinueStmt):
            self.emit('CONTINUE', token=t)
        else:
            raise TypeError(f'Unsupported statement {type(node).__name__}')

    def expression(self, node):
        t = location(node)
        if isinstance(node, a.Literal):
            self.const(node.value, t)
        elif isinstance(node, a.Variable):
            self.emit('LOAD', node.name, t)
        elif isinstance(node, a.Unary):
            self.expression(node.right)
            self.emit('UNARY', node.operator, t)
        elif isinstance(node, a.Binary):
            self.expression(node.left)
            self.expression(node.right)
            self.emit('BINARY', node.operator, t)
        elif isinstance(node, a.Logical):
            self.expression(node.left)
            self.emit('DUP')
            jump = self.emit('JTRUE' if node.operator.lexeme == 'or' else 'JFALSE', token=t)
            self.emit('POP')
            self.expression(node.right)
            self.patch(jump)
        elif isinstance(node, a.ArrayLiteral):
            for item in node.elements:
                self.expression(item)
            self.emit('ARRAY', len(node.elements), t)
        elif isinstance(node, a.RecordLiteral):
            self.emit('RECORD', token=t)
            for key, value in node.fields:
                self.emit("CHECK_FIELD", key, key)
                self.expression(value)
                self.emit('FIELD', key, key)
        elif isinstance(node, a.Call):
            self.expression(node.callee)
            for arg in node.arguments:
                self.expression(arg)
            self.emit('CALL', len(node.arguments), t)
        elif isinstance(node, a.Index):
            self.expression(node.target)
            self.expression(node.index)
            self.emit('INDEX', token=t)
        elif isinstance(node, a.Get):
            self.expression(node.target)
            self.emit('GET', node.name, t)
        elif isinstance(node, a.Assign):
            self.expression(node.value)
            target = node.target
            if isinstance(target, a.Variable):
                self.emit('STORE', target.name, t)
            elif isinstance(target, a.Index):
                self.expression(target.target)
                self.expression(target.index)
                self.emit('SET_INDEX', token=target.bracket)
            else:
                self.expression(target.target)
                self.emit('SET_FIELD', target.name, target.name)
        else:
            raise TypeError(f'Unsupported expression {type(node).__name__}')
