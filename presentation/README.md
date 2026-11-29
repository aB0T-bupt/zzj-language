# 系统介绍 PPT

本目录保存阶段 A–E 的课程答辩演示文稿、生成脚本与视觉素材。

## 交付文件

- `output/ZZJ语言课程答辩-现场验收版.pptx`：14 页、16:9，用于现场验收与提交。
- `output/ZZJ语言课程答辩-阶段A-E.pptx`：阶段 A–E 的历史版本。
- `build/build_deck.mjs`：基于 `@oai/artifact-tool` 的可复现生成脚本。
- `assets/`：使用 ImageGen 生成的背景和配图。

## 内容依据

提交 `419db01` 的 Windows 完整验收通过 129 项测试及 AST、VM 两次应用演示，0 组失败。Task Desk 包含 477 行有效 ZZJ 代码。第 9 页保留原始端到端性能基线，双引擎对照见[双引擎性能报告](../docs/双引擎性能报告.md)。答辩操作见[图形验收台使用指南](../docs/图形验收台使用指南.md)。

从仓库根目录运行 `node presentation/build/build_deck.mjs` 可重新生成文件。用 `ZZJ_PRESENTATION_SKILL` 指定演示文稿技能目录，并用 `RUNTIME_NODE_MODULES` 指定验证器使用的依赖目录。若 Node 无法通过包名解析 Artifact Tool，可用 `ZZJ_ARTIFACT_TOOL` 指定模块文件。验证器默认使用 `python`，可用 `ZZJ_PRESENTATION_PYTHON` 指定解释器。

## 视觉素材

- `cover-interpreter.png`：深海军蓝的解释器数据流主视觉，预留左侧标题空间。
- `ai-collaboration.png`：AI Agent 与代码资产协作的抽象科技场景，预留右侧说明空间。
- `task-desk.png`：终端与任务清单融合的产品插画，预留左侧文字空间。

三张图均为本项目定制生成，不含第三方标识或水印。
