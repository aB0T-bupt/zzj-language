# 05 for-in、range 与字符串标准库

## 目标与范围

减少 Task Desk 中手动维护索引和字符串处理的重复代码，体现语言设计如何改善实际程序。首版提供 for-in、整数 range 和六个字符串工具；浮点数、列表推导、迭代器协议另行设计。

## 拟定语法

```text
for task in tasks {
    if task.done { continue }
    say(task.title)
}
for i in range(0, 10, 2) { say(i) }
let words = split(trim("  hello ZZJ  "), " ")
say(join(words, "-"))
```

for 的 EBNF：`forStmt = "for", IDENTIFIER, "in", expression, block`。

语义约定：

- iterable 只求值一次；首版接受数组与字符串，结构不隐式迭代。
- 数组迭代使用进入循环时的浅快照；追加/删除不改变本轮遍历次序，但元素为结构时字段修改仍共享。
- 每次迭代创建独立循环变量绑定，循环外不可见；闭包捕获各自迭代值，避免所有闭包最终指向同一计数器。
- break/continue 作用于最近循环；函数边界内不得继承外层循环上下文。
- 字符串迭代按 Unicode 码点，行为与已有字符串索引保持一致，不宣称按用户感知字符切分。

## 标准库接口

| 接口 | 语义 |
|---|---|
| range(stop) / range(start, stop) / range(start, stop, step) | 返回整数数组，终点不含，默认 start=0、step=1；step=0 报错 |
| trim(text) | 去除首尾空白 |
| split(text, separator) | 按非空分隔串拆分，保留产生的空项；空分隔串报错 |
| join(parts, separator) | parts 必须为纯字符串数组 |
| contains(text, part) | 判断是否含子串，空子串返回 true |
| replace(text, old, new) | 替换全部匹配，old 为空时报错 |
| lower(text) | Unicode 小写转换 |

range 首版物化数组，设置明确上限（建议 100000 项，可配置）；在分配前用整数算法计算长度并检查。该接口不适合超大数值循环，性能基准仍保留 while，避免把数组构造成本混入 VM 对比。

## 实现步骤

1. token.py 增加 FOR/IN，parser.py 解析 ForStmt 并复用循环合法性检查，ast_nodes.py 保存变量 Token、可迭代表达式与循环体。
2. interpreter.py 直接执行 ForStmt，逐次创建环境并处理控制流。相比简单改写成 while，可避免 continue 跳过索引递增以及内部变量泄漏。
3. builtins.py 或新增 string_builtins.py 实现接口，复用 NativeFunction 的参数范围；拒绝把 bool 当作 range 整数参数。
4. 用 for 重构只读列表展示和统计；删除操作若依赖原索引，继续使用 while 或先记录目标 ID，不机械替换所有循环。
5. 将“字符串搜索任务标题”作为应用新增功能，实际使用 contains/trim/lower。

## 测试与验收

覆盖空数组、嵌套循环、提前退出、函数 return、不可迭代值、遍历中修改数组以及闭包捕获。range 覆盖正负步长、反向空区间、零步长、参数类型和分配上限。

字符串覆盖中文、空串、多字符分隔符、连续分隔符、非法参数；验证重构前后相同输入得到相同应用结果。新增搜索验证大小写和空白处理。

现场展示同一段列表代码重构前后的可读性，再运行任务搜索及循环示例。通过标准：语义边界明确、新旧测试通过、应用更简洁且仍满足代码行数要求。

## 时间与风险

预计 2–3 人日。主要风险是迭代时修改、闭包捕获与新关键字兼容；新关键字会使既有同名标识符失效，需扫描项目并在语法版本说明中记录。
