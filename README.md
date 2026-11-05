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

阶段 A-E 已完成：语言规格已冻结，解释器可执行全部要求功能，24 项黑盒测试通过，性能测试可重复运行，开发指南与 Agent skill 已验证，Task Desk 应用包含 385 行有效 ZZJ 代码。系统介绍 PPT 已生成；现场答辩演练仍待完成。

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
