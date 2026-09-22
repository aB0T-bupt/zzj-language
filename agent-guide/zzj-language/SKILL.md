---
name: zzj-language
description: Write, modify, run, and debug programs for the repository-local ZZJ scripting language. Use for .zzj source code or when a task explicitly targets the ZZJ interpreter; do not apply its syntax rules to other languages.
---

# ZZJ Language

Work against the repository's `zzj.py` reference interpreter. Before coding, read [references/language-reference.md](references/language-reference.md) for the supported syntax and built-ins.

## Workflow

1. Model collections as arrays and records as `@{...}` values. Split repeated behavior into functions.
2. Use only the constructs in the reference. Do not invent `for`, imports, exceptions, classes, single-quoted strings, or implicit string conversion.
3. Run every created or modified program with `python zzj.py run <path>` from the repository root.
4. If the interpreter or grammar changed, run `python tests/run_all.py` and require all cases to pass.
5. State the actual validation command and result. Never infer success from inspection alone.

For interactive applications, compare menu and identifier input as strings when possible; `int()` raises a runtime error for invalid text and the language has no exception handling.
