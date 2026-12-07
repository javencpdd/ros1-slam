# R5-01M 目标容器场景支持（2026-12-07）

- 目的：为正式 R5 提供可表达的“容器真实运行身份”。新增 `V8_VERIFY_CONTAINER=1` 受控开关：
  - catalog 增加 `container_quick/container_full` 场景；容器模式下 quick 过滤纳入 `environment='container'` 套件；
  - runner 在容器模式下执行 container 套件（host 套件的 `not_run_reason` 语义不变；默认无开关时行为完全不变）；
  - spec 场景 id 按 `container_*` 记录，JSON 可追溯。
- 修复 `localization.node_contract` catalog 路径（迁移后缺 `navigation_localization` 等 5 路径）。
- 证据：容器内 `verify localization`（full，`V8_VERIFY_CONTAINER=1`）→ **PASS 7/7**（`localization_container_full.out`）。
- 边界：仍在源码树执行（非 dist-packages 安装态）；正式 R5 的“安装态”判定与剩余套件按其判据继续。
