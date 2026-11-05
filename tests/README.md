# ZZJ 黑盒测试集

每个功能和错误场景由 `cases/` 中的 ZZJ 源程序触发。`manifest.json` 声明标准输入、预期标准输出、预期退出码以及标准错误必须包含的文本。Python 驱动器不访问解释器内部对象，只通过公开命令行执行程序。

运行全部测试：

```powershell
python tests/run_all.py
```

全部通过时退出码为 `0`；任一失败时打印差异并返回 `1`。


扩展专项回归：

- python tests/test_diagnostics.py
- python tests/test_storage.py
- python tests/test_modules.py

存储和模块测试使用隔离临时目录；应用演示同样隔离实际用户数据。

序列扩展测试：`python tests/test_sequences.py`（7 项）。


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
