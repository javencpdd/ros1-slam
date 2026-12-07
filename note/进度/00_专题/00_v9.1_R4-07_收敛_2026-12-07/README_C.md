# R4-07C safety/bringup 归属迁移（2026-12-07）

- 任务卡 `T-20261207-36`；扩围登记：整目录迁移 + 路径/配置引用同步（无契约语义变化）。
- `git mv ws/src/navigation/safety → navigation/platform/navigation_safety`；`git mv ws/src/70_bringup/lite3_bringup → navigation/robots/lite3_bringup`；删除空目录与 `ws/src/navigation/README.md`（内容已被顶层 navigation README 覆盖）。
- 同步：`SIM_TO_REAL_PARAM_SHEET.yaml.template`、`command_hold_smoke.py`、`catalog.py`、registry manifests/provenance、相关 README；活动面旧引用 0（根 README、ws/README、configs README 已同步；`scripts/gen_shell_pkgs.sh` 旧脚手架退役为 fail-closed 指针）。
- 证据（`evidence_c/`）：`build_plan_paths.out` 显示 `lite3_bringup` 发现于新路径、`navigation_safety` 仍在 roots；`safety_tests.out` 201 项 OK；`old_refs_active.out` 仅 README.md:1；`migration_status.txt` 变更清单。
- 未做：最终源码干净重建（R4-07 出口前置）；迁移后 x86 代际仍为 7a73a0dd（早于本次移动），待 R4-07D 重建复验。
