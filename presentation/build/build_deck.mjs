import fs from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";
const artifactTool = process.env.ZZJ_ARTIFACT_TOOL;
const { Presentation, PresentationFile } = await import(
  artifactTool ? pathToFileURL(artifactTool).href : "@oai/artifact-tool",
);

const workspaceDir = path.resolve(process.cwd());
const SKILL_DIR = process.env.ZZJ_PRESENTATION_SKILL;
const TMP_ROOT = path.join(workspaceDir, "presentation", "build", ".codex-finalizer");
const FINAL_PPTX = path.join(workspaceDir, "presentation", "output", "ZZJ语言课程答辩-现场验收版.pptx");
const RUNTIME_PYTHON = process.env.ZZJ_PRESENTATION_PYTHON || "python";
if (!SKILL_DIR) throw new Error("Set ZZJ_PRESENTATION_SKILL to the presentation skill directory.");
const { applyPresentationChartFont, finalizePresentation, makeNativeBulletParagraphs } = await import(
  pathToFileURL(path.join(SKILL_DIR, "container_tools", "artifact_tool_utils.mjs")).href,
);

await fs.mkdir(TMP_ROOT, { recursive: true });
const TMP_DIR = await fs.mkdtemp(path.join(TMP_ROOT, "deck-"));
await fs.mkdir(path.dirname(FINAL_PPTX), { recursive: true });

const W = 1280;
const H = 720;
const BG = "#07111F";
const BG2 = "#0B1728";
const WHITE = "#F4F8FC";
const MUTED = "#A8B8CA";
const CYAN = "#38D9E6";
const TEAL = "#18B8A7";
const VIOLET = "#8B7CF6";
const BLUE = "#4CA6FF";
const GREEN = "#51D88A";
const RED = "#FF7B86";
const LINE = "#29425C";
const FONT = "Microsoft YaHei";
const MONO = "Cascadia Mono";

const presentation = Presentation.create({ slideSize: { width: W, height: H } });

const coverBytes = await fs.readFile(path.join(workspaceDir, "presentation", "assets", "cover-interpreter.png"));
const appBytes = await fs.readFile(path.join(workspaceDir, "presentation", "assets", "task-desk.png"));
const aiBytes = await fs.readFile(path.join(workspaceDir, "presentation", "assets", "ai-collaboration.png"));

function addShape(slide, geometry, position, fill = "none", line = { fill: "none", width: 0 }, extra = {}) {
  return slide.shapes.add({ geometry, position, fill, line, ...extra });
}

function addText(slide, text, left, top, width, height, options = {}) {
  const shape = addShape(slide, "textbox", { left, top, width, height }, options.fill ?? "none", options.line ?? { fill: "none", width: 0 }, options.shape ?? {});
  shape.text = text;
  shape.text.style = {
    typeface: options.typeface ?? FONT,
    fontSize: options.fontSize ?? 24,
    bold: options.bold ?? false,
    color: options.color ?? WHITE,
    alignment: options.alignment ?? "left",
    verticalAlignment: options.verticalAlignment ?? "top",
    autoFit: options.autoFit ?? "none",
    wrap: "square",
    insets: options.insets ?? { top: 4, right: 4, bottom: 4, left: 4 },
    lineSpacing: options.lineSpacing ?? 1.0,
  };
  return shape;
}

function addTitle(slide, title, section = "") {
  if (section) addText(slide, section.toUpperCase(), 66, 26, 250, 24, { fontSize: 15, bold: true, color: CYAN });
  addText(slide, title, 64, 52, 1148, 62, { fontSize: 42, bold: true, color: WHITE });
  addShape(slide, "line", { left: 66, top: 122, width: 1148, height: 0 }, "none", { style: "solid", fill: LINE, width: 1 });
}

function addFooter(slide, number) {
  addText(slide, "ZZJ LANGUAGE · 程序设计实践", 64, 688, 420, 18, { fontSize: 13, color: "#70849A" });
  addText(slide, String(number).padStart(2, "0"), 1170, 685, 42, 20, { fontSize: 14, color: "#70849A", alignment: "right" });
}

