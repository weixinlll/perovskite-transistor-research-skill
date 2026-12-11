# 人工重译、结构化解析与 PDF 文献库

## 翻译原则

- 直接阅读原版 PDF，不以旧机器译文为底稿。
- 逐页翻译，页标题统一为 `## 第 N 页`。
- 保留原文公式、数值、单位、图表编号和参考文献编号。
- 术语建立中英对照：perovskite、field-effect、mobility、hysteresis、responsivity、detectivity、EQE、PPF、EPSC、retention、endurance 等。
- 对原文自身矛盾（单位、符号、数值不一致）要在解析中明确标注，不擅自修正。

## 结构化解析模板

见 `assets/paper-summary-template.md`。至少包含：

1. 研究问题
2. 材料与器件
3. 方法
4. 关键数值与测试条件
5. 机制
6. 创新与价值
7. 局限
8. 与锡基钙钛矿晶体管课题的关系

## PDF 方案

推荐“原版页 + 对应中文页”交替：

```text
原版第 1 页 → 中文第 1 页 → 原版第 2 页 → 中文第 2 页 → ... → 结构化解析
```

不要直接在原版文字区覆盖中文：分栏、公式和表格容易错位。

### PyMuPDF 排版经验

- 用 `Document.insert_pdf` 原样保留原版页。
- 中文 Markdown 用 `Story` 渲染。
- `@page { margin: ... }` 在部分环境不可靠，使用：

```css
body {
  margin: 22mm 20mm 20mm 20mm;
  font-family: "Microsoft YaHei", "SimSun", sans-serif;
  font-size: 11pt;
  line-height: 1.65;
  overflow-wrap: break-word;
}
```

- Unicode 上标字符可能因字体缺字变成 NUL/.notdef。需要可靠显示时，把 `10⁻³` 转为 `10<sup>−3</sup>`，或用支持完整上标的字体。
- 中文页脚用 PyMuPDF `insert_textbox` 添加页码。

## 文献库结构

```text
文献库/
├─ 原版/
├─ 中文版/
├─ 摘要/
└─ 数据库/
   ├─ 文献库.csv
   ├─ 文献库.db
   └─ 文献库.html
```

SQLite 建议字段：

```sql
papers(
  id INTEGER PRIMARY KEY,
  seq TEXT,
  doi TEXT,
  title_cn TEXT,
  original_pdf TEXT,
  chinese_pdf TEXT,
  summary_file TEXT,
  summary_text TEXT
)
```

## 质量核验

- PDF 页数 = 原版页数 + 中文页数 + 解析页数。
- 中文页左右边距建议 ≥ 20 mm。
- 摘要无 NUL、页脚乱码、重复前缀和 PDF 提取断行。
- CSV、SQLite、HTML 的摘要文本一致。
- HTML 所有原版、中文、摘要链接都能解析到本地文件。
