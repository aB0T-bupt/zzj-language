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


## for-in 与序列工具（2026-11-05）

```text
for task in tasks { say(task.title) }
for i in range(0, 10, 2) { say(i) }
say(join(split(trim("  hello ZZJ  "), " "), "-"))
```

语法：`forStmt = "for", IDENTIFIER, "in", expression, block`。
for/in 成为保留字。for 接受数组或字符串，可迭代表达式只求值一次；数组以进入循环时的
浅快照遍历，增删不改变本轮成员和次序，结构元素的字段修改仍共享。
每次迭代创建独立变量绑定，循环外不可见，闭包捕获各自迭代值。
支持 break/continue/return；嵌套函数不能使用调用者循环的 break/continue。
字符串按 Unicode 码点遍历，不按复杂字素簇切分。

| 接口 | 规则 |
|---|---|
| range(stop) / range(start, stop) / range(start, stop, step) | 整数数组，终点不含；默认 start=0、step=1；支持负步长 |
| trim(text) | 去除首尾 Unicode 空白 |
| split(text, separator) | 显式非空分隔串，保留产生的空项 |
| join(parts, separator) | 连接纯字符串数组 |
| contains(text, part) | 子串判断，空子串返回 true |
| replace(text, old, new) | 替换所有匹配，old 不得为空 |
| lower(text) | Unicode 小写转换 |

range 拒绝 bool、非整数、零步长；分配前检查最多 100000 项。
上限目前为 sequence_builtins.py 中的 MAX_RANGE_ITEMS 常量，未提供 CLI 配置。
其他接口严格检查参数，不做隐式字符串转换，错误带源码位置。

Task Desk 菜单 12 支持标题子串搜索：忽略大小写与首尾空白，拒绝空关键词。
列表、筛选、统计已使用 for-in；需要索引的查找保留 while。
示例：`python zzj.py run examples/sequence_tour.zzj`。
专项测试：`python tests/test_sequences.py`（7 项）；应用演示覆盖真实搜索菜单流程。
当前应用总有效 ZZJ 代码为 477 行。
