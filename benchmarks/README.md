# 性能测试

`benchmark.zzj` 与 `benchmark.py` 使用相同的试除法统计 2 到 1200 之间的素数数量及总和。两边都手写相同循环，不调用素数库或批处理函数。

运行完整测试：

```powershell
python benchmarks/run_benchmark.py
```

驱动器先对两种程序各预热 3 次，再交替执行 10 次。每次使用独立进程并统计总进程耗时；输出不一致或进程失败会立即中止。原始数据写入 `benchmarks/results/latest.json`，统计结论写入 `docs/性能测试报告.md`。
