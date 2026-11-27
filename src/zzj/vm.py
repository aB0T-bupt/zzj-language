"""Explicit-frame stack VM sharing value semantics and native services with AST."""
from dataclasses import dataclass, field
from .interpreter import Interpreter
from .environment import Environment
from .errors import ZZJError, RuntimeZZJError
from .values import ZZJCallable
from .module_loader import ModuleValue
from .token import TokenType
from .compiler import Compiler
from .bytecode import verify


@dataclass(eq=False)
class VMFunction(ZZJCallable):
    code: object
    closure: Environment
    token: object

    def accepts_arity(self, count):
        return count == len(self.code.parameters)

    def arity_description(self):
        return str(len(self.code.parameters))

    def call(self, runtime, token, arguments):
        return runtime.run_function(self, token, arguments)

    def __str__(self):
        return f'<fun {self.code.name}>'


@dataclass
class Frame:
    code: object
    environment: Environment
    call_token: object = None
    ip: int = 0
    stack: list = field(default_factory=list)
    loops: list = field(default_factory=list)


class VirtualMachine(Interpreter):
    def interpret(self, program):
        return self.run_code(Compiler().compile(program))

    def execute(self, statement):
        raise RuntimeError('VM must not execute AST statements')

    def evaluate(self, expression):
        raise RuntimeError('VM must not evaluate AST expressions')

    def run_function(self, function, token, arguments):
        env = Environment(self.source_name, function.closure)
        for parameter, value in zip(function.code.parameters, arguments):
            env.define(parameter, value)
        return self.run_code(function.code, env, token)

    def run_code(self, code, environment=None, call_token=None):
        try:
            verify(code)
        except (ValueError, TypeError, AttributeError) as error:
            raise RuntimeZZJError(f"invalid bytecode: {error}", source=self.source_name) from None
        original_env, original_source = self.environment, self.source_name
        # Each call frame owns its instruction pointer, operand stack and scope.
        frames = [Frame(code, environment or self.environment, call_token)]
        try:
            while frames:
                frame = frames[-1]
                self.environment = frame.environment
                if not 0 <= frame.ip < len(frame.code.instructions):
                    raise ValueError('instruction pointer outside code')
                instruction = frame.code.instructions[frame.ip]
                frame.ip += 1
                op, arg, token = instruction.op, instruction.arg, instruction.token
                if token is not None and token.source:
                    self.source_name = token.source.name
                stack = frame.stack
                if op == 'CONST': stack.append(frame.code.constants[arg])
                elif op == 'POP': stack.pop()
                elif op == 'DUP': stack.append(stack[-1])
                elif op == 'LOAD': stack.append(frame.environment.get(arg))
                elif op == 'DECLARE': frame.environment.define(arg, stack.pop())
                elif op == 'STORE': frame.environment.assign(arg, stack[-1])
                elif op == 'ENTER': frame.environment = Environment(self.source_name, frame.environment)
                elif op == 'EXIT':
                    if frame.environment.enclosing is None: raise ValueError('scope underflow')
                    frame.environment = frame.environment.enclosing
                elif op == 'UNARY':
                    value = stack.pop()
                    if arg.type in (TokenType.BANG, TokenType.NOT): stack.append(not self.is_truthy(value))
                    else:
                        self._require_int(arg, value)
                        stack.append(-value)
                # The right operand is on top because operands were emitted left to right.
                elif op == 'BINARY':
                    right, left = stack.pop(), stack.pop()
                    stack.append(self._binary(arg, left, right))
                elif op == 'ARRAY':
                    items = stack[-arg:] if arg else []
                    if arg: del stack[-arg:]
                    stack.append(items)
                elif op == 'RECORD': stack.append({})
                elif op == 'CHECK_FIELD':
                    key = arg.literal if arg.type is TokenType.STRING else arg.lexeme
                    if key in stack[-1]: self._error(arg, f"duplicate record field '{key}'")
                elif op == 'FIELD':
                    value = stack.pop()
                    key = arg.literal if arg.type is TokenType.STRING else arg.lexeme
                    if key in stack[-1]: self._error(arg, f"duplicate record field '{key}'")
                    stack[-1][key] = value
                elif op == 'INDEX':
                    index, target = stack.pop(), stack.pop()
                    stack.append(self._get_index(token, target, index))
                elif op == 'GET':
                    target = stack.pop()
                    if isinstance(target, ModuleValue): stack.append(target.get(arg))
                    else:
                        if not isinstance(target, dict): self._error(arg, 'field access expects a record')
                        if arg.lexeme not in target: self._error(arg, f"record has no field '{arg.lexeme}'")
                        stack.append(target[arg.lexeme])
                elif op == 'SET_INDEX':
                    index, target = stack.pop(), stack.pop()
                    self._set_index(token, target, index, stack[-1])
                elif op == 'SET_FIELD':
                    target = stack.pop()
                    if isinstance(target, ModuleValue): self._error(arg, 'module exports cannot be reassigned')
                    if not isinstance(target, dict): self._error(arg, 'field assignment expects a record')
                    target[arg.lexeme] = stack[-1]
                elif op == 'JUMP': frame.ip = arg
                elif op in ('JFALSE', 'JTRUE'):
                    truth = self.is_truthy(stack.pop())
                    if truth == (op == 'JTRUE'): frame.ip = arg
                elif op == 'FUNCTION': stack.append(VMFunction(arg, frame.environment, token))
                elif op == 'CALL':
                    arguments = stack[-arg:] if arg else []
                    if arg: del stack[-arg:]
                    function = stack.pop()
                    if not isinstance(function, ZZJCallable): self._error(token, 'value is not callable')
                    if not function.accepts_arity(arg):
                        self._error(token, f'expected {function.arity_description()} arguments but got {arg}')
                    if isinstance(function, VMFunction):
                        if len(frames) >= 512: self._error(token, 'maximum recursion depth exceeded')
                        env = Environment(self.source_name, function.closure)
                        for parameter, value in zip(function.code.parameters, arguments): env.define(parameter, value)
                        frames.append(Frame(function.code, env, token))
                    else:
                        stack.append(function.call(self, token, arguments))
                elif op in ('RETURN', 'HALT'):
                    value = stack.pop()
                    frames.pop()
                    if not frames: return value
                    frames[-1].stack.append(value)
                elif op == 'LOOP':
                    start, end, is_for = arg
                    iterator = None
                    if is_for:
                        values = stack.pop()
                        if not isinstance(values, (list, str)): self._error(token, 'for-in expects an array or string')
                        iterator = iter(list(values))
                    frame.loops.append((start, end, frame.environment, len(stack), iterator))
                elif op == 'FOR_NEXT':
                    name, end = arg
                    try: value = next(frame.loops[-1][4])
                    except StopIteration:
                        frame.ip = end
                        continue
                    frame.environment = Environment(self.source_name, frame.environment)
                    frame.environment.define(name, value)
                elif op == 'LOOP_RESULT':
                    value = stack.pop()
                    stack[-1] = value
                elif op == 'END_LOOP': frame.loops.pop()
                elif op in ('BREAK', 'CONTINUE'):
                    start, end, env, height, _ = frame.loops[-1]
                    frame.environment = env
                    del stack[height:]
                    frame.ip = end if op == 'BREAK' else start
                    if op == 'BREAK': frame.loops.pop()
                elif op == 'IMPORT':
                    path, alias = arg
                    frame.environment.define(alias, self.modules.load(self, path))
                elif op == 'EXPORT': self.exports.add(arg.lexeme)
                else: raise ValueError(f'unknown opcode {op}')
        except ZZJError as error:
            for frame in reversed(frames):
                t = frame.call_token
                if t is not None:
                    error.frames.append({'function': frame.code.name, 'source': t.source.name if t.source else original_source,
                                         'line': t.line, 'column': t.column})
            raise
        except (IndexError, ValueError) as error:
            # Internal malformed bytecode gets a predictable error rather than a host traceback.
            if 'instruction' in locals() and instruction.token is not None:
                raise RuntimeZZJError.at_token(instruction.token, f'invalid bytecode: {error}', self.source_name) from None
            raise RuntimeZZJError(f'invalid bytecode: {error}', source=self.source_name) from None
        finally:
            self.environment, self.source_name = original_env, original_source
