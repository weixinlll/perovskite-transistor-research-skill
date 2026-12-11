# 本地配置示例

复制为 `local-profile.md` 后填写；`local-profile.md` 不会提交到 GitHub。

```yaml
language: zh-CN
research_focus: tin-based perovskite transistors
literature_root: <PATH_TO_LITERATURE_LIBRARY>
simulation_root: <PATH_TO_SIMULATION_ENV>
project_root: <PATH_TO_CURRENT_PROJECT>
os: Windows 11 + WSL
cpu_threads: 4
default_mlip: mattersim
crosscheck_mlip: dpa4
third_mlip: mace
dft_backend: quantum_espresso
pdf_layout: original_page_then_chinese_page
database_formats: [csv, sqlite, html]
```

## 本地模拟备注

- 默认后端：MatterSim 1M。
- 交叉核对：DPA4-Neo；第三核对：MACE。
- 发表级缺陷、迁移势垒和带电缺陷：QE/DFT。
- GPU 只有实际跑通后才标记可用。