function addBulletList(slide, items, left, top, width, height, options = {}) {
  const shape = addShape(slide, "textbox", { left, top, width, height }, "none", { fill: "none", width: 0 });
  shape.text = makeNativeBulletParagraphs(items, {
    marginLeftPoints: options.marginLeftPoints ?? 18,
    hangingPoints: options.hangingPoints ?? 9,
    spaceAfterPoints: options.spaceAfterPoints ?? 12,
  });
  shape.text.style = {
    typeface: options.typeface ?? FONT,
    fontSize: options.fontSize ?? 25,
    color: options.color ?? WHITE,
    autoFit: "none",
    wrap: "square",
    insets: { top: 4, right: 4, bottom: 4, left: 4 },
  };
  return shape;
}

function addCode(slide, code, left, top, width, height, options = {}) {
  const box = addText(slide, code, left, top, width, height, {
    typeface: MONO,
    fontSize: options.fontSize ?? 20,
    color: options.color ?? "#D8F7FA",
    fill: options.fill ?? "#0A2030",
    line: { style: "solid", fill: "#2A5368", width: 1 },
    insets: { top: 18, right: 18, bottom: 18, left: 18 },
    shape: { borderRadius: 14, shadow: "shadow-md" },
    lineSpacing: 1.05,
  });
  return box;
}

function addMetric(slide, value, label, left, top, color = CYAN, width = 220) {
  addText(slide, value, left, top, width, 76, { fontSize: 55, bold: true, color });
  addText(slide, label, left, top + 72, width, 44, { fontSize: 20, color: MUTED });
}

function addStage(slide, x, y, w, h, index, label, sublabel, color) {
  const shape = addShape(slide, "roundRect", { left: x, top: y, width: w, height: h }, "#10263A", { style: "solid", fill: color, width: 2 }, { borderRadius: 18 });
  addText(slide, index, x + 14, y + 13, 40, 40, { fontSize: 19, bold: true, color, alignment: "center", verticalAlignment: "middle" });
  addText(slide, label, x + 54, y + 10, w - 64, 36, { fontSize: 24, bold: true, color: WHITE, verticalAlignment: "middle" });
  addText(slide, sublabel, x + 18, y + 56, w - 36, h - 66, { fontSize: 17, color: MUTED, alignment: "center" });
  return shape;
}

function note(slide, text) {
  slide.speakerNotes.textFrame.setText(text);
}

// 1. Cover
{
  const slide = presentation.slides.add();
  slide.images.add({ blob: coverBytes, contentType: "image/png", alt: "Abstract ZZJ interpreter pipeline", fit: "cover", position: { left: 0, top: 0, width: W, height: H } });
  addShape(slide, "rect", { left: 0, top: 0, width: 650, height: H }, { type: "gradient", gradientKind: "linear", angleDeg: 0, stops: [{ offset: 0, color: "#06101FFF" }, { offset: 100000, color: "#06101F00" }] }, { fill: "none", width: 0 });
  addText(slide, "程序设计实践课程大作业", 72, 76, 480, 34, { fontSize: 20, color: CYAN, bold: true });
  addText(slide, "ZZJ 语言", 70, 174, 520, 86, { fontSize: 66, bold: true, color: WHITE });
  addText(slide, "一门从语法到应用完整实现的\n解释型脚本语言", 74, 270, 510, 78, { fontSize: 27, color: "#D3DFEC", lineSpacing: 1.08 });
  addShape(slide, "line", { left: 76, top: 375, width: 250, height: 0 }, "none", { style: "solid", fill: CYAN, width: 4 });
  addText(slide, "张至钧  ·  2024211010", 74, 408, 420, 40, { fontSize: 22, color: WHITE });
  addText(slide, "2026 年秋季学期", 74, 454, 300, 30, { fontSize: 18, color: MUTED });
  note(slide, "封面背景由 ImageGen 生成。主题：解释器从源码、语法树到执行核心的抽象流程。无外部事实引用。");
}

