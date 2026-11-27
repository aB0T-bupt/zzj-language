"""Command-line interface for the ZZJ interpreter."""

from __future__ import annotations

import argparse
import pprint
import sys
from pathlib import Path
from typing import Sequence

from .errors import ZZJError
from .diagnostics import render_diagnostic
from .source import SourceManager
from .interpreter import Interpreter
from .lexer import Lexer
from .parser import Parser


def compile_source(source_text: str, source_name: str):
    snapshot = SourceManager().register(source_name, source_text)
    try:
        # Both engines share the same lexer and parser.
        tokens = Lexer(source_text, source_name).scan_tokens()
        return Parser(tokens, source_name).parse()
    except ZZJError as error:
        if error.snapshot is None:
            error.snapshot = snapshot
        raise


def run_source(
    source_text: str,
    source_name: str = "<source>",
    interpreter: Interpreter | None = None,
):
    program = compile_source(source_text, source_name)
    runtime = interpreter or Interpreter(source_name)
    runtime.source_name = source_name
    runtime.environment.source_name = source_name
    runtime.globals.source_name = source_name
    entry = Path(source_name).resolve() if not source_name.startswith("<") else None
    if entry is not None:
        runtime.modules.loading.append(entry)
    try:
        return runtime.interpret(program)
    finally:
        if entry is not None:
            runtime.modules.loading.pop()


def run_file(path: Path, diagnostic_format: str = "text", data_dir: Path | None = None, engine: str = "ast") -> int:
    try:
        source_text = path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"zzj: cannot read {path}: {error}", file=sys.stderr)
        return 2
    try:
        from .vm import VirtualMachine
        runtime = (VirtualMachine if engine == "vm" else Interpreter)(str(path))
        if data_dir is not None:
            runtime.data_root = data_dir.resolve()
        run_source(source_text, str(path), runtime)
        return 0
    except ZZJError as error:
        print(render_diagnostic(error, diagnostic_format), file=sys.stderr)
        return 1


def print_ast(path: Path, diagnostic_format: str = "text") -> int:
    try:
        source_text = path.read_text(encoding="utf-8")
        tree = compile_source(source_text, str(path))
    except OSError as error:
        print(f"zzj: cannot read {path}: {error}", file=sys.stderr)
        return 2
    except ZZJError as error:
        print(render_diagnostic(error, diagnostic_format), file=sys.stderr)
        return 1
    pprint.pp(tree, width=100, sort_dicts=False)
    return 0


def repl(diagnostic_format: str = "text") -> int:
    interpreter = Interpreter("<repl>")
    print("ZZJ 0.1 REPL. Press Ctrl-Z/Ctrl-D to exit.")
    submission = 0
    while True:
        try:
            source_text = input("zzj> ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not source_text.strip():
            continue
        try:
            submission += 1
            result = run_source(source_text, f"<repl:{submission}>", interpreter)
            if result is not None:
                print(interpreter.stringify(result))
        except ZZJError as error:
            print(render_diagnostic(error, diagnostic_format), file=sys.stderr)


def debug_file(arguments):
    from .debugger import Debugger, DebugQuit
    from .compiler import Compiler
    from .bytecode import disassemble
    try:
        text = arguments.file.read_text(encoding="utf-8")
        if arguments.command == "dis":
            print(disassemble(Compiler().compile(compile_source(text, str(arguments.file)))))
            return 0
        controller = Debugger(interactive=arguments.command == "debug")
        commands = None
        if arguments.commands:
            commands = arguments.commands.open(encoding="utf-8")
            def command_input(prompt):
                line = commands.readline()
                if not line:
                    raise EOFError()
                return line.rstrip("\n")
            controller.input = command_input
        runtime = Interpreter(str(arguments.file))
        runtime.debugger = controller
        if arguments.data_dir:
            runtime.data_root = arguments.data_dir.resolve()
        try:
            run_source(text, str(arguments.file), runtime)
            print("Program completed.", file=sys.stderr)
        except DebugQuit:
            print("Debug session ended.", file=sys.stderr)
        finally:
            if arguments.trace:
                controller.save(arguments.trace)
            if commands:
                commands.close()
        return 0
    except OSError as error:
        print(f"zzj: {error}", file=sys.stderr)
        return 2
    except ZZJError as error:
        print(render_diagnostic(error), file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zzj", description="ZZJ language interpreter")
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run", help="run a ZZJ source file")
    run_parser.add_argument("file", type=Path)
    run_parser.add_argument("--data-dir", type=Path)
    run_parser.add_argument("--engine", choices=("ast", "vm"), default="ast")
    ast_parser = subparsers.add_parser("ast", help="print a source file's AST")
    ast_parser.add_argument("file", type=Path)
    replay_parser = subparsers.add_parser("replay", help="inspect a saved execution event")
    replay_parser.add_argument("file", type=Path)
    replay_parser.add_argument("--event", type=int, default=0)
    repl_parser = subparsers.add_parser("repl", help="start an interactive prompt")
    for command in (run_parser, ast_parser, repl_parser):
        command.add_argument("--diagnostic-format", choices=("text", "json"), default="text")
    for name in ("debug", "trace", "dis"):
        command = subparsers.add_parser(name)
        command.add_argument("file", type=Path)
        if name != "dis":
            command.add_argument("--commands", type=Path)
            command.add_argument("--trace", type=Path, required=name == "trace")
            command.add_argument("--data-dir", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    if arguments.command == "replay":
        import json
        try:
            events = json.loads(arguments.file.read_text(encoding="utf-8"))
            if arguments.event < 0:
                raise IndexError()
            print(json.dumps(events[arguments.event], ensure_ascii=True, indent=2))
            return 0
        except (OSError, ValueError, IndexError, TypeError) as error:
            print(f"zzj: cannot replay event: {error}", file=sys.stderr)
            return 2
    if arguments.command == "run":
        return run_file(arguments.file, arguments.diagnostic_format, arguments.data_dir, arguments.engine)
    if arguments.command == "ast":
        return print_ast(arguments.file, arguments.diagnostic_format)
    if arguments.command in ("debug", "trace", "dis"):
        return debug_file(arguments)
    return repl(arguments.diagnostic_format)


if __name__ == "__main__":
    raise SystemExit(main())
