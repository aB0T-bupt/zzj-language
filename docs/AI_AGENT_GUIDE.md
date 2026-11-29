# 面向编程 Agent 的 ZZJ 开发指南

## 任务目标

当用户要求编写或修改 ZZJ 程序时，生成可由本仓库参考解释器实际执行的 `.zzj` 文件。不要把 ZZJ 当作 JavaScript、Python 或 C 的别名，也不要使用规格中不存在的语法来补全意图。

## 工作流程

1. 阅读 `docs/语法规则.md`；若只需快速编程，也可加载 `agent-guide/zzj-language/SKILL.md` 及其语言参考。
2. 先确定输入、输出、数据结构和异常输入行为，再写代码。
3. 使用数组保存集合，使用 `@{...}` 保存记录，将重复逻辑拆为函数。
4. 生成后必须执行 `python zzj.py run <file>`，不能只凭目测声称可运行。
5. 修改解释器或语言特性后，必须执行 `python tests/run_all.py`。
6. 报告实际命令、退出码与关键输出；不得编造测试或性能数据。

## 受支持的核心语法

```text
let value = 1
let items = [1, 2]
let record = @{name: "demo", active: true}

fun add(a, b) { return a + b }

if value > 0 {
    say("positive")
} else {
    say("other")
}

while value < 10 {
    value = value + 1
}
```

支持变量、数组索引和结构字段赋值，以及分支、`while`、`for-in`、递归和闭包。`import` 和 `export` 只允许在文件顶层。ZZJ 没有 C 风格的 `for`、类、异常处理、浮点数、字典下标、字符串切片或用户自定义运算符。

## 生成代码时的硬约束

- 结构字面量必须以 `@{` 开头。
- 字符串只用双引号；换行和引号必须转义。
- 字符串与非字符串拼接前调用 `str()`。
- 数组索引必须是从零开始且位于范围内的整数。
- `return` 始终带值；无业务返回值时使用 `return null`。
- 使用语言规格中列出的内置函数，包括 `say`、`ask`、`len`、`push`、`str`，以及本文下方的序列、文件和 JSON 接口。
- 交互程序应优先比较原始输入字符串，以免无法捕获 `int()` 转换错误。
- `0` 和 `""` 均为真，判空应显式使用 `len(text) == 0`。

## 可复制模式

### 遍历与模块的正反例

`loop.zzj` 遍历整数序列。运行后按行输出 `0`、`1`、`2`，因为 `range(3)` 的终点不包含在结果中。

```text
for i in range(3) {
    say(i)
}
```

`for i of range(3) { say(i) }` 会导致语法错误。循环变量之后必须是关键字 `in`。

将以下两个文件放在同一目录。执行 `main.zzj`，预期输出 `5`。

```text
// math.zzj
export fun add(a, b) { return a + b }
```

```text
// main.zzj
import "./math.zzj" as math
say(math.add(2, 3))
```

`if true { import "./math.zzj" as math }` 会导致语法错误。请把导入移到文件顶层，在条件块里调用已导入的函数。

### 交互程序

安全查找结构数组：

```text
fun find_by_id(items, id_text) {
    let index = 0
    while index < len(items) {
        if str(items[index].id) == id_text { return index }
        index = index + 1
    }
    return -1
}
```

验证非空输入：

```text
fun read_nonempty(prompt) {
    let value = ask(prompt)
    while len(value) == 0 {
        say("Input cannot be empty.")
        value = ask(prompt)
    }
    return value
}
```

遍历数组时删除元素后不要立即递增索引，否则会跳过移动过来的元素。通过 `remove(array, index)` 删除；它返回被删除的值。

## 验证清单

- [ ] 文件编码为 UTF-8，扩展名为 `.zzj`。
- [ ] 只使用已定义语法和内置函数。
- [ ] 所有路径至少实际运行一次。
- [ ] 错误输入不会导致不必要的越界或类型错误。
- [ ] 修改语言实现后 24 项黑盒测试全部通过。
- [ ] 输出中没有 Python traceback。

本指南的可加载 skill 版本位于 `agent-guide/zzj-language/`。


## 错误诊断扩展（2026-11-05）

运行出错时保留原有诊断首行，并增加源码、箭头和 ZZJ 函数调用栈。
JSON 模式使用 `python zzj.py run file.zzj --diagnostic-format json`；
`ast`、`repl` 同样支持此参数。JSON 包含 code、message、source、line、column、frames；
当前 code 对应错误类别，尚未细分为每一种错误的独立编号。

