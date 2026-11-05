# 示例程序

本目录将保存语言功能导览及其他可运行的 ZZJ 示例。

`sequence_tour.zzj`：for-in、range、循环闭包和字符串工具。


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
