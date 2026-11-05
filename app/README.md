# ZZJ Task Desk

Task Desk 是使用 ZZJ 语言编写的交互式终端任务管理器。它使用结构数组保存任务，支持新增、查看、完成、重开、删除、编辑、按状态/优先级筛选、详情查询和统计。

运行：

```powershell
python zzj.py run app/main.zzj
```

可重复演示：

```powershell
python app/run_demo.py
```

`run_demo.py` 使用 `demo-input.txt` 驱动完整程序，核对关键输出并保留真实退出码。主程序对空标题、无效优先级、未知菜单项和不存在的任务编号给出提示，不会因这些输入直接越界。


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
