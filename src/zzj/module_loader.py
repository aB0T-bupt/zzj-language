"""Per-session module isolation, live exports and dependency cache."""
from dataclasses import dataclass
from pathlib import Path

from .environment import Environment
from .errors import RuntimeZZJError


@dataclass
class ModuleValue:
    path: Path
    environment: Environment
    exports: set[str]

    def get(self, token):
        if token.lexeme not in self.exports:
            raise RuntimeZZJError.at_token(token, f"module has no exported member '{token.lexeme}'", str(self.path))
        return self.environment.values[token.lexeme]


class ModuleLoader:
    def __init__(self):
        self.cache: dict[Path, ModuleValue] = {}
        self.loading: list[Path] = []

    def load(self, runtime, token):
        # Local import avoids CLI/interpreter initialization cycles.
        from .cli import compile_source

        def fail(message):
            raise RuntimeZZJError.at_token(token, message, runtime.source_name)

        source = token.source.name if token.source else runtime.source_name
        base = runtime.session_directory if source.startswith("<") else Path(source).resolve().parent
        try:
            path = (base / token.literal).resolve()
        except (OSError, ValueError) as error:
            fail(f"invalid module path: {error}")
        if path.suffix.lower() != ".zzj":
            fail("module path must use .zzj extension")
        # The active import chain detects cycles; only initialized modules enter the cache.
        if path in self.loading:
            fail("circular import: " + " -> ".join(str(p) for p in [*self.loading, path]))
        if path in self.cache:
            return self.cache[path]
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError, ValueError) as error:
            fail(f"cannot load module {path}: {error}")
        self.loading.append(path)
        previous = runtime.environment, runtime.source_name, runtime.exports
        # Module globals inherit built-ins without sharing the importer's bindings.
        environment = Environment(str(path), runtime.builtin_environment)
        module = ModuleValue(path, environment, set())
        try:
            program = compile_source(text, str(path))
            runtime.environment, runtime.source_name, runtime.exports = environment, str(path), module.exports
            runtime.interpret(program)
            self.cache[path] = module
            return module
        finally:
            runtime.environment, runtime.source_name, runtime.exports = previous
            self.loading.pop()
