---
name: paper-card-notes
description: 把科研论文 PDF 转成带锚点、可校验的结构化论文卡片（固定字段：研究问题、数据、方法条件、主要发现、局限）。先按页提取文字、确认论文自身章节列表，再逐字段回填并为每条内容附「页码+章节+段落」锚点与原文逐字片段，最后用脚本校验每个锚点确实指回原文。适用于「读这篇论文并给出可复核的结构化笔记/论文卡片」「按论文章节总结并标注出处页码」「提取论文的研究问题/方法/发现/局限」等任务。不用于全文翻译（用 literature-translation），也不用于不需要出处锚点的普通摘要或自由问答。
---

# 论文卡片：带锚点的结构化文献笔记

把一篇真实论文转成字段齐备、章节对齐、每条结论可指回原文的卡片。
字段定义、锚点格式、输出结构与状态定义见 [references/card-spec.md](references/card-spec.md)；
输出骨架见 [assets/card_template.json](assets/card_template.json)。

## 硬性约束

1. 不预写答案：卡片内容必须来自本次实际读取的论文，不得套用记忆中的论文内容或通用摘要模板。
2. 不虚构运行结果：脚本报错、未跑通的步骤如实写入 `uncertainties`，不得写成已成功。
3. 原文未报告的内容写「未报告」，不得用领域常识补写。
4. 演示或文档中的示例输出必须标注「示例」。

## 输入识别

- 评测运行时：先读 `/input/case.json`（取 `case_id` 与材料路径）和 `/input/task.md`，以实际文件内容为准，不依据文件名或标签猜测论文内容。
- 交互使用：以用户给出的 PDF 路径为输入；`case_id` 由用户给出或用文件名派生。
- 输入不是 PDF：输出「格式不支持」，status 为「无法判断」，流程终止。

## 流程

### 1. 按页提取文字

```bash
python3 scripts/pdf_pages.py <paper.pdf> pages.json
```

- 退出码 2：输出「检测到无文字层PDF，无法提取文字」，status「无法判断」，建议先 OCR 后重跑，流程终止。
- 退出码 4：输出「工具不可用: pdftotext …」，status「无法判断」，流程终止。
- 成功后通读 pages.json，留意双栏错序、乱码页、缺图缺表；受影响的页码先记下，供第 6 步登记。

### 2. 确认论文章节列表

```bash
python3 scripts/suggest_sections.py pages.json sections_candidates.json
```

候选只是启发式结果。逐条对照 pages.json 原文确认：删除误报（表题、页眉、参考文献条目），
恢复双栏抽取拆开的字母（`I NTRODUCTION` → `INTRODUCTION`），补上漏检的章节，
形成按原文顺序的 `sections` 数组（`id`、`title`、起始 `page`）。
章节顺序或归属存疑时（双栏错序、整页插图夹断正文、标题位于页底而正文延续到后续页），
用 `pdftoppm -f N -l N -r 100 -png <paper.pdf> pageN` 渲染该页图像直接核对版面，
并在 `uncertainties` 登记纠正过的抽取问题。
卡片的字段证据必须落在该论文自己的章节里，并在锚点中引用这些章节标识——
不套「摘要-引言-方法-结果」通用模板：若论文没有独立的 Methods 节，
方法条件字段就锚到论文实际承载方法描述的章节。

### 3. 逐字段提取并附锚点

按固定顺序填写五个字段：研究问题 → 数据 → 方法条件 → 主要发现 → 局限
（各字段记录什么见 card-spec.md 第 1 节）。规则：

- 每个字段值先定位证据，后下笔；每个非「未报告」的值至少附一个锚点，跨章节内容附多个。
- 锚点显示格式 `p.<页码>, §<章节标识>, para.<段落序号>`（图表用 `fig./tab./eq.` 代替段落号），
  并附 `quote`：该页上支持该结论的原文逐字片段（归一化后 10–80 字符，同一行内连续，避开行尾连字符断词）。
- 数值、单位、否定词、限定条件逐字核对，不四舍五入、不外推。
- 字段值用中文书写，术语与 quote 保留原文；字段值末尾可附该论文实际的章节名，体现章节对齐。

### 4. 校验锚点

```bash
python3 scripts/verify_anchors.py pages.json <case_id>.card.json verify_report.json
```

任一锚点失败：先修正（换片段或更正页码）；确实找不到精确锚点的，
在字段值末尾追加 `[锚点不精确: <原因>]` 并在 `uncertainties` 登记。
把校验计数与报告路径写入卡片的 `verification` 字段。

### 5. 输出与状态

- 输出单个 JSON（结构见 card-spec.md 第 4 节）。评测运行时写 `/app/output/result.json`
  并把校验报告复制到 `/app/output/`；交互使用写工作目录下 `<case_id>.card.json`，
  中间产物留在工作目录。
- status 取值：`成功` / `部分完成` / `无法判断`，判据与异常输入的固定处置见 card-spec.md 第 5、6 节。
  异常路径也必须输出 JSON：能确定的字段照填，其余写「未报告」并在 `uncertainties` 说明原因与可人工接管位置。
- 完成后向用户汇报：status、五个字段的填写情况、锚点校验计数、未报告与不确定项清单。

## 依赖

- Python 3（仅标准库）；poppler-utils 的 `pdftotext`（脚本自行检测，缺失时按退出码 4 处置）。
- 三个脚本均可独立运行：`pdf_pages.py`（按页抽文字）、`suggest_sections.py`（章节候选）、
  `verify_anchors.py`（锚点校验）。