// 2. Requirements and scope
{
  const slide = presentation.slides.add();
  slide.background.fill = BG;
  addTitle(slide, "作业目标与交付范围", "01 · SCOPE");
  addText(slide, "目标", 66, 155, 210, 44, { fontSize: 24, bold: true, color: CYAN });
  addText(slide, "设计一门有独立语法与运行时的通用脚本语言，并用它完成可演示的应用。", 66, 200, 360, 150, { fontSize: 30, bold: true, color: WHITE, lineSpacing: 1.15 });
  const items = [
    ["解释器", "整数、字符串、数组、结构、输入输出、分支循环、函数"],
    ["自动测试", "ZZJ 用例覆盖所有核心功能，一条命令运行"],
    ["性能比较", "相同算法与 Python 对比，保存可复现原始数据"],
    ["开发指南", "同时服务开发者与编程 Agent"],
    ["完整应用", "使用 ZZJ 编写不少于 200 行的程序"],
  ];
  let y = 148;
  items.forEach(([title, body], i) => {
    addText(slide, String(i + 1).padStart(2, "0"), 490, y, 60, 34, { fontSize: 17, bold: true, color: i === 0 ? CYAN : VIOLET });
    addText(slide, title, 550, y - 4, 170, 36, { fontSize: 25, bold: true, color: WHITE });
    addText(slide, body, 730, y - 2, 465, 48, { fontSize: 20, color: MUTED });
    addShape(slide, "line", { left: 490, top: y + 56, width: 705, height: 0 }, "none", { style: "solid", fill: LINE, width: 1 });
    y += 96;
  });
  addFooter(slide, 2);
  note(slide, "内容来源：requirements/大作业V2.pdf 与 requirements/处理方案.md。");
}

// 3. Language at a glance
{
  const slide = presentation.slides.add();
  slide.background.fill = BG2;
  addTitle(slide, "ZZJ 的语法设计", "02 · LANGUAGE");
  addCode(slide, `let student = @{\n  name: "Alice",\n  score: 95,\n  tags: ["parser", "runtime"]\n}\n\nfun grade(score) {\n  if score >= 90 { return "A" }\n  return "B"\n}\n\nsay(student.name + ": " + grade(student.score))`, 66, 158, 560, 440, { fontSize: 19 });
  addText(slide, "设计选择", 690, 160, 270, 44, { fontSize: 27, bold: true, color: CYAN });
  addBulletList(slide, [
    "动态类型，只有 false 与 null 为假",
    "@{...} 明确区分结构值与代码块",
    "函数采用词法作用域，支持递归与闭包",
    "所有错误携带文件名、行号与列号",
    "解释器独立完成词法、语法与求值",
  ], 680, 212, 510, 320, { fontSize: 23, spaceAfterPoints: 14 });
  addText(slide, "文件扩展名", 690, 560, 180, 28, { fontSize: 16, color: MUTED });
  addText(slide, ".zzj", 690, 588, 180, 42, { fontSize: 30, bold: true, color: VIOLET, typeface: MONO });
  addText(slide, "实现语言", 920, 560, 180, 28, { fontSize: 16, color: MUTED });
  addText(slide, "Python 3", 920, 588, 220, 42, { fontSize: 30, bold: true, color: CYAN });
  addFooter(slide, 3);
  note(slide, "语法来源：docs/语法规则.md。示例根据 examples/feature_tour.zzj 简化。");
}

// 4. Semantics
{
  const slide = presentation.slides.add();
  slide.background.fill = BG;
  addTitle(slide, "语法与运行语义", "02 · LANGUAGE");
  const rows = [
    ["数据", "整数、字符串、布尔值、null", "数组可变；结构字段可读写"],
    ["表达式", "后缀 > 一元 > 乘除 > 加减 > 比较", "and / or 短路求值"],
    ["控制流", "if / else、while、for-in", "break 与 continue 仅能出现在循环内"],
    ["函数", "参数按值传递", "数组和结构共享对象引用；支持闭包"],
    ["错误", "LexerError、ParserError、RuntimeError", "首个错误停止，命令行返回非零退出码"],
  ];
  let y = 157;
  rows.forEach(([head, a, b], i) => {
    addText(slide, head, 72, y + 14, 150, 44, { fontSize: 27, bold: true, color: i % 2 === 0 ? CYAN : VIOLET });
    addText(slide, a, 255, y + 10, 385, 52, { fontSize: i === 4 ? 18 : 22, color: WHITE, verticalAlignment: "middle" });
    addText(slide, b, 675, y + 10, 515, 52, { fontSize: 21, color: MUTED, verticalAlignment: "middle" });
    addShape(slide, "line", { left: 72, top: y + 78, width: 1118, height: 0 }, "none", { style: "solid", fill: LINE, width: 1 });
    y += 96;
  });
  addText(slide, "关键约束", 72, 645, 130, 28, { fontSize: 17, bold: true, color: RED });
  addText(slide, "不把 ZZJ 源码交给 Python eval 或 exec", 204, 642, 620, 32, { fontSize: 20, color: WHITE });
  addFooter(slide, 4);
  note(slide, "语义定义来源：docs/语法规则.md。");
}

