# paper-card-notes 使用与方法说明

版本：v1.1（2026-12-06）｜适用赛题：阅读10｜文献总结与结构化笔记（product-arena-06-6d8cf72b）
本说明自足成文：不阅读其他文件也可完成一次「给论文、出卡片」的完整调用。
细则文件：`references/card-spec.md`（字段字典、锚点语法、状态定义）；输出骨架：`assets/card_template.json`；调用示例：`examples/EXAMPLES.md`。

## 1. 用途与适用范围

把一篇科研论文 PDF 转成带锚点、可机器校验的结构化论文卡片，固定五字段：
研究问题、数据、方法条件、主要发现、局限。每条内容附「页码 + 章节 + 段落」锚点和原文
逐字片段（quote），全部锚点由脚本回验，确保每条笔记都能指回原文位置。

适用：带文字层的科研论文 PDF（中英文均可；字段值用中文书写，术语与 quote 保留原文）。
不适用：无文字层的扫描件（需先 OCR）；全文翻译；不需要出处锚点的普通摘要。

## 2. 依赖与安装

| 依赖 | 版本 | 安装 | 用途 |
|---|---|---|---|
| Python 3 | ≥3.8（仅标准库） | 系统自带 | 运行三个脚本 |
| pdftotext（poppler-utils） | 任意近期版本（实测 poppler 22+） | `apt install poppler-utils` / `brew install poppler` | 按页抽取 PDF 文字 |
| pdftoppm（poppler-utils） | 同上 | 同上 | 章节顺序存疑时渲染版面图像核对 |

脚本不依赖网络、模型 API 或第三方 Python 包；缺失 pdftotext 时 `pdf_pages.py`
以退出码 4 报「工具不可用」并给出工具名与原因。

## 3. 完整调用步骤

以 `<paper.pdf>` 为输入、`case001` 为案例标识：

```bash
# 步骤 1：按页提取文字（同时检测异常输入）
python3 scripts/pdf_pages.py <paper.pdf> pages.json
#   退出码 0 成功；2 无文字层；3 非 PDF；4 pdftotext 不可用；1 其他错误

# 步骤 2：生成章节候选（启发式，必须逐条人工确认）
python3 scripts/suggest_sections.py pages.json sections_candidates.json

# 步骤 3：Agent 通读 pages.json，确认章节列表，逐字段填写卡片
#   - 删除候选误报（表题、页眉、参考文献条目），补漏检章节，恢复拆开的小号大写字母
#   - 章节顺序存疑时渲染版面核对：
#     pdftoppm -f N -l N -r 100 -png <paper.pdf> pageN
#   - 按 assets/card_template.json 骨架写 case001.card.json

# 步骤 4：校验全部锚点
python3 scripts/verify_anchors.py pages.json case001.card.json verify_report.json

# 步骤 5：按校验结果修正，回填 verification 字段，输出最终卡片
```

评测运行时（Harbor）：先读 `/input/case.json`（取 `case_id` 与材料路径）和
`/input/task.md`；中间产物写 `/app/work/`；最终结果写 `/app/output/result.json`，
校验报告一并复制到 `/app/output/`。

## 4. 输入输出解释

输入：单个 PDF 文件路径（评测时来自 case.json）。

输出：单个 JSON 卡片，顶层字段：

| 字段 | 含义 |
|---|---|
| `case_id` | 案例标识（评测时与 case.json 一致） |
| `paper_title` | 论文标题，取自原文首页 |
| `sections` | 论文章节列表（`id`/`title`/起始 `page`），按原文顺序，经人工确认 |
| `card` | 五个固定字段，各含 `value` 与 `anchors`；原文没有的字段值写「未报告」 |
| `status` | `成功` / `部分完成` / `无法判断`（判据见第 6 节） |
| `uncertainties` | 未报告项、锚点不精确项、材料冲突、抽取质量问题及可人工接管位置 |
| `verification` | 锚点校验工具、报告路径与计数（ok/failed/skipped） |

锚点对象：`anchor`（显示串，如 `p.3, §2.1, para.2`）、`page`、`section`、`paragraph`、
`quote`（该页逐字片段，归一化后 10–80 字符）。图表定位用 `fig./tab./eq.` 代替段落号。

