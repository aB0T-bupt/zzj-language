# 系统介绍 PPT

本目录保存阶段 A–E 的课程答辩演示文稿、生成脚本与视觉素材。

## 交付文件

- `output/ZZJ语言课程答辩-阶段A-E.pptx`：14 页、16:9 的正式答辩版本。
- `build/build_deck.mjs`：基于 `@oai/artifact-tool` 的可复现生成脚本。
- `assets/`：使用 ImageGen 生成的背景和配图。

## 内容依据

演示数据来自当前仓库的实现、测试和性能测量：24/24 黑盒测试通过；端到端中位耗时为 ZZJ 224.535 ms、Python 42.639 ms，倍数为 5.27×；Task Desk 示例为 385 行有效 ZZJ 代码。

## 视觉素材

- `cover-interpreter.png`：深海军蓝的解释器数据流主视觉，预留左侧标题空间。
- `ai-collaboration.png`：AI Agent 与代码资产协作的抽象科技场景，预留右侧说明空间。
- `task-desk.png`：终端与任务清单融合的产品插画，预留左侧文字空间。

三张图均为本项目定制生成，不含第三方标识或水印。
