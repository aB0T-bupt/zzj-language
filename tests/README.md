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
