# 性能测试

`benchmark.zzj` 与 `benchmark.py` 使用相同的试除法统计 2 到 1200 之间的素数数量及总和。两边都手写相同循环，不调用素数库或批处理函数。

运行完整测试：

```powershell
python benchmarks/run_benchmark.py
```

驱动器先对两种程序各预热 3 次，再交替执行 10 次。每次使用独立进程并统计总进程耗时；输出不一致或进程失败会立即中止。原始数据写入 `benchmarks/results/latest.json`，统计结论写入 `docs/性能测试报告.md`。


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
