# R4-06C BLD 负控包（2026-12-07）

- 任务卡 `T-20261207-41`；基线 `fc3189ab`；仅执行入口负控与只读检查，不改源码、不产代际。
- 结果（`evidence_f/`）：
  - 错 `--environment-sha256 abc` → rc=2（`generated workspace layout requires a pinned environment SHA-256`）。
  - `PROFILE=core` → rc=2（x86_sim 仅 sim/dev）。
  - `SLIM=1` → rc=2（SLIM 退役，仅 0）。
  - 正常 `--plan` → rc=0，43 个包；`--plan` 对不存在 workspaces 根 rc=0 且不写盘（0 文件）——只读计划无副作用（BLD-T11 正控）。
  - `--plan --abi arm64` rc=0：layout 计划本身不拒绝 ABI；**错 ABI 拒绝必须在构建/加载层验证（BLD-T06）**，本片未做，登记 NOT_RUN。
  - 安装态 `dist-packages` 中引用 `/opt/ros1-slam/ws/src` 的 .py 数 = **0**（BLD-T02 反向源码 import 负控，正控为 44cfd73e 无源码导入 4/4）。
- 未覆盖：BLD-T03（缺包/同名/禁用角色）、T07 缓存并发/软链、T08 镜像挂载过权；保持 NOT_RUN。