// 5. Architecture
{
  const slide = presentation.slides.add();
  slide.background.fill = BG2;
  addTitle(slide, "同一棵 AST，两条执行路径", "03 · INTERPRETER");
  const stages = [
    ["01", "Source", ".zzj UTF-8 源码", CYAN],
    ["02", "Lexer", "Token + 行列位置", BLUE],
    ["03", "Parser", "递归下降构建 AST", VIOLET],
  ];
  const boxes = [];
  stages.forEach((stage, i) => boxes.push(addStage(slide, 58 + i * 231, 280, 195, 120, ...stage)));
  for (let i = 0; i < boxes.length - 1; i++) {
    slide.shapes.connect(boxes[i], boxes[i + 1], { kind: "straight", fromSide: "right", toSide: "left", line: { style: "solid", fill: "#5B7892", width: 2 }, tail: { type: "arrow", width: "med", length: "med" } });
  }
  const ast = addStage(slide, 780, 178, 390, 110, "A", "interpreter.py", "直接按 AST 节点求值", TEAL);
  const vm = addStage(slide, 780, 398, 390, 110, "B", "compiler.py / vm.py", "先生成字节码，再逐条执行", GREEN);
  for (const target of [ast, vm]) {
    slide.shapes.connect(boxes[2], target, { kind: "straight", fromSide: "right", toSide: "left", line: { style: "solid", fill: "#5B7892", width: 2 }, tail: { type: "arrow", width: "med", length: "med" } });
  }
  addText(slide, "两条路径共用变量环境与内置函数，可用同一程序对照行为。", 64, 570, 1130, 52, { fontSize: 26, bold: true, color: WHITE });
  addFooter(slide, 5);
  note(slide, "讲解用 say(2 + 3 * 4)。parser.py 的 _term 调用 _factor，乘法成为加法的右子树。AST 路径直接算出 14，VM 路径先发出 CONST 和 BINARY 等指令，再由 vm.py 求值。源码位于 src/zzj/。");
}

// 6. Lexer and parser
{
  const slide = presentation.slides.add();
  slide.background.fill = BG;
  addTitle(slide, "词法分析与递归下降解析", "03 · INTERPRETER");
  addCode(slide, `let item = @{\n  name: "ZZJ",\n  values: [1, 2 + 3]\n}`, 70, 165, 390, 260, { fontSize: 22 });
  addText(slide, "Token 序列", 525, 166, 250, 34, { fontSize: 23, bold: true, color: CYAN });
  addText(slide, "LET  IDENTIFIER  EQUAL  AT  LEFT_BRACE  …", 525, 212, 650, 40, { fontSize: 21, color: WHITE, typeface: MONO });
  addShape(slide, "line", { left: 525, top: 274, width: 650, height: 0 }, "none", { style: "solid", fill: LINE, width: 1 });
  addText(slide, "解析策略", 525, 302, 200, 34, { fontSize: 23, bold: true, color: VIOLET });
  addBulletList(slide, [
    "声明、语句和表达式分层解析",
    "赋值右结合，其余二元运算左结合",
    "函数与循环深度在解析期校验",
    "记录每个 Token 的起始行列位置",
  ], 515, 350, 665, 220, { fontSize: 22, spaceAfterPoints: 12 });
  addText(slide, "错误示例", 70, 472, 180, 34, { fontSize: 20, bold: true, color: RED });
  addCode(slide, `demo.zzj:3:9: ParserError:\nexpected '}' after block`, 70, 512, 390, 98, { fontSize: 18, fill: "#2A1420", color: "#FFD5DA" });
  addFooter(slide, 6);
  note(slide, "实现来源：src/zzj/lexer.py、src/zzj/parser.py。错误格式来自黑盒测试预期。");
}