Token 保存不可变源码快照，因此跨次 REPL 定义的函数仍能指向定义时的源码。
REPL 输入按 `<repl:序号>` 区分。函数错误的调用栈按最近调用优先显示，
递归深度溢出转换为 ZZJ RuntimeError。制表符按四列展开，中文宽字符参与箭头计算；
复杂 emoji/字素组合的终端显示宽度可能存在差异。当前箭头定位起始位置，未实现整段高亮。

验证命令：`python tests/test_diagnostics.py`（6 项专项测试）。
原有黑盒测试仍执行 `python tests/run_all.py`。


## 文件、JSON 与持久化（2026-11-05）

新增 `read_text(path)`、`write_text(path, text)`、`json_parse(text)`、
`json_stringify(value)`，统一返回 `@{ok, value, code, error}`。
类型或参数个数错误抛出运行时错误；文件/数据错误通过 Result 返回。
`has_field(record, key)` 可安全检查结构字段，返回布尔值。

文本采用 UTF-8。相对路径以入口脚本目录为基准，可用
`python zzj.py run app/main.zzj --data-dir DIRECTORY` 覆盖数据目录，目录须已存在。
写入在同目录使用临时文件后替换目标；失败不截断原文件，不承诺完全抗断电。
这些接口提供普通本地文件访问，不是脚本沙箱。

JSON 支持整数、字符串、布尔、null、数组和结构；拒绝浮点、非有限数、
重复键、函数、循环引用和超过 100 层的嵌套。失败 code 为 NOT_FOUND、IO_ERROR
或 INVALID_JSON，成功 code/error 为空字符串。

Task Desk 默认将修改保存到 app/tasks.json，启动时校验版本、字段、ID 与 next_id。
无文件时初始化示例任务；损坏数据默认保留，输入 RESET 后先写时间戳备份再重建。
保存失败会显示 Unsaved changes，退出时可重试或明确输入 DISCARD 放弃。
应用不支持多进程同时编辑同一数据文件。

验证：`python tests/test_storage.py`（8 项），`python app/run_demo.py` 使用隔离临时目录，
不修改真实任务数据；当前应用为 464 行有效 ZZJ 代码。


## 模块系统（2026-11-05）

```text
// lib/math.zzj
export fun add(a, b) { return a + b }
export let version = 1

// main.zzj
import "./lib/math.zzj" as math
say(math.add(2, 3))
```

语法：`import STRING as IDENTIFIER`，`export fun ...`，`export let ...`。
import/export 只允许在文件顶层；只加载 .zzj 源文件。
导入路径相对发出导入的文件，REPL 相对会话启动目录；与数据目录参数无关。
每个模块有独立环境，只继承标准内置函数，不能读取入口文件的变量。
模块以 `type(value) == "module"` 识别；成员仅能访问显式导出的名字，
读取实时绑定，禁止外部重绑定，导出的数组/结构仍可按引用修改。
规范化绝对路径作为缓存键，同一会话只初始化一次；重启进程清空缓存。
循环导入明确拒绝并显示依赖链；失败的模块不进入缓存，可在修正后重试。
加载失败时已经产生的输出/文件副作用不会回滚，已成功加载的其他依赖保留缓存。
`ast` 仅解析当前文件，不执行或加载依赖。import/as/export 成为保留字。

Task Desk 入口为 app/main.zzj，app/lib/task.zzj 管理任务模型，
storage.zzj 管理校验与保存，ui.zzj 管理交互流程；总有效 ZZJ 行数为 468。
数据默认仍位于 app/tasks.json，模块位置不改变入口数据目录。
专项验证：`python tests/test_modules.py`（8 项）。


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


## 调试器与 VM（2026-11-05）

已支持终端单步调试、断点、作用域/调用栈查看、JSON 记录与回放，以及独立字节码执行引擎。

```powershell
python zzj.py debug examples/debug_tour.zzj
python zzj.py trace examples/debug_tour.zzj --trace test-results/debug-trace.json
python zzj.py replay test-results/debug-trace.json --event 5
python zzj.py run examples/feature_tour.zzj --engine vm
python zzj.py dis examples/debug_tour.zzj
python tests/run_full.py
python benchmarks/compare_engines.py
```

详见 docs/调试器与虚拟机指南.md；性能以 docs/双引擎性能报告.md 为准。
完整验收为 117 项测试与两个引擎的应用演示。debug/trace 使用 AST；VM 未集成源码步进，
终端调试与 JSON 回放为首版范围，网页调试界面和字节码持久化格式尚未提供。
