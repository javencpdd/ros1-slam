# R4-06D 目标闭包与入口负控补验（2026-12-07）

- 任务卡 `T-20261207-52`；仅执行 plan 级负控，不改源码、不产代际；证据 `evidence_g/`。
- 结果：
  - 根不存在（`no_such_pkg_zz`）→ rc=2「target root missing/ignored」。
  - 空根 → rc=2「requires explicit nonempty package roots」。
  - `--target m20` → rc=2「M20 unsupported」。
  - `--plan --clean` → rc=2「read-only and cannot be combined with --clean」。
  - 从 roots 移除 nav_platform → rc=0、42 包（显式根集变小，plan 语义允许；属配置面变更，**不是**负控失败）。
  - roots 重复 nav_platform → rc=0、43 包（循环去重；登记为配置卫生观察，非安全负控）。
- 结论：目标闭包缺失根/禁用目标/只读组合拒绝成立；重复根未拒绝属提示级缺口，记入残余。