// 7. Runtime
{
  const slide = presentation.slides.add();
  slide.background.fill = BG2;
  addTitle(slide, "运行时、作用域与函数", "03 · INTERPRETER");
  addText(slide, "词法作用域环境链", 72, 160, 330, 38, { fontSize: 27, bold: true, color: CYAN });
  const global = addStage(slide, 85, 230, 280, 105, "G", "Global", "内置函数 + 顶层变量", CYAN);
  const outer = addStage(slide, 500, 230, 280, 105, "F", "Function", "参数 + 局部变量", VIOLET);
  const inner = addStage(slide, 915, 230, 280, 105, "B", "Block", "块级局部变量", TEAL);
  slide.shapes.connect(inner, outer, { kind: "straight", fromSide: "left", toSide: "right", line: { style: "solid", fill: TEAL, width: 2 }, tail: { type: "arrow", width: "med", length: "med" } });
  slide.shapes.connect(outer, global, { kind: "straight", fromSide: "left", toSide: "right", line: { style: "solid", fill: VIOLET, width: 2 }, tail: { type: "arrow", width: "med", length: "med" } });
  addText(slide, "闭包保存函数声明时的环境，因此嵌套函数可以持续更新外层状态。", 144, 390, 992, 52, { fontSize: 29, bold: true, color: WHITE, alignment: "center" });
  addCode(slide, `fun make_counter(start) {\n  let value = start\n  fun next(step) {\n    value = value + step\n    return value\n  }\n  return next\n}`, 88, 460, 470, 205, { fontSize: 16 });
  addText(slide, "核心运行时值", 650, 486, 280, 34, { fontSize: 23, bold: true, color: CYAN });
  addBulletList(slide, [
    "UserFunction 保存 AST 声明与闭包环境",
    "NativeFunction 连接 say、ask、len、push 等内置函数",
    "Return / Break / Continue 使用内部控制信号",
  ], 640, 530, 545, 125, { fontSize: 19, spaceAfterPoints: 8 });
  addFooter(slide, 7);
  note(slide, "实现来源：src/zzj/environment.py、values.py、builtins.py、interpreter.py。");
}

// 8. Testing
{
  const slide = presentation.slides.add();
  slide.background.fill = BG;
  addTitle(slide, "黑盒测试覆盖", "04 · QUALITY");
  addMetric(slide, "24 / 24", "黑盒用例全部通过", 74, 160, GREEN, 300);
  addMetric(slide, "1 条命令", "python tests/run_all.py", 74, 310, CYAN, 330);
  addText(slide, "测试用例以 ZZJ 编写；Python 驱动仅校验输入、输出与退出码。", 74, 455, 365, 130, { fontSize: 22, color: WHITE, lineSpacing: 1.15 });
  const coverage = [
    ["整数与字符串", "运算、优先级、转义、类型错误"],
    ["数组与结构", "嵌套、读写、越界、缺失字段"],
    ["输入输出", "正常输入、类型转换、EOF"],
    ["控制流", "分支、循环、break、continue"],
    ["函数", "递归、闭包、作用域、参数数量"],
    ["诊断", "词法、语法、运行时错误与源码位置"],
  ];
  let y = 162;
  coverage.forEach(([a, b], i) => {
    addText(slide, a, 510, y, 210, 42, { fontSize: 22, bold: true, color: i % 2 === 0 ? CYAN : VIOLET });
    addText(slide, b, 735, y, 465, 42, { fontSize: 20, color: MUTED });
    addShape(slide, "line", { left: 510, top: y + 51, width: 690, height: 0 }, "none", { style: "solid", fill: LINE, width: 1 });
    y += 76;
  });
  addText(slide, "total=24  passed=24  failed=0", 510, 630, 690, 34, { fontSize: 22, bold: true, color: GREEN, typeface: MONO, alignment: "center" });
  addFooter(slide, 8);
  note(slide, "数据来源：tests/manifest.json 与 2026-09-22 最终回归输出。测试命令及结果记录于 agent-log/开发记录.md。");
}

