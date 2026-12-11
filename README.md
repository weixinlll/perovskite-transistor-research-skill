# Perovskite Transistor Research Skill

一个面向**锡基/金属卤化物钙钛矿晶体管研究**的个人科研工作流技能，覆盖：

- 文献扩散检索与趋势计量
- 合法全文获取与 PDF 核验
- 人工重译、结构化解析和原版+中文 PDF 文献库
- 本地 MLIP/DFT 原子模拟
- 缺陷形成能、离子迁移 NEB、MLIP 验证与 MD 分析
- 实验设计、数据规范和论文写作
- AI 辅助的材料设计、工艺优化和表征分析

## 仓库结构

```text
skills/perovskite-transistor-research/
├─ SKILL.md
├─ references/
│  ├─ literature-workflow.md
│  ├─ translation-and-pdf.md
│  ├─ simulation-workflow.md
│  ├─ defect-neb-workflow.md
│  ├─ mlip-validation-and-md.md
│  ├─ research-strategy.md
│  ├─ data-and-writing.md
│  ├─ best-research-workflow.md
│  ├─ automated-research-blueprint.md
│  └─ local-profile.example.md
├─ scripts/
│  ├─ search_public.py
│  ├─ trend_scan.py
│  ├─ verify_pdf.py
│  ├─ defect_screen.py
│  └─ lab_mvp.py
└─ assets/
   ├─ paper-summary-template.md
   ├─ experiment-log-template.md
   └─ paper-checklist.md
```

## 安装

### Claude Code

复制到用户级或项目级技能目录：

```text
~/.claude/skills/perovskite-transistor-research/
```

或：

```text
<project>/.claude/skills/perovskite-transistor-research/
```

### Codex / 其他代理

复制到：

```text
<project>/.agents/skills/perovskite-transistor-research/
```

本地使用时，复制 `references/local-profile.example.md` 为 `references/local-profile.md`，填入个人路径和计算环境。该文件已被 Git 忽略。

## 使用示例

```text
/perovskite-transistor-research 检索近两年锡基钙钛矿神经形态晶体管，判断值得做的方向
```

```text
/perovskite-transistor-research 核验这些 PDF，提取 DOI，并生成结构化中文摘要
```

```text
/perovskite-transistor-research 用 MatterSim 和 DPA4 交叉核对 CsSnI3 晶胞，关键结果再用 QE 校准
```

## 脚本

```bash
python scripts/search_public.py --query "tin perovskite transistor" --query "perovskite neuromorphic" --wide
python scripts/trend_scan.py --query "perovskite transistor" --query "perovskite memristor" --from-year 2025 --to-year 2026
python scripts/verify_pdf.py paper.pdf --doi 10.1038/example
python scripts/defect_screen.py --backend mattersim --model-path <model.pth> --structure CsSnI3.cif --outdir vacancy-screen --supercell 2,1,2 --sites 3
python scripts/lab_mvp.py init --root lab-mvp-demo
python scripts/lab_mvp.py simulate --root lab-mvp-demo --batches 2
python scripts/lab_mvp.py ingest --root lab-mvp-demo
python scripts/lab_mvp.py analyze --root lab-mvp-demo --unblind
```

## 原则

- 只使用公开、已授权或合法开放渠道。
- 不绕过付费墙、登录、验证码或访问控制。
- 不保存密码、验证码或浏览器会话。
- 机器翻译必须对照原版复核。
- MLIP 用于筛选，发表级结论回到 DFT。

## 实验室 MVP

`lab_mvp.py` 已用 2 批合成数据端到端跑通：32 器件、64 个原始文件、63 个通过 QC、1 个故意坏文件进入隔离区；基底级分析恢复处理效应约 5.13 V，决策为 `candidate`。

真实数据需要替换 `raw/*.csv`，每行至少包含：

```text
run_id, device_id, phase, sweep, vg_V, id_A, protocol_id, instrument_id, timestamp
```

`sweep` 使用 `forward/reverse`，`phase` 使用 `pre/post`。依赖：Python、NumPy、pandas、SciPy；Matplotlib 可选。

## 说明

趋势脚本基于 OpenAlex 标题检索，数量只用于量级判断，不替代 Web of Science/Scopus 的系统综述。2026 年数据可能存在索引滞后。

缺陷/NEB 与 MD/MLIP 验证的方法框架参考 [MatClaw](https://github.com/DingyangLyu/MatClaw)（Apache-2.0），并针对锡基钙钛矿和本机环境改写；未直接复制其示例数值或未验证脚本。
