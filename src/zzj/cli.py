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


def run_file(path: Path, diagnostic_format: str = "text", data_dir: Path | None = None) -> int:
    try:
        source_text = path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"zzj: cannot read {path}: {error}", file=sys.stderr)
        return 2
    try:
        runtime = Interpreter(str(path))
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zzj", description="ZZJ language interpreter")
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run", help="run a ZZJ source file")
    run_parser.add_argument("file", type=Path)
    run_parser.add_argument("--data-dir", type=Path)
    ast_parser = subparsers.add_parser("ast", help="print a source file's AST")
    ast_parser.add_argument("file", type=Path)
    repl_parser = subparsers.add_parser("repl", help="start an interactive prompt")
    for command in (run_parser, ast_parser, repl_parser):
        command.add_argument("--diagnostic-format", choices=("text", "json"), default="text")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    if arguments.command == "run":
        return run_file(arguments.file, arguments.diagnostic_format, arguments.data_dir)
    if arguments.command == "ast":
        return print_ast(arguments.file, arguments.diagnostic_format)
    return repl(arguments.diagnostic_format)


if __name__ == "__main__":
    raise SystemExit(main())