// 9. Performance
{
  const slide = presentation.slides.add();
  slide.background.fill = BG2;
  addTitle(slide, "性能测试：端到端中位耗时", "04 · QUALITY");
  const chart = slide.charts.add("bar", {
    position: { left: 70, top: 170, width: 720, height: 390 },
    categories: ["ZZJ", "Python"],
    series: [{
      name: "中位耗时 (ms)",
      values: [224.535, 42.639],
      fill: CYAN,
      points: [{ idx: 0, fill: CYAN }, { idx: 1, fill: VIOLET }],
    }],
    barOptions: { direction: "bar", grouping: "clustered", gapWidth: 45 },
    hasLegend: false,
    xAxis: { min: 0, max: 250, majorUnit: 50, numberFormatCode: "0", textStyle: { fill: MUTED, fontSize: 16 }, line: { style: "solid", fill: LINE, width: 1 }, majorGridlines: { style: "solid", fill: "#20364A", width: 1 } },
    yAxis: { textStyle: { fill: WHITE, fontSize: 18, bold: true }, line: { style: "solid", fill: LINE, width: 1 } },
    dataLabels: { showValue: true, position: "outEnd", textStyle: { fill: WHITE, fontSize: 17, bold: true } },
    chartFill: BG2,
    plotAreaFill: BG2,
    chartLine: { fill: "none", width: 0 },
    plotAreaLine: { fill: "none", width: 0 },
  });
  applyPresentationChartFont(chart, { fontFamily: FONT });
  addMetric(slide, "5.27×", "ZZJ / Python 中位数倍率", 860, 182, CYAN, 310);
  addText(slide, "测试方法", 860, 332, 220, 34, { fontSize: 23, bold: true, color: WHITE });
  addBulletList(slide, [
    "同一试除法统计 2..1200 的素数",
    "两种实现各预热 3 次",
    "正式交替运行 10 次",
    "共同输出 196:106733",
  ], 850, 380, 360, 200, { fontSize: 20, spaceAfterPoints: 10 });
  addText(slide, "树遍历解释器承担 AST 分派、动态类型检查与环境查询开销。", 850, 598, 365, 62, { fontSize: 20, color: MUTED });
  addFooter(slide, 9);
  note(slide, "数据来源：benchmarks/results/latest.json 与 docs/性能测试报告.md。ZZJ 中位数 224.535 ms；Python 中位数 42.639 ms；倍率 5.27x。图表为可编辑 PowerPoint 原生图表。");
}

// 10. AI guide and Git history
{
  const slide = presentation.slides.add();
  slide.images.add({ blob: aiBytes, contentType: "image/png", alt: "AI coding agent collaborating with ZZJ language tools", fit: "cover", position: { left: 0, top: 0, width: W, height: H } });
  addShape(slide, "rect", { left: 680, top: 0, width: 600, height: H }, { type: "gradient", gradientKind: "linear", angleDeg: 0, stops: [{ offset: 0, color: "#07111F00" }, { offset: 36000, color: "#07111FD9" }, { offset: 100000, color: "#07111FFF" }] }, { fill: "none", width: 0 });
  addText(slide, "开发指南与 Agent 协作", 720, 64, 500, 60, { fontSize: 40, bold: true, color: WHITE });
  addText(slide, "让编程 Agent 先读规格，再生成、运行和修正 ZZJ 代码。", 724, 148, 470, 76, { fontSize: 25, color: "#D7E3EF" });
  addBulletList(slide, [
    "开发指南：语法、内置函数、调试与常见错误",
    "AI_AGENT_GUIDE：生成代码的约束与验证清单",
    "zzj-language skill：已通过官方结构校验",
  ], 712, 250, 500, 190, { fontSize: 21, spaceAfterPoints: 11 });
  addText(slide, "9 个提交", 724, 490, 170, 48, { fontSize: 34, bold: true, color: CYAN });
  addText(slide, "3 个里程碑标签", 940, 490, 240, 48, { fontSize: 30, bold: true, color: VIOLET });
  addText(slide, "规格 → 解析器 → 运行时 → 测试 → 性能 → 指南 → 应用 → 验收", 724, 565, 470, 80, { fontSize: 20, color: MUTED });
  addFooter(slide, 10);
  note(slide, "背景由 ImageGen 生成。提交历史来源：git log；Agent 指南位于 docs/AI_AGENT_GUIDE.md 与 agent-guide/zzj-language/SKILL.md。");
}