## 5. 关键方法

1. **按页提取**：pdftotext 按 `\f` 分页，保留物理页码，作为一切锚点的基准；
   总字符数低于阈值（每页均 20 字符）判定为无文字层。
2. **章节候选启发式**：六类规则——numbered（罗马/数字编号标题）、lettered（字母小节）、
   caps（全大写/小号大写）、keyword（整行匹配的 Nature 系固定标题）、shortline（前置空行
   的短行标题，含折行标题线索）、runin（段首黑体标题）。候选仅供人工确认，不直接采用；
   双栏错序、整页插图夹断正文时用 pdftoppm 渲染版面图像核对。
3. **先定位证据后下笔**：每个字段值必须能在 pages.json 中找到支撑位置才写入；
   跨章节内容附多个锚点；数值、单位、否定词、限定条件逐字核对。
4. **锚点回验**：verify_anchors.py 对每个锚点在声明页码的抽取文本中查找其 quote，
   先做空白归一化匹配，失败再做去非字母数字匹配（容忍行尾连字符断词）。
   失败的先修正；确实找不到精确锚点的，字段值末尾追加 `[锚点不精确: 原因]` 并登记
   uncertainties。实测中该机制曾拦截一处数值引用错误（10,000 Hz → 1,000 Hz）。

## 6. 状态判据与失败处理

| status | 条件 |
|---|---|
| 成功 | 五字段均填写（含确证的「未报告」），全部锚点校验通过，无未决冲突 |
| 部分完成 | 有锚点不精确且无法修正；个别字段因材料问题只能部分填写；部分页抽取质量差 |
| 无法判断 | 无文字层、格式不支持、工具不可用、文件损坏或加密 |

| 异常 | 处置（固定话术） | status |
|---|---|---|
| 非 PDF 输入 | 「格式不支持」（退出码 3） | 无法判断 |
| 无文字层 PDF | 「检测到无文字层PDF，无法提取文字」（退出码 2），建议先 OCR | 无法判断 |
| pdftotext 缺失 | 「工具不可用: pdftotext …」（退出码 4） | 无法判断 |
| 双栏错序/个别页乱码 | 正常字段照做，受影响处在 uncertainties 登记 | 成功或部分完成 |
| 材料内部冲突 | 两处都记录，冲突写入 uncertainties | 成功或部分完成 |

异常路径也必须输出 JSON：能确定的字段照填，其余写「未报告」，uncertainties
说明原因与可人工接管位置。

## 7. 自查方法

1. 看 `verify_report.json` 的 `all_ok` 与 `summary`：failed>0 时按 `reason` 逐条修正。
2. 抽查 2–3 个锚点：按 `page` 翻原文，确认 quote 确实支持该字段值（脚本只查存在性，
   语义支持关系需人工抽查）。
3. 核对 `sections` 与 PDF 目录/版面是否一致（顺序、层级、起始页）。
4. 核对 `uncertainties` 是否覆盖了全部未报告项与已知抽取问题。
5. 复跑：同一输入重跑三个脚本，pages.json 与校验报告应完全一致（脚本均确定性）。

## 8. 已知限制

- 不做 OCR：无文字层 PDF 直接按第 6 节处置，不尝试识别。
- 公式抽取：部分 PDF 的公式在文字层中为乱码碎片（如 ð、\x02），涉及公式的描述以
  正文叙述为准，并在 uncertainties 登记。
- 图表内容：图内曲线、影像仅有图题可抽取，图中目测趋势不写入卡片。
- 章节启发式依赖人工确认：候选列表必然含误报（作者名、表题、公式碎片），
  未经确认直接采用会导致章节错位。

## 9. 维护信息

- v1.0（2026-12-06）：初版。三脚本 + SKILL.md + card-spec.md，经两篇 IEEE 格式论文实测。
- v1.1（2026-12-06）：经 Nature Communications 格式论文实测修正——suggest_sections.py
  新增 keyword/shortline/runin 启发式（无编号题格式标题检出 0→24/24，IEEE 回归无损）；
  SKILL.md 增补「章节顺序存疑时渲染版面图像核对」规则。
- 维护方式：问题与改进直接修改对应脚本并在本文件追加版本记录；脚本均带自描述
  docstring 与退出码约定。
