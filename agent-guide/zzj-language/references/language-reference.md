# ZZJ language reference

Run programs from the repository root with `python zzj.py run file.zzj`.

## Values and syntax

- Integers: `42`; strings: `"text"`; booleans: `true`, `false`; empty value: `null`.
- Arrays: `[1, 2]`; read/write with `items[index]`.
- Records: `@{name: "A"}`; read/write with `record.name`.
- Declare using `let name = expression`; assign using `name = expression`.
- Define using `fun name(parameters) { ... }`; every explicit `return` needs an expression.
- Control flow: `if condition { ... } else { ... }` and `while condition { ... }`.
- Loop control: `break`, `continue`. Comments: `//` and nested `/* ... */`.

Operators from high to low: call/index/member, unary `- ! not`, `* / %`, `+ -`, comparisons, equality, `and`, `or`, assignment. `and` and `or` short-circuit. Only `false` and `null` are falsey.

## Built-ins

`say(value)`, `ask(prompt)`, `len(value)`, `push(array, value)`, `pop(array)`, `remove(array, index)`, `str(value)`, `int(value)`, `type(value)`, and `clock()`.

`+` accepts two integers or two strings; convert other values using `str`. Array indexes must be non-negative integers in range. Duplicate declarations in one scope, missing record fields, wrong argument counts, and invalid conversions are runtime errors.

## Validation

Use `python zzj.py ast file.zzj` to inspect parsing. Use `python tests/run_all.py` after interpreter changes. A successful program returns exit code 0; language errors return 1 with source line and column and must not expose a Python traceback.
