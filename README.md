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
