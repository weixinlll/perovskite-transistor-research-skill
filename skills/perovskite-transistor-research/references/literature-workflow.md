# 文献检索与合法获取

## 检索策略

- 先明确器件类型：FET/TFT、phototransistor、synaptic transistor、memristor、light-emitting transistor、photodetector、image sensor、X-ray detector。
- 至少组合三组关键词：材料体系、器件功能、关键问题。
- 英文优先，中文补漏；同时查期刊版、预印本、会议、作者稿和补充材料。

示例检索式：

```text
perovskite transistor
tin perovskite field effect transistor
halide perovskite phototransistor
perovskite synaptic transistor
2D tin halide perovskite FET
perovskite light-emitting transistor
perovskite neuromorphic imaging array
锡基钙钛矿 晶体管
钙钛矿 场效应晶体管
钙钛矿 光电晶体管
```

## 来源

- 题录与计量：Crossref、OpenAlex、Semantic Scholar、Google Scholar、Web of Science、Scopus。
- 开放全文：出版社 OA、PMC/Europe PMC、arXiv、ChemRxiv、Research Square、机构库、作者课题组页面。
- 学位论文：学校馆藏、NDLTD、ProQuest、各国学位库与高校机构库。
- 数据与补充材料：DataCite、Figshare、Zenodo、Dryad、ScienceDB、论文 Data availability。

## 核验规则

1. DOI 是主键；无 DOI 时用“标准化题名 + 期刊 + 年份”。
2. 同一研究的预印本、期刊版、语言版、会议版分别记录，但统计研究数时只计一次。
3. 下载后检查 `%PDF-` 文件头、PyMuPDF 页数、首页精确题名、DOI/元数据、正文文本量和 SHA-256。
4. 不能只用文件名或标题词覆盖率判断成功；`*_sm.pdf`、Supplementary Materials、审稿报告不是正文。
5. 状态建议：`downloaded_pdf_verified`、`preprint_only`、`institution_required`、`oa_no_legal_pdf_link`、`no_legal_link`。

## 常见坑

- Crossref 可能把补充材料、审稿报告、作者回复列为独立记录。
- OpenAlex 批量 DOI 查询用 `filter=doi:d1|d2`；免费额度可能限流。
- Semantic Scholar 的 `openAccessPdf` 可能只是 DOI 落地页。
- Wiley、ACS、AIP、RSC、ScienceDirect、Science 可能返回 Cloudflare 或 403。
- PMC 正文页可能 403，但 Europe PMC XML、PMC OA S3、机构库可能可用。
- 机构库 handle 页需要解析 `bitstream`、`data/file` 或 DSpace API。
- 出版年可能不同于会议年份；题名相似不等于同一篇。

## 趋势计量

`trend_scan.py` 使用 OpenAlex 标题检索，适合判断量级，不替代 WoS/Scopus 精确检索。2026 年数据可能有索引滞后，比较年度时要注意。
