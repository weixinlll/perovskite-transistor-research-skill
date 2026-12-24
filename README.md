# Perovskite Transistor Research Skill

![p 型 TFT 器件结构与电压预算示意](docs/images/structure.svg)

一个面向**锡基/金属卤化物钙钛矿晶体管研究**的个人科研工作流技能，覆盖：

- 文献扩散检索与趋势计量
- 合法全文获取与 PDF 核验
- 人工重译、结构化解析和原版+中文 PDF 文献库
- 本地 MLIP/DFT 原子模拟
- p 型 TFT 接触压降、饱和区判别、迁移率反向设计及敏感性分析
- 缺陷形成能、离子迁移 NEB、MLIP 验证与 MD 分析
- 实验设计、数据规范和论文写作
- AI 辅助的材料设计、工艺优化和表征分析

## 工作流总览

```mermaid
flowchart LR
    A[文献检索] --> B[PDF 核验]
    B --> C[双语解析与结构化文献库]
    C --> D[器件输运建模]
    C --> E[原子模拟与缺陷/NEB]
    D --> F[实验设计与数据规范]
    E --> F
    F --> G[QC 与可复现分析]
    G --> H[论文写作与复核]
```

## 仓库结构

```text
skills/local-atomistic-simulation/    # 可选，独立使用或与主技能并列安装
skills/perovskite-transistor-research/
├─ SKILL.md
├─ references/
│  ├─ literature-workflow.md
│  ├─ translation-and-pdf.md
│  ├─ simulation-workflow.md
│  ├─ device-transport.md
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
│  ├─ fet_transport.py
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

从 [器件建模](skills/perovskite-transistor-research/references/device-transport.md) 开始做迁移率设计。从 [原子模拟](skills/local-atomistic-simulation/SKILL.md) 开始做空位、同帧复核与 NEB 分析。原子分支参考 [AtomisticSkills](https://github.com/learningmatter-mit/AtomisticSkills/tree/5a870a583c179d9b9ee843e7cbde116a6110b4c7/skills) 的任务拆分和路径检查方法。按需配置外部环境与模型权重。

```text
/perovskite-transistor-research 检索近两年锡基钙钛矿神经形态晶体管，判断值得做的方向
```

```text
/perovskite-transistor-research 核验这些 PDF，提取 DOI，并生成结构化中文摘要
```

```text
/perovskite-transistor-research 用 MatterSim 和 DPA4 交叉核对 CsSnI3 晶胞，关键结果再用 QE 校准
```

## 示例输出

### 器件建模

![100 μm 基线、接触电阻减半、140 μm 与 200 μm 设计的模型曲线](docs/images/designs.svg)

*基于文献参数的计算结果，不是新的实验测量。*

### 文献曲线校准

![文献曲线数字化点、模型拟合与留出点](docs/images/calibration.svg)

*原始测量数据来自 Jeong et al., Science Advances 12, eaeh2062 (2026), DOI: 10.1126/sciadv.aeh2062。*

### 迁移率提取方法

![固定窗口、端点法与线性方法的迁移率提取](docs/images/profiles.svg)

### 动态场景

![扫描速率迟滞与恒定偏压保持率的设定情景](docs/images/dynamics.svg)

*右侧为配置的数值情景，不是实测寿命或稳定性结果。*

## 脚本

在 `skills/perovskite-transistor-research` 目录执行。器件示例只需 NumPy。空位脚本依赖 ASE、spglib ≥ 2.5 和相应势函数，输入需已消除部分占位，`--sites` 限制不等价位点数量。默认报告已收敛位点的相对能量，指定同一能量参考的 `--chemical-potential` 后才估算中性形成能。

```bash
python scripts/search_public.py --query "tin perovskite transistor" --query "perovskite neuromorphic" --wide
python scripts/trend_scan.py --query "perovskite transistor" --query "perovskite memristor" --from-year 2025 --to-year 2026
python scripts/verify_pdf.py paper.pdf --doi 10.1038/example
python scripts/defect_screen.py --backend mattersim --model-path model.pth --structure ordered.extxyz --outdir vacancy-screen --supercell 2,1,2 --sites 3
python scripts/fet_transport.py --width 1000 --length 100 --ci 10 --mu 80 --threshold 2 --pair 120 --output demo-p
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

在新实验目录运行 init 一次。对于 p 型实测数据，在 protocol.json 中设置 `"polarity": "p", "fit_gate_axis_V": [5, 40], "on_gate_axis_V": 40, "primary_endpoint": "abs_delta_vth_V"`，窗口和导通门槛使用 −VGS，输出带符号的阈值电压。每段扫描按采集顺序严格单调，每个器件每个阶段对应一个文件，文件名作为入库 ID。重复导入同名文件会更新指标。默认合成演示使用 n 型及带符号的漂移。

## 说明

趋势脚本基于 OpenAlex 标题检索，数量只用于量级判断，不替代 Web of Science/Scopus 的系统综述。2026 年数据可能存在索引滞后。

缺陷/NEB 与 MD/MLIP 验证的方法框架参考 [MatClaw](https://github.com/DingyangLyu/MatClaw)（Apache-2.0），并针对锡基钙钛矿和本机环境改写；未直接复制其示例数值或未验证脚本。
