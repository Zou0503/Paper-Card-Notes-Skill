# 最小调用示例（示例）

本目录提供一组最小调用示例，说明 `paper-card-notes` Skill 的输入、调用方式与输出结构。
**以下输出均为示意输出（示例），不是正式测试案例结果，也未用于任何评分对照。**

## 输入

任意带文字层的科研论文 PDF。本示例使用两篇公开 arXiv 论文
（InsightGUIDE, arXiv:2509.20493；Knows, arXiv:2604.17309）的 PDF 作为输入。

## 调用方式

```bash
# 1. 按页提取文字（检测无文字层 / 非 PDF / 工具缺失）
python3 scripts/pdf_pages.py <paper.pdf> pages.json

# 2. 生成章节候选（agent 逐条对照原文确认后写入 sections）
python3 scripts/suggest_sections.py pages.json sections_candidates.json

# 3. agent 通读 pages.json，按 references/card-spec.md 逐字段填写卡片，
#    每个字段值附锚点（p.<页码>, §<章节>, para.<段落>）与原文逐字 quote，
#    产出 <case_id>.card.json（骨架见 assets/card_template.json）

# 4. 校验全部锚点是否真正指回原文
python3 scripts/verify_anchors.py pages.json <case_id>.card.json verify_report.json
```

## 示意输出（示例）

- `example-insightguide.card.json` / `example-knows.card.json`：两篇论文的卡片输出，
  含 case_id、paper_title、sections、card（五字段及锚点）、status、uncertainties、verification。
- 对应 `*.verify_report.json`：锚点校验报告。两份示例卡片的全部锚点
  （12 个与 15 个）均通过校验（all_ok=true）。

## 异常路径示例（设计如此，已通过脚本退出码验证）

| 输入 | 脚本行为 | status |
|---|---|---|
| 非 PDF 文件 | `pdf_pages.py` 退出码 3，输出「格式不支持」 | 无法判断 |
| 无文字层 PDF（纯图像） | `pdf_pages.py` 退出码 2，输出「检测到无文字层PDF，无法提取文字」 | 无法判断 |
| pdftotext 缺失 | `pdf_pages.py` 退出码 4，输出工具名与原因 | 无法判断 |
| 锚点引文伪造/页码错误 | `verify_anchors.py` 报告中对应锚点 failed 并给出原因 | 字段值追加「[锚点不精确: 原因]」 |