// 11. Application
{
  const slide = presentation.slides.add();
  slide.images.add({ blob: appBytes, contentType: "image/png", alt: "Abstract terminal task manager built with ZZJ", fit: "cover", position: { left: 0, top: 0, width: W, height: H } });
  addShape(slide, "rect", { left: 0, top: 0, width: 620, height: H }, { type: "gradient", gradientKind: "linear", angleDeg: 0, stops: [{ offset: 0, color: "#06101FFF" }, { offset: 72000, color: "#06101FE8" }, { offset: 100000, color: "#06101F00" }] }, { fill: "none", width: 0 });
  addText(slide, "Task Desk", 72, 68, 480, 64, { fontSize: 48, bold: true, color: WHITE });
  addText(slide, "使用 ZZJ 编写的交互式终端任务管理器", 74, 142, 465, 64, { fontSize: 25, color: "#D7E3EF" });
  addMetric(slide, "477 行", "有效 ZZJ 源代码", 74, 246, CYAN, 230);
  addBulletList(slide, [
    "任务、存储与交互分模块",
    "新增、完成、重开、删除和编辑",
    "按状态与优先级筛选",
    "JSON 持久化与标题搜索",
  ], 66, 380, 470, 205, { fontSize: 21, spaceAfterPoints: 9 });
  addText(slide, "新增任务，退出后重启并搜索", 74, 610, 460, 32, { fontSize: 22, bold: true, color: GREEN });
  addFooter(slide, 11);
  note(slide, "Task Desk 由 ZZJ 编写。浏览器验收台由 Python 与 HTML/CSS/JavaScript 实现。终端原生入口为 python zzj.py run app/main.zzj。现场输入 2 新增，填写标题、描述、优先级后输入 0 退出，重启后输入 12 搜索标题。");
}

// 12. Demo flow
{
  const slide = presentation.slides.add();
  slide.background.fill = BG;
  addTitle(slide, "现场操作与核对结果", "05 · DEMO");
  const commands = [
    ["01", "功能与执行路径", "python tools/demo_ui.py", "比较 AST 和 VM 输出，查看字节码"],
    ["02", "现场修改性能用例", "benchmark.zzj / benchmark.py", "两边 limit 改为 10，预期 4:17"],
    ["03", "Task Desk", "python zzj.py run app/main.zzj", "新建、退出、重启并搜索"],
    ["04", "完整回归", "python tests/run_full.py", "129 项测试及两次应用演示"],
  ];
  let y = 158;
  commands.forEach(([n, title, cmd, result], i) => {
    addText(slide, n, 74, y + 8, 56, 40, { fontSize: 20, bold: true, color: i % 2 === 0 ? CYAN : VIOLET, alignment: "center" });
    addText(slide, title, 150, y + 4, 250, 38, { fontSize: 25, bold: true, color: WHITE });
    addCode(slide, cmd, 415, y, 540, 62, { fontSize: 17, fill: "#0A2030" });
    addText(slide, result, 980, y + 4, 225, 54, { fontSize: 18, color: MUTED });
    y += 112;
  });
  addShape(slide, "line", { left: 100, top: 622, width: 1070, height: 0 }, "none", { style: "solid", fill: LINE, width: 1 });
  addText(slide, "质数基准先预测，再运行验证。2、3、5、7 共 4 个，和为 17。", 100, 640, 1080, 34, { fontSize: 23, bold: true, color: GREEN, alignment: "center" });
  addFooter(slide, 12);
  note(slide, "同学反馈重点为语法区别、解释形成过程、说明各程序职责、现场修改性能测试。打开 benchmarks/benchmark.zzj 与 benchmarks/benchmark.py，同改 limit，再运行 python zzj.py run benchmarks/benchmark.zzj 和 python benchmarks/benchmark.py。原始输出均为 196:106733，改小后预期 4:17。演示后恢复参数。完整验收的 129 项为提交 419db01 的本机运行结果。");
}

