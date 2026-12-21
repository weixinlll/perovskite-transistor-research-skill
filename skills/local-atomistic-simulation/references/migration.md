# 迁移与扩散

## 复核已有 NEB

沿用入口的 PowerShell 变量。[neb_profile.py](../scripts/neb_profile.py) 读取 JSON 中按路径顺序排列、含两端点的 `relative_energies_eV` 数组。使用同一能量零点。只有拟合峰值时，先从轨迹恢复最后一整组图像能量。

```powershell
& $py -B -X utf8 "$sim/neb_profile.py" "$bench/ai-research-pilot/mattersim/neb_results.json"
```

- 离散峰高取 `max(E) − E_initial` 和 `max(E) − E_final`。ASE 默认 `forward_fit, delta = NEBTools(images).get_barrier()`，其中 `delta = E_final − E_initial`，`reverse_fit = forward_fit − delta`。离散值与拟合值分别标注，核对同一峰的正反差等于端点能差。
- 旧试点 7 幅图像的端点差约 −0.0477 eV，被旧脚本写入了 `reverse_barrier_eV`。按逐图像能量，正反向峰高分别约 0.3017、0.3494 eV。另有内部图像低于两端，先核查端点、潜在中间态和路径几何。只有能量表时只给数值复核，标明路径可信度待核验。
- 上游 AtomisticSkills `chem-neb-barrier` 的 `n_images` 指中间图像数，旧本地 JSON 中同名字段含端点。比较时写明两种计数。

## 新算碘空位迁移

1. 先定义跳迁的离子、原位、目标空位和周期方向。两端晶胞、原子数、元素顺序、约束和电荷态一致。保存母体索引到缺陷结构的映射。用同一原子列表移动迁移离子，逐原子核对跨界位移及 FA 分子完整性。
2. 分别弛豫两端，检查末态是否回到同一极小值，记录实际最大力和局域配位。先确认相邻跳迁的最小镜像，指定跨多个晶胞的路径则显式展开。普通周期近邻跳迁可用 ASE `neb.interpolate(method="idpp", mic=True)`，检查每帧近接和插值方向。
3. 常规 NEB 稳定后再做 CI-NEB。保留端点与两阶段收敛布尔值、最大投影力、阈值、完整轨迹、每幅图像能量及索引。最高点在端点、出现多峰或陷入更低中间态时，检查反应坐标并考虑分段求解。
4. MLIP 筛路径。关键数值检查图像密度、超胞和电子结构参数收敛，以同路径 DFT-NEB 复核。零温单跳势垒、有限温度扩散活化能与器件迟滞各有独立的观测条件。[QE NEB 文档](https://www.quantum-espresso.org/Doc/neb_user_guide/)

## MD 与扩散

- 依据晶相的稳定温区选择温度。监测 Sn–I 配位、FA 完整性、体积及温度，分离热化与生产段。发生相变或分解时分段解释，避免混合拟合。
- 交代步长、存帧间隔、系综、随机种子。展开周期轨迹，检查框架漂移，按元素、多时间原点求 MSD。面内、法向和三维分别按实际维度 d 用 `D = slope/(2d)`，1 Å²/ps = 10⁻⁴ cm²/s。
- 检查扩散线性区、独立跳跃数、拟合窗口与多起点误差。只有振动平台或跳跃过少时报告观察时间和事件数。新 MSD 实现先用已知 D 的随机轨迹验算。相同相和机制下再做带不确定度的 Arrhenius 拟合。离子示踪扩散、电导和电子场效应迁移率需分别报告。
