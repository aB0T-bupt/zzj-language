"""Synchronous source debugger and immutable JSON execution trace."""
import json
import shlex
from pathlib import Path
from . import ast_nodes as ast
from .token import Token


class DebugQuit(Exception):
    pass


def location(node):
    if isinstance(node, Token):
        return node
    if isinstance(node, ast.ExportDecl):
        return location(node.declaration)
    if isinstance(node, ast.ExpressionStmt):
        return location(node.expression)
    for name in ('keyword', 'name', 'operator', 'at', 'bracket', 'brace', 'path', 'equals', 'token', 'paren'):
        value = getattr(node, name, None)
        if isinstance(value, Token):
            return value
    return None


def preview(value, seen=None, depth=0):
    if value is None or type(value) in (bool, int):
        return value
    if isinstance(value, str):
        return value[:200]
    seen = set() if seen is None else seen
    if id(value) in seen:
        return '<cycle>'
    if depth >= 3:
        return '<depth limit>'
    seen.add(id(value))
    try:
        if isinstance(value, list):
            return [preview(v, seen, depth+1) for v in value[:20]]
        if isinstance(value, dict):
            return {k: preview(v, seen, depth+1) for k,v in list(value.items())[:20]}
        return f'<{type(value).__name__}>'
    finally:
        seen.remove(id(value))


class Debugger:
    def __init__(self, command_input=input, output=print, interactive=True):
        self.input = command_input
        self.output = output
        self.interactive = interactive
        self.mode = 'step'
        self.depth = 0
        self.breakpoints = set()
        self.events = []

    def event(self, runtime, node, kind):
        # Blocks/exports wrap executable statements; avoid duplicate stop points.
        if isinstance(node, (ast.BlockStmt, ast.ExportDecl)):
            return
        token = location(node)
        if token is None:
            return
        source = token.source.name if token.source else runtime.source_name
        depth = len(runtime.call_frames)
        scopes = []
        env = runtime.environment
        while env is not None:
            scopes.append({k: preview(v) for k,v in env.values.items()})
            env = env.enclosing
        event = {'id': len(self.events), 'kind': kind, 'source': source,
                 'line': token.line, 'column': token.column, 'depth': depth,
                 'source_text': token.source.text if token.source else '',
                 'scopes': scopes,
                 'stack': [{'function': f['function'], 'source': f['token'].source.name if f['token'].source else source,
                            'line': f['token'].line} for f in reversed(runtime.call_frames)]}
        self.events.append(event)
        if not self.interactive:
            return
        stop = self.mode == 'step' or self.mode == 'next' and depth <= self.depth or self.mode == 'finish' and depth < self.depth
        if not stop and (not self.breakpoints or (str(Path(source).resolve()), token.line) not in self.breakpoints):
            return
        self.output(f"Stopped {source}:{token.line}:{token.column} ({kind})")
        if token.source:
            self.output(token.source.line_text(token.line))
        while True:
            try:
                words = shlex.split(self.input('(zzj-debug) '), posix=False)
            except (EOFError, StopIteration, KeyboardInterrupt):
                raise DebugQuit() from None
            if not words:
                words = ['step']
            command = words[0]
            if command in ('step', 'next', 'finish', 'continue'):
                self.mode, self.depth = command, depth
                return
            if command == 'quit':
                raise DebugQuit()
            if command in ('locals', 'scope', 'stack'):
                data = event['scopes'][0] if command == 'locals' else event['scopes'] if command == 'scope' else event['stack']
                self.output(json.dumps(data, ensure_ascii=True))
            elif command in ('break', 'delete') and len(words) == 2:
                try:
                    filename, line = words[1].strip('"').rsplit(':', 1)
                    key = (str(Path(filename).resolve()), int(line))
                    if key[1] < 1:
                        raise ValueError()
                    if command == 'break':
                        self.breakpoints.add(key)
                    else:
                        self.breakpoints.discard(key)
                    self.output(f'{command}: {key}')
                except ValueError:
                    self.output('Expected file:positive-line')
            elif command == 'replay' and len(words) == 2:
                try:
                    index = int(words[1])
                    if index < 0:
                        raise ValueError()
                    self.output(json.dumps(self.events[index], ensure_ascii=True))
                except (ValueError, IndexError):
                    self.output('Unknown event id')
            else:
                self.output('step next finish continue break FILE:LINE delete FILE:LINE locals scope stack replay ID quit')

    def save(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(self.events, ensure_ascii=True, indent=2), encoding='utf-8')
