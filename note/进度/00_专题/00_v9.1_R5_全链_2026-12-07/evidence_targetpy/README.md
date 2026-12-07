# R5-01K 目标解释器（Python 3.8）quick 复跑（2026-12-07）

- 容器 `ros1-slam:noetic-sim-builder`，仓库只读挂载，`PYTHONPATH=navigation/verification`；12 计划 `--quick`。
- 首轮：mapping/localization/global_planning/local_planning/safety/integration/perception/terrain/tracking/traversability PASS；navigation FAIL（3 错误）；map_views INVALID（声明 NOT_RUN）。
- 根因：`navigation.bt_policy` 测试使用 `ast.unparse`（Python 3.9+），目标 Python 3.8 无此属性。
- 修复：该测试改用本地 `_call_name` 渲染（Name/Attribute），88 项在 3.8 下 OK；`navigation --quick` 容器复跑 → PASS 5/5（`navigation_after_fix.json`）。
- 结论：目标解释器下 12 计划 = 11 PASS + map_views 声明 NOT_RUN。仍非正式 R5（源码树、非安装态、R4-07 签字未完成）。

## 修复后容器终值

- `navigation --quick`（3.8，修复后）→ **PASS 5/5**（`navigation_after_fix.json`；JSON 前有 entrypoint banner，解析文件 `navigation_after_fix.json.parsed`）。
- 12 计划容器终值：**11 PASS + map_views 声明 NOT_RUN**（同宿主矩阵）。
