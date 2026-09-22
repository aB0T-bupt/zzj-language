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
