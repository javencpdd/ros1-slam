# R3-04A · 步态决策与门值纯模块迁入 `navigation/robots/gait`（2026-12-05）

## 1. 卡片与基线

| 项 | 值 |
| --- | --- |
| 任务卡 | `T-20261205-15` |
| plan_id | `R3-04A`（R3-04 第一切片） |
| 基线 | `b76d29a7`（R3-03C2 独立复核提交） |
| 持有者 | `qoder` session `c561bf83-…`，代次 1 |
| 施工提交 | 本目录同批切片提交（见卡片「完成提交」） |
| 目标 | `gait_gates.py` / `gait_decision.py` 从 `nav_platform/framework` 迁入可安装包 `navigation/robots/gait/robots_gait`，更新守卫节点导入与构建登记，重建代际并在无源码环境验证安装态导入 |

## 2. 改动面（9 个受控文件）

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| `navigation/platform/nav_platform/framework/gait_gates.py` → `navigation/robots/gait/robots_gait/gait_gates.py` | R100 | 纯迁移，字节不变（sha 对照见 `r304a_sha256.txt`） |
| `navigation/platform/nav_platform/framework/gait_decision.py` → `navigation/robots/gait/robots_gait/gait_decision.py` | R100 | 纯迁移，字节不变 |
| `framework/tests/test_gait_gates.py` → `navigation/robots/gait/tests/test_gait_gates.py` | R092 | 导入改 `robots_gait.gait_gates` |
| `framework/tests/test_gait_decision.py` → `navigation/robots/gait/tests/test_gait_decision.py` | R085 | 导入改 `robots_gait.gait_decision` |
| `navigation/robots/gait/robots_gait/__init__.py` | A | 包声明（纯 Python，无 ROS） |
| `navigation/robots/gait/pyproject.toml` | A | `robots-gait 0.1.0`，setuptools>=61 |
| `framework/nodes/stair_gait_guard_node.py` | M | 导入改 `robots_gait`；保留源码树 shim（`navigation/robots/gait` 存在时前置，安装态自动失效） |
| `ws/src/navigation/verification/verification/catalog.py` | M | 新增 `safety.gait_pure`；`safety.gates` 移除已迁出的 `test_gait_gates` 并补 `navigation/robots/gait` pythonpath；顺手修复 `safety.pose_safety` 迁移遗留的旧 cwd/pythonpath（见 §6） |
| `tooling/build/profiles.json` | M | `python_packages` 新增 `"robots_gait": "navigation/robots/gait"` |

`test_gait_guard_wiring.py` 无需改动：节点自身 shim 与 catalog pythonpath 已覆盖源码树/安装态两种解析。未改任何判据门值、默认参数或话题语义；`declared` 零回归由两份单测与 wiring 单测兜底。

## 3. 构建代际与安装身份

| 项 | 值 |
| --- | --- |
| 代际 `build_key` | `825b994147520a3443bf06723d741f00174f407a6043be67aa22d62d75df47bd` |
| identity.json sha256 | `2aa0115127d3359f256678c83ecc283c34ec59aa0e620373667ea37ce47dd503` |
| install/setup.bash sha256 | `42e35f97c20127488ca0b80af92e9711e37a5cadcd381e5a8b7968dba58864a9` |
| python_packages.sha256 摘要 | `bf55dcd9906a007f2e13c87b3304971bf3f6830a653a3d0c64fb84c37ca4f4d0` |
| environment_sha256 | `3ea6015f45e4d526053bc7e83f118e12f33eddd3e42edba1a5f476a080393a86` |
| builder_sha256 | `b2f42a4b855f07cbf363e403534b516993a0a706784db5860372d3c20eb01d7e` |
| profiles_sha256 | `4dafb40b3c0b349e07703f3e97f4f6aa957f3feb3c24fd5fe8f823fc81a564be` |
| python | 3.8.10 |
| `verify_install.py` | `VERIFY_RC=0`（见 `r304a_nosource_container.txt` 末行） |

