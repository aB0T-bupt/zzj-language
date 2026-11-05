"""Stack bytecode, constant pools and source maps."""
from dataclasses import dataclass, field
from .token import Token


@dataclass
class Instruction:
    op: str
    arg: object = None
    token: Token | None = None


@dataclass
class Code:
    name: str = '<program>'
    parameters: list = field(default_factory=list)
    instructions: list = field(default_factory=list)
    constants: list = field(default_factory=list)


def disassemble(code, indent=''):
    lines = [indent + code.name]
    for i, instruction in enumerate(code.instructions):
        token = instruction.token
        arg = instruction.arg.name if isinstance(instruction.arg, Code) else instruction.arg
        if isinstance(arg, Token):
            arg = arg.lexeme
        lines.append(f'{indent}{i:04} {instruction.op:16} {arg!s}  '
                     f'{token.source.name if token and token.source else ""}:{token.line if token else 0}')
        if isinstance(instruction.arg, Code):
            lines.extend(disassemble(instruction.arg, indent+'  ').splitlines())
    return '\n'.join(lines)


def verify(code):
    """Check reachable stack heights, scope balance, loop unwinds and operands."""
    instructions = code.instructions
    pending = [(0, 0, 0, ())]
    visited = {}
    effects = {'CONST': (0,1), 'LOAD': (0,1), 'FUNCTION': (0,1),
               'POP': (1,-1), 'DUP': (1,1), 'DECLARE': (1,-1), 'STORE': (1,0),
               'UNARY': (1,0), 'BINARY': (2,-1), 'RECORD': (0,1),
               'CHECK_FIELD': (1,0), 'FIELD': (2,-1), 'INDEX': (2,-1), 'GET': (1,0),
               'SET_INDEX': (3,-2), 'SET_FIELD': (2,-1), 'IMPORT': (0,0),
               'EXPORT': (0,0), 'ENTER': (0,0), 'EXIT': (0,0), 'JUMP': (0,0),
               'JFALSE': (1,-1), 'JTRUE': (1,-1), 'LOOP_RESULT': (2,-1)}
    while pending:
        ip, height, scopes, loops = pending.pop()
        if type(ip) is not int or not 0 <= ip < len(instructions):
            raise ValueError('invalid jump target')
        state = height, scopes, loops
        if ip in visited:
            if visited[ip] != state:
                raise ValueError(f'inconsistent stack/scope at instruction {ip}')
            continue
        visited[ip] = state
        instruction = instructions[ip]
        op, arg = instruction.op, instruction.arg
        if op == 'CONST' and (type(arg) is not int or not 0 <= arg < len(code.constants)):
            raise ValueError('invalid constant index')
        if op == 'FUNCTION': verify(arg)
        if op == 'HALT' and (scopes or loops):
            raise ValueError('unbalanced scope or loop at halt')
        if op in ('HALT','RETURN'):
            if height < 1 or op == 'HALT' and height != 1:
                raise ValueError('invalid return stack height')
            continue
        if op in ('BREAK','CONTINUE'):
            if not loops: raise ValueError('loop control outside loop')
            start, end, base_height, base_scopes = loops[-1]
            pending.append((end if op == 'BREAK' else start, base_height, base_scopes,
                            loops[:-1] if op == 'BREAK' else loops))
            continue
        if op == 'LOOP':
            start, end, is_for = arg
            if is_for: height -= 1
            if height < 1: raise ValueError('loop stack underflow')
            loops = (*loops, (start,end,height,scopes))
        elif op == 'FOR_NEXT':
            if not loops: raise ValueError('iterator outside loop')
            pending.append((arg[1], height, scopes, loops))
            scopes += 1
        elif op == 'END_LOOP':
            if not loops: raise ValueError('loop underflow')
            loops = loops[:-1]
        else:
            if op == 'ARRAY':
                if type(arg) is not int or arg < 0: raise ValueError('invalid array size')
                needed, delta = arg, 1-arg
            elif op == 'CALL':
                if type(arg) is not int or arg < 0: raise ValueError('invalid call arity')
                needed, delta = arg+1, -arg
            elif op in effects: needed, delta = effects[op]
            else: raise ValueError(f'unknown opcode {op}')
            if height < needed: raise ValueError('operand stack underflow')
            height += delta
            if op == 'ENTER': scopes += 1
            if op == 'EXIT':
                scopes -= 1
                if scopes < 0: raise ValueError('scope underflow')
        if op in ('JUMP','JFALSE','JTRUE'):
            pending.append((arg,height,scopes,loops))
            if op == 'JUMP': continue
        pending.append((ip+1,height,scopes,loops))