// 13. Limitations
{
  const slide = presentation.slides.add();
  slide.background.fill = BG2;
  addTitle(slide, "当前边界与后续改进", "06 · REFLECTION");
  addText(slide, "当前实现", 72, 160, 320, 42, { fontSize: 28, bold: true, color: CYAN });
  addBulletList(slide, [
    "仅支持整数，尚未加入浮点数",
    "模块使用独立作用域和显式导出",
    "AST 支持源码步进和记录回放",
    "VM 支持字节码执行和反汇编",
  ], 64, 220, 500, 250, { fontSize: 23, spaceAfterPoints: 14 });
  addText(slide, "下一步方向", 680, 160, 320, 42, { fontSize: 28, bold: true, color: VIOLET });
  addBulletList(slide, [
    "扩展双引擎语义对照测试",
    "完善跨文件诊断跳转",
    "按基准定位 VM 执行开销",
    "完善图形验收台会话回收",
  ], 672, 220, 500, 250, { fontSize: 23, spaceAfterPoints: 14 });
  addShape(slide, "line", { left: 72, top: 515, width: 1128, height: 0 }, "none", { style: "solid", fill: LINE, width: 1 });
  addText(slide, "本项目的核心价值", 72, 554, 300, 34, { fontSize: 21, color: MUTED });
  addText(slide, "完成了从语言规格、解释器、测试、性能测量到真实应用的闭环。", 72, 594, 1100, 60, { fontSize: 31, bold: true, color: WHITE });
  addFooter(slide, 13);
  note(slide, "局限与优化方向来源：docs/性能测试报告.md、docs/开发指南.md 和当前语法实现。");
}

// 14. Closing
{
  const slide = presentation.slides.add();
  slide.images.add({ blob: coverBytes, contentType: "image/png", alt: "Abstract ZZJ interpreter pipeline background", fit: "cover", position: { left: 0, top: 0, width: W, height: H } });
  addShape(slide, "rect", { left: 0, top: 0, width: W, height: H }, "#06101F99", { fill: "none", width: 0 });
  addText(slide, "ZZJ 语言", 72, 104, 420, 64, { fontSize: 50, bold: true, color: WHITE });
  addText(slide, "阶段 A-E 已完成", 74, 176, 420, 48, { fontSize: 28, bold: true, color: CYAN });
  addMetric(slide, "129 项", "完整验收测试", 74, 292, GREEN, 220);
  addMetric(slide, "2 种", "执行引擎", 360, 292, CYAN, 200);
  addMetric(slide, "477 行", "ZZJ 应用", 610, 292, VIOLET, 220);
  addText(slide, "谢谢，请提问", 74, 535, 520, 70, { fontSize: 44, bold: true, color: WHITE });
  addText(slide, "github.com/aB0T-bupt/zzj-language", 76, 620, 520, 30, { fontSize: 18, color: MUTED, typeface: MONO });
  note(slide, "封底复用封面背景。数据来源：最终黑盒测试、性能报告与 Task Desk 演示结果。");
}

const requirements = {
  explicitTotalSlideCount: 14,
  requiredNativeTableOwnerSlides: [],
  requiredNativeChartOwnerSlides: [9],
  materializeLiteralChartWorkbooks: true,
};
const fontPolicy = { basis: "design", families: [FONT, MONO] };
const expectedSlideSizeEmu = "12192000,6858000";

const candidatePath = path.join(TMP_DIR, "candidate-final.pptx");
const validatedPath = path.join(TMP_DIR, "validated.pptx");
await (await PresentationFile.exportPptx(presentation)).save(candidatePath);
const result = await finalizePresentation({
  ...requirements,
  workspaceDir,
  candidatePath,
  finalPath: validatedPath,
  pythonExecutable: RUNTIME_PYTHON,
  integrityValidatorPath: path.join(SKILL_DIR, "container_tools", "inspect_presentation_package_integrity.py"),
  layoutValidatorPath: path.join(SKILL_DIR, "container_tools", "inspect_presentation_layout_geometry.py"),
  layoutArgs: [
    "--expected-slide-size-emu", expectedSlideSizeEmu,
    "--validate-bullet-geometry",
    "--validate-heading-fit",
  ],
  requiredNativeTableOwnerSlides: [],
  requiredNativeChartOwnerSlides: [9],
  fontPolicy,
  verifyArtifactToolImport: true,
  receiptPath: path.join(TMP_ROOT, `${path.basename(TMP_DIR)}.validation.json`),
});

await fs.copyFile(validatedPath, FINAL_PPTX);
console.log(JSON.stringify({ finalPath: FINAL_PPTX, result }, null, 2));