三项摘要与 `install.ready.json` 内记录逐一相符；安装树含 `dist-packages/robots_gait/` 与 `robots_gait-0.1.0.dist-info/`。
源码 / devel / install 三处 `__init__.py`、`gait_gates.py`、`gait_decision.py` sha256 全等；节点源码与 install/share 副本 sha256 全等（`r304a_sha256.txt`）。

## 4. 无源码容器验收（核心判据）

容器内以空目录屏蔽 `/opt/ros1-slam/navigation` 与 `/opt/ros1-slam/ws/src`（`NAV_SRC_COUNT=0`、`WSSRC_COUNT=0`），仅 source 本代际 `install/setup.bash`：

- `robots_gait.__file__` → `…/825b9941…/install/lib/python3/dist-packages/robots_gait/__init__.py`；
- `resolve_gates` 默认 `source=declared`；`GaitDecision` 输出 `high_step`，超限拒绝 `step_too_high`；
- 安装态节点文件可导入，`node._gait_gates.__file__` 同样指向该代际 dist-packages；
- `rosrun`/`find_node` 解析到该代际 `share/nav_platform/framework/nodes/stair_gait_guard_node.py`；`rospack find nav_platform` 指向该代际 share。

读数全文：`r304a_nosource_container.txt`。

## 5. 回归读数（宿主）

| 套件 | 读数 | 日志 |
| --- | --- | --- |
| `robots_gait` 纯模块（gates 7 + decision 7） | `Ran 14 tests … OK` | `r304a_host_gait_pure.log` |
| `safety.gates`（evt 18 + wiring 9） | `Ran 27 tests … OK` | `r304a_host_safety_gates.log` |
| 节点邻居回归（stair_ahead / terrain_observer / wiring / evt） | `Ran 46 tests … OK` | `r304a_framework_neighbors.log` |
| verification CLI `safety.gait_pure` + `safety.gates` | 双 PASS，`verdict: PASS` | `r304a_safety_cli.log` |
| verification CLI `safety.pose_safety`（catalog 修复后） | PASS，`verdict: PASS` | `r304a_safety_pose_cli.log` |

## 6. 边界与非阻断观察

- `safety.pose_safety` 的 cwd/pythonpath 仍指 `nav_platform/common`（该目录已无此测试，属 R3-03C 迁移遗留），本卡顺手改为 `navigation/algorithms/common/pose_safety` 并复跑 PASS。
- safety 全计划在**裸宿主**仍会因 `nav_platform`/`navigation_interfaces` 未入 PYTHONPATH、部分 framework 测试缺 `nav_maps`/`nav_msgs` 而红；在**source 代际**环境又会因 `evt_gates._selftest` 按模块路径找 `configs/` 而红。两者均为既有环境债，与本卡迁移无关，未在本卡扩大处理；定向 suite 已用显式 PYTHONPATH 全绿。
- `configs/lite3/GAIT_RUNTIME_WIRING.md` 仍按历史位置描述 `framework/gait_gates.py`，属接线历史文档，未改；如需修订另开文档卡。
- Notion 写回仍无工具通道，待人工同步本目录。

## 7. 证据清单

| 文件 | 内容 |
| --- | --- |
| `r304a_identity.txt` | identity/ready 原文与三哈希复算 |
| `r304a_nosource_container.txt` | 无源码容器探针 + rosrun/rospack + verify_install |
| `r304a_sha256.txt` | 迁移字节等价、src/devel/install、节点副本、改动清单哈希 |
| `r304a_host_gait_pure.log` | 纯模块 14 项 |
| `r304a_host_safety_gates.log` | safety.gates 27 项 |
| `r304a_framework_neighbors.log` | 邻居 46 项 |
| `r304a_safety_cli.log` | CLI 双 suite PASS（含 verbose 明细） |
| `r304a_safety_pose_cli.log` | CLI pose_safety PASS |
| `r304a_safety_plan_sourced.log` | 全 safety 计划在 source 代际下的既有环境债留档（非阻断） |
