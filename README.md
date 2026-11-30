# ZZJ Language

ZZJ Language 是“程序设计实践”课程大作业项目，目标是设计并实现一门解释型通用脚本语言及其配套工具。

原始作业要求和实施方案已纳入 `requirements/`，确保设计依据随 Git 历史保存。

## 快速开始

```powershell
python zzj.py run examples/feature_tour.zzj
python zzj.py ast examples/feature_tour.zzj
python zzj.py repl
python tests/run_all.py
python benchmarks/run_benchmark.py
python app/run_demo.py
```

## 当前状态

阶段 A–E 已完成。ZZJ 提供 AST 解释器、字节码 VM、源码调试和离线图形验收台。模块化 Task Desk 应用包含 477 行有效 ZZJ 代码，按非空且非整行注释的源码行计数。2026-11-20 在 Windows 本地运行完整验收，通过 129 项测试和两次应用演示。该总数包含两个引擎各自执行的测试和共享测试。系统介绍 PPT 已生成，现场答辩演练待完成。

完整验收入口为 `python tests/run_full.py`，按组打印执行结果和实际通过数。存储测试、模块测试和应用演示默认使用系统临时目录，也可把 `ZZJ_TEST_TMPDIR` 指向已有的可写目录。GitHub Actions 使用同一入口覆盖 Windows 和 Linux。
- [离线演示步骤](docs/图形验收台使用指南.md)
- [项目改进方案](docs/项目改进方案.md)

## 已完成交付物

- ZZJ 语言语法规则文档
- 可执行 ZZJ 程序的解释器
- 一个命令运行的黑盒测试集
- 与等价 Python 程序对比的性能测试及报告
- 面向开发者和编程 Agent 的开发指南
- 使用 ZZJ 语言实现的不少于 200 行的完整应用
- 开发过程记录
- 系统介绍 PPT（阶段 F 待完成）

## 预定目录

```text
src/zzj/       解释器实现
docs/          语法、开发指南和报告
tests/         黑盒测试集
benchmarks/    ZZJ/Python 性能对比
examples/      语言示例
app/           ZZJ 应用程序
agent-log/     编程 Agent 开发记录
presentation/  系统介绍 PPT
```

## 开发约定

- 使用 Python 3 实现解释器，优先采用标准库。
- 不使用 Python 的 `eval` 或 `exec` 执行 ZZJ 源程序。
- 每项功能通过独立、小粒度提交进入仓库。
- 提交前运行对应测试，不在文档中填写未经实际运行的结果。

语言定义以 `docs/语法规则.md` 为准；开发顺序与验收清单见 `requirements/处理方案.md`。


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


## ZZJ IDE

在仓库根目录运行 `python tools/demo_ui.py --project app` 打开任务管理器项目。也可把 `app` 换成自己的项目目录，省略 `--project` 则浏览整个仓库。编辑器随项目离线提供，启动只需要 Python。

在左侧打开多个文件，通过顶部“运行入口”固定 `main.zzj`。Ctrl+S 保存当前标签，F5 使用 AST 调试，Ctrl+F5 直接运行；选择 VM 后 F5 直接运行。运行前会保存所有已修改标签，保存冲突会显示在控制台并取消启动。点击行号设置断点，暂停时可以单步、检查变量或回放。执行快照只读，点击源码标签可返回编辑。以 `--project app` 启动时，运行数据位于 `app/.zzj-data/`。

维护编辑器时，在 `tools/editor` 下执行 `npm ci` 和 `npm run build` 即可重新生成本地资源。
