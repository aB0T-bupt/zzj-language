"""Command-line interface for the ZZJ interpreter."""

from __future__ import annotations

import argparse
import pprint
import sys
from pathlib import Path
from typing import Sequence

from .errors import ZZJError
from .interpreter import Interpreter
from .lexer import Lexer
from .parser import Parser


def compile_source(source_text: str, source_name: str):
    tokens = Lexer(source_text, source_name).scan_tokens()
    return Parser(tokens, source_name).parse()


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
    return runtime.interpret(program)


def run_file(path: Path) -> int:
    try:
        source_text = path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"zzj: cannot read {path}: {error}", file=sys.stderr)
        return 2
    try:
        run_source(source_text, str(path))
        return 0
    except ZZJError as error:
        print(error, file=sys.stderr)
        return 1


def print_ast(path: Path) -> int:
    try:
        source_text = path.read_text(encoding="utf-8")
        tree = compile_source(source_text, str(path))
    except OSError as error:
        print(f"zzj: cannot read {path}: {error}", file=sys.stderr)
        return 2
    except ZZJError as error:
        print(error, file=sys.stderr)
        return 1
    pprint.pp(tree, width=100, sort_dicts=False)
    return 0


def repl() -> int:
    interpreter = Interpreter("<repl>")
    print("ZZJ 0.1 REPL. Press Ctrl-Z/Ctrl-D to exit.")
    while True:
        try:
            source_text = input("zzj> ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not source_text.strip():
            continue
        try:
            result = run_source(source_text, "<repl>", interpreter)
            if result is not None:
                print(interpreter.stringify(result))
        except ZZJError as error:
            print(error, file=sys.stderr)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zzj", description="ZZJ language interpreter")
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run", help="run a ZZJ source file")
    run_parser.add_argument("file", type=Path)
    ast_parser = subparsers.add_parser("ast", help="print a source file's AST")
    ast_parser.add_argument("file", type=Path)
    subparsers.add_parser("repl", help="start an interactive prompt")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    if arguments.command == "run":
        return run_file(arguments.file)
    if arguments.command == "ast":
        return print_ast(arguments.file)
    return repl()


if __name__ == "__main__":
    raise SystemExit(main())
