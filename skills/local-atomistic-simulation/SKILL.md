---
name: local-atomistic-simulation
description: 在本机 Windows/WSL 上做原子模拟或审查计算结果。适合 CsSnI₃、FASnI₃ 等锡基钙钛矿的结构弛豫、碘/锡空位筛选、离子迁移 NEB、MD 扩散分析，以及用 MatterSim、DPA4、MACE、GRACE 和 QE 交叉核验。纯文献与器件数据分析交给对应科研技能。
---

# 本地原子模拟

先说清目标量和比较对象。沿用用户指定的材料、晶相、结构、缺陷电荷态与实验条件。结合已有文件补全信息，只在缺失项会改变结论时追问。按任务选择下列入口，完成目标即可。

## 本机入口

从仓库根目录在 PowerShell 7 设置路径，将 ./atomistic 替换为已有计算目录。该目录下 envs/ 放各后端的 Python 环境，models/ 的权重文件名见 scripts/run_model.py，benchmark/ 放自备输入。基础依赖为 ASE、NumPy，枚举位点另用 spglib ≥ 2.5。结果放在当前项目的新目录，基准目录只作输入。

```powershell
$sim = (Resolve-Path ./skills/local-atomistic-simulation/scripts).Path
$env:ATOMISTIC_ROOT = (Resolve-Path ./atomistic).Path
$root = $env:ATOMISTIC_ROOT
$py = "$root/envs/mattersim-win/Scripts/python.exe"
$bench = "$root/benchmark"
```

- **单点或弛豫**。调用 [run-model.ps1](scripts/run-model.ps1)。单点用 `-Steps 0`，默认弛豫固定晶胞，体相变胞加 `-RelaxCell`。示例是 COD 4117959 室温黑相 CsSnI₃ 主占位 20 原子，用其他样品时显式传 `-Structure`。部分占位 CIF 先记录有序化选择并核对化学计量，示例处理只适用于该样品。
- **空位、掺杂或构型比较**。按 [位点与双模型核验](references/screening.md) 生成代表结构、核对同帧能量和力。已有 QE 单点可直接复用。
- **离子迁移、NEB 复核或 MD**。按 [迁移与扩散](references/migration.md) 检查原子映射、路径能量或扩散区间。旧试点中的反向势垒字段有误，优先读逐图像能量。
- **器件机制**。涉及锡基 FET 时结合 `perovskite-transistor-research` 的实验条件。把空位位点偏好、离子迁移、Sn²⁺ 氧化和偏压应力后的 |ΔV_TH| 分开验证。需要设计实验时给出最能区分解释的对照，如匹配晶相和接触后，将碘深度分布、XPS 锡价态与同批器件的漂移及恢复对照。

```powershell
& "$sim/run-model.ps1" -RelaxCell -Steps 60 -Fmax 0.02 -OutputPath ./CsSnI3-relaxed.extxyz
```

## 选择模型和报告

默认使用 MatterSim，可用 `-Backend` 或 `benchmark/default-backend.txt` 指定后端。按研究对象用已知结构和参考能量、力做小规模核验，逐个加载模型。权重许可以发布页为准。

中文报告先回答能判断到哪一步。列明构型来源、模型及权重、计算条件、单位、收敛与误差，链接原始结构、日志和结果。单点报告能量和力，优化另报步数、末态最大力与优化器收敛状态；变胞还核对应力。达到步数上限仍未收敛的样本保留记录、移出排序。模型相对排序翻转、局域配位改变或证据不足时标为未判定，指出哪个参考计算能区分解释。

[实验结构 COD 4117959](https://www.crystallography.net/cod/4117959.html) · [DPA4 权重](https://huggingface.co/deepmodelingcommunity/DPA4-OMat24) · [MACE 模型](https://github.com/ACEsuit/mace-foundations) · [方法参考 AtomisticSkills 5a870a58](https://github.com/learningmatter-mit/AtomisticSkills/tree/5a870a583c179d9b9ee843e7cbde116a6110b4c7/skills)
