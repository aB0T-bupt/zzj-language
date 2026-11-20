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

存储和模块测试、应用演示默认在系统临时目录下为每次运行创建独立子目录。将 `ZZJ_TEST_TMPDIR` 设为已有的可写目录，可以指定这些子目录的父目录。完整验收按引擎输出各组通过数和失败信息，并在任一分组失败时返回非零退出码。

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
完整验收还包含图形验收台集成测试。debug/trace 和图形源码步进使用 AST，VM 支持运行、反汇编和结构查看。

`python tests/test_engine_parity.py` 运行 CLI 双引擎对照，并纳入完整验收。每组使用同一入口源码和独立的数据目录，对比退出码、标准输出、JSON 诊断和最终文件内容。用例覆盖迭代闭包、循环跳转、模块初始化失败、结构字段求值顺序和文件写入失败。
