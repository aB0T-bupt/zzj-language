"""Reproducible process-level benchmark for ZZJ and equivalent Python code."""

from __future__ import annotations

import json
import os
import platform
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS = Path(__file__).resolve().parent
RESULTS = BENCHMARKS / "results"
REPORT = ROOT / "docs" / "性能测试报告.md"
# Warmup runs check equivalent output and are excluded from the timing summary.
WARMUPS = 3
RUNS = 10


COMMANDS = {
    "ZZJ": [sys.executable, str(ROOT / "zzj.py"), "run", str(BENCHMARKS / "benchmark.zzj")],
    "Python": [sys.executable, str(BENCHMARKS / "benchmark.py")],
}


def execute(command: list[str]) -> tuple[float, str]:
    started = time.perf_counter_ns()
    result = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        timeout=60,
        check=False,
    )
    elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
    if result.returncode != 0:
        raise RuntimeError(
            f"command failed ({result.returncode}): {' '.join(command)}\n{result.stderr}"
        )
    return elapsed_ms, result.stdout.strip()


def summary(samples: list[float]) -> dict[str, float]:
    return {
        "mean_ms": statistics.mean(samples),
        "median_ms": statistics.median(samples),
        "stdev_ms": statistics.stdev(samples) if len(samples) > 1 else 0.0,
        "min_ms": min(samples),
        "max_ms": max(samples),
    }


def git_revision() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def write_report(payload: dict) -> None:
    zzj = payload["summary"]["ZZJ"]
    python = payload["summary"]["Python"]
    ratio = zzj["median_ms"] / python["median_ms"]
    text = f"""# ZZJ 语言性能测试报告

## 1. 测试目标

比较 ZZJ 树遍历解释器与 Python 在相同算法、相同输入规模下的端到端进程耗时。本测试用于量化当前实现的性能特征，不以超过 Python 为目标。

## 2. 公平性与方法

- 任务：使用相同的试除法统计 `2..1200` 的素数数量与总和。
- 两份程序均使用显式 `while` 循环和 `%`，不调用素数相关库函数。
- 两种实现各预热 {payload['warmups']} 次，随后交替执行 {payload['runs']} 次。
- 驱动器在独立进程外使用 `perf_counter_ns` 计时，因此包含解释器/运行时启动、解析与执行成本。
- 每次输出均与另一实现比对；本次共同结果为 `{payload['output']}`。

## 3. 测试环境

| 项目 | 值 |
|---|---|
| 测试时间 | {payload['timestamp']} |
| 操作系统 | {payload['environment']['platform']} |
| 机器架构/处理器 | {payload['environment']['machine']} / {payload['environment']['processor']} |
| Python | {payload['environment']['python']} |
| Git 提交 | `{payload['git_revision']}` |

## 4. 结果

| 实现 | 平均值 (ms) | 中位数 (ms) | 标准差 (ms) | 最小值 (ms) | 最大值 (ms) |
|---|---:|---:|---:|---:|---:|
| ZZJ | {zzj['mean_ms']:.3f} | {zzj['median_ms']:.3f} | {zzj['stdev_ms']:.3f} | {zzj['min_ms']:.3f} | {zzj['max_ms']:.3f} |
| Python | {python['mean_ms']:.3f} | {python['median_ms']:.3f} | {python['stdev_ms']:.3f} | {python['min_ms']:.3f} | {python['max_ms']:.3f} |

按中位数计算，ZZJ 端到端耗时约为 Python 的 **{ratio:.2f} 倍**。

## 5. 分析

ZZJ 当前采用 Python 实现的树遍历解释器。每次循环迭代都需要访问 AST 节点、执行动态类型检查、查询环境链，并通过 Python 方法分派完成运算，因此比直接执行已编译的 Python 字节码有更高开销。进程启动与源码词法/语法分析也计入结果，但两者都使用同一 Python 可执行文件启动，ZZJ 额外承担了解析自身源文件的成本。

可行的后续优化包括：预先解析后重复执行以分离启动成本、对局部变量使用槽位寻址、把 AST 编译为字节码、减少热循环中的对象创建。优化前应继续以相同输出和黑盒测试作为正确性门禁。

## 6. 可复现性

执行 `python benchmarks/run_benchmark.py` 会重新生成本报告和 `benchmarks/results/latest.json`。原始 JSON 保存所有单次毫秒数据，不应手工修改统计数字。
"""
    REPORT.write_text(text, encoding="utf-8")


def main() -> int:
    expected_output: str | None = None
    for name, command in COMMANDS.items():
        for _ in range(WARMUPS):
            _, output = execute(command)
            if expected_output is None:
                expected_output = output
            elif output != expected_output:
                raise RuntimeError(f"output mismatch during warmup: {name} produced {output!r}")

    samples: dict[str, list[float]] = {name: [] for name in COMMANDS}
    for run_index in range(RUNS):
        order = list(COMMANDS)
        if run_index % 2:
            order.reverse()
        for name in order:
            elapsed_ms, output = execute(COMMANDS[name])
            if output != expected_output:
                raise RuntimeError(f"output mismatch: {name} produced {output!r}")
            samples[name].append(elapsed_ms)
            print(f"{name:6} run {run_index + 1:02}: {elapsed_ms:9.3f} ms")

    payload = {
        "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
        "git_revision": git_revision(),
        "warmups": WARMUPS,
        "runs": RUNS,
        "output": expected_output,
        "environment": {
            "platform": platform.platform(),
            "machine": platform.machine() or "unknown",
            "processor": platform.processor() or "unknown",
            "python": platform.python_version(),
        },
        "samples_ms": samples,
        "summary": {name: summary(values) for name, values in samples.items()},
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "latest.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_report(payload)
    ratio = payload["summary"]["ZZJ"]["median_ms"] / payload["summary"]["Python"]["median_ms"]
    print(f"verified output: {expected_output}")
    print(f"median ratio ZZJ/Python: {ratio:.2f}x")
    print(f"raw data: {RESULTS / 'latest.json'}")
    print(f"report: {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
