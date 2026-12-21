# 位点与双模型核验

沿用技能入口的 PowerShell 变量。下列示例各自独立，`--output` 接受新目录。保留输入和输出的对应关系。ASE 对多帧文件默认取最后一帧，指定帧先单独导出。

## 空位和掺杂

用 [vacancy_sites.py](../scripts/vacancy_sites.py) 从已确认收敛的有序体相出发。示例沿用本机中性碘空位小样本的超胞尺寸。

```powershell
$bulk = "$bench/crosscheck-mattersim-CsSnI3-COD4117959.extxyz"
& $py -B -X utf8 "$sim/vacancy_sites.py" $bulk --element I --repeat 2 1 2 --output ./sites
```

- 输出 `bulk.extxyz`、每个对称等价类的空位初态及 `sites.json`。索引从 0 起，指向删除前的超胞。用 `--element Sn` 可换成锡空位。仅处理无约束、三维周期、中性非磁性体相。保留原子坐标、对称容差、晶相和有序化方案。
- 本例在 `--symprec 0.01` Å 下得到 Pnma、80 个原子、两类 I 位点，简并度 32 和 16。实际 FA 取向、掺杂、表面和弛豫畸变可能打破对称性。分组敏感时检查局域配位与容差。切勿按原子数组等间距抽样并称为不等价位点。
- 筛选局域稳定性时，从相同初态分别用 `run-model.ps1 -Backend mattersim` 和 `-Backend dpa4` 固定同一晶胞弛豫，各存结构与日志。核对最终空位位置和 Sn–I 配位，合并落入同一极小值的起点。关键位置可从不同微扰或 FA 取向复算，检查超胞尺寸效应。
- 同种空位在同一母相、超胞、化学计量和电荷下，按每个模型自己的 `E_def(B) − E_def(A)` 排序。旧试点 `vacancy_formation_eV` 用平均每原子能量作参考，对 CsSnI₃ 和 FASnI₃ 应回到 `defect_energy_eV` 比较同组成位点。检查实际力阈值和收敛记录。
- 改变组成时，定义 `Δn_i = N_def,i − N_bulk,i`。中性形成能为 `E_def − E_bulk − Σ Δn_i μ_i`，去掉一个碘对应 `+μ_I`。交代元素库、竞争相、富碘/贫碘边界及同一理论水平。带电缺陷另做 DFT 电荷态、带边、费米能级、势对齐与有限尺寸处理。比较 SnF₂ 添加或 Cl 取代时，明确占位假设和对照，区分添加量与晶格实际掺入量。

## 同构型复核

[compare_frames.py](../scripts/compare_frames.py) 对同组成的 A、B 各做固定几何单点。典型用途是比较一次位移或两种已弛豫几何。下例复用保存的两帧结构和 QE 输出。

```powershell
$q = "$bench/qe-CsSnI3"
& $py -B -X utf8 "$sim/compare_frames.py" "$q/bulk.extxyz" "$q/iodine-x0p10A.extxyz" --qe "$q/bulk.out" "$q/iodine-x0p10A.out" --output ./pair-qe
```

自有构型按 A、B 顺序替换。没有相匹配的 QE 参考就省略整组 `--qe`，按需在末尾加 `--models mattersim dpa4 mace`。读取 `summary.json`、各模型日志和带能量及力的 extxyz。每个模型在独立环境加载一次。只在汇总成功后使用结果，失败先查对应日志。

- 能量取同模型 `E_B − E_A`，单位 eV/整帧。跨模型看能差的方向、差距与同帧力分量 RMSE（两帧所有笛卡尔分量合并，eV/Å）。独立模型的总能零点不同。模型间分歧只表示一致性，误差需比较独立参考。
- 本机 20 原子 CsSnI₃ 中一颗碘沿 x 移 0.10 Å，MatterSim、DPA4、QE 的能差分别约 14.37、12.46、28.82 meV。两模型同向且接近，均低估该位移代价。这两帧只检验局部响应，缺陷、不同晶相或过渡态需相应参考。
- `--qe` 要求每个输出含一次已收敛且正常结束的 SCF，并含力。脚本核对原子顺序、晶胞、PBC 和坐标。另查输入中泛函、赝势、截断能、k 点、展宽、电荷、自旋及 SOC 设置是否可比。基准采用 PBE、Γ 点、30/180 Ry，尚缺参数收敛验证。
- 新算 QE 时用 WSL Ubuntu 中的 `/mnt/e/appdata/科研计算/benchmark/qe-local.sh`。参考 `qe-CsSnI3` 中的输入，在独立工作目录重设赝势路径、prefix 和 scratch。样例 `run.sh` 会回到原目录覆盖两个输出。优先挑能改变排序或实验选择的构型，先看单帧 SCF 代价再扩展。
