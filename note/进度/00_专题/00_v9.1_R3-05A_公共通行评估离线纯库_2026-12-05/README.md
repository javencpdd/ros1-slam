# R3-05A 公共通行评估离线纯库（夹具验证）· 2026-12-05

- 任务卡：`T-20261205-17`（R3-05A）
- 基线：`930d8b6870181d4b4015dda01d319811b72e3105`
- 被审提交：本提交（哈希见随后 `docs(verify)` 的 L1 报告与 Bridge done 绑定）
- 复核：待独立 L1

## 1. 范围与边界

按 v9.1 签发计划中 R3-05 在 OPN-03 完整裁决前允许的“仅批准证据或明确夹具验证离线评估/导入契约”切片，建立纯 Python 离线库：

- 输入：`TerrainObservation`（夹具观测）+ 机器人能力 profile + 条件；输出：`TraversabilityAssessment`。
- 纯库：不依赖 ROS、不接在线消费者、不写总线消息。
- **不授运动权**：结果恒带 `grants_motion: false`；CAP05 原完整 Route 门禁不变。
- OPN-03 未决：在线消费者、部署形态、真实地形源仍未裁决；本切片不代替该决定。
- 夹具能力均为合成数据（`evidence://trav_fixture/*`），不构成物理能力声明。

## 2. 实现与契约映射

组件根：`navigation/algorithms/common/traversability/`

| 文件 | 作用 |
| --- | --- |
| `pyproject.toml` | `navigation-traversability 0.1.0`，包 `navigation_traversability`，无第三方依赖 |
| `navigation_traversability/__init__.py` | 导出 `assess`、`TraversabilityError` |
| `navigation_traversability/assessment.py` | 契约实现：校验、四类判定、代价、制动边界、确定性 id |
| `navigation_traversability/fixtures.py` | 合成 robot.v2 profile（tested + allowed + report） |
| `tests/test_assessment.py` | 12 项契约夹具测试 |

对应 `docs/contracts/terrain_traversability.md`：

- 观测与评估分离：`assess(observation, context)` 不修改观测，输出独立评估。
- 单元格四类：`free`（cost 0）/ `risky`（cost = 1+利用率）/ `infeasible`（约束原因）/ `unknown`（保持 unknown，`unknown_policy: keep_unknown`）。
- 必填身份：`map_id`/`map_version`、`robot_id`/`capability_version`、`conditions`、`assessment_version`、`provenance`，来源写入 `provenance.observation_source`。
- 能力铁则：单元能力块必须 `tested` + `composition_use: allowed` + 有 `report`，否则 `E_TRAV_CAPABILITY_UNVERIFIED`；`tested_prohibited` 同样拒绝。
- 时效：`validity.max_age_s` 或 `valid_until`，过期拒绝；结果回显 `valid_until`。
- 制动边界：`stopping = v·latency + v²/(2·decel)`，超 `coverage.brake_margin_m` 即 `E_TRAV_BRAKE_BOUNDARY`，且速度不得超过 tested `max_speed_mps`。
- 确定性：`assessment_id = trav-<sha256(identity)[:16]>`，同一输入重复评估 id 一致。
- 不授运动权：`grants_motion: false`。

错误码：`E_TRAV_OBSERVATION_INVALID`、`E_TRAV_CAPABILITY_UNVERIFIED`、`E_TRAV_OBSERVATION_EXPIRED`、`E_TRAV_CONDITIONS_MISSING`、`E_TRAV_BRAKE_BOUNDARY`、`E_TRAV_UNKNOWN_AS_FREE`、`E_TRAV_MAP_MISMATCH`、`E_TRAV_ROBOT_MISMATCH`。

## 3. 构建与编目接入

- `tooling/build/profiles.json` 的 `python_packages` 新增：
  `"navigation_traversability": "navigation/algorithms/common/traversability"`。
- `ws/src/navigation/verification/verification/catalog.py` 的 `traversability.public` 占位套件已激活为真实路径/命令/产品路径，编目测试 33 项与 12 plan 结构不变。
- 安装代际：`58ac036461c6666eb9d04017f54b2c29ac89eb795511a93c4e24764e36c60248`
  - `BUILD_RC=0`（宿主侧包装输出见 `r305a_build_rc.log`；容器内日志 `r305a_build.log` 止于 install 命令）；identity.json sha256 `4fc55736a78c2730af2aa565ff651bb634b1db27017ea8117349a06d071ad2c1`（与 install.ready 内 `identity_sha256` 一致）；install.ready.json sha256 `26b9486a0b9bb54908b09a11b57ed20c788ce22eec0280a4d880e4dc558ffee6`。
  - 构建日志：`r305a_build.log`。

## 4. 测试读数（宿主）

| 套件 | 命令 | 结果 |
| --- | --- | --- |
| 库单测 | `python3 -B -m unittest discover -s navigation/algorithms/common/traversability/tests -v` | Ran 12, OK（`r305a_unittest_lib.log`） |
| 编目单测 | `python3 -B -m unittest tests.test_verification` | Ran 33, OK（`r305a_catalog_test.log`） |
| CLI | `python3 -B -m verification verify traversability --verbose` | verdict PASS（`r305a_verify_cli.log`） |

## 5. 安装态探针（无源码回退）

容器：`ros1-slam:noetic-sim-builder`；仓库只读挂载于 `/opt/ros1-slam`（不参与 `sys.path`），workspaces 只读；`cwd=/tmp`，`PYTHONPATH` 仅设代际 `install/lib/python3/dist-packages`。

- `SYS_PATH_ROSLAM` 仅列出该代际 dist-packages，无任何源码路径回退。
- `MODULE_FILE = <GEN>/install/lib/python3/dist-packages/navigation_traversability/__init__.py`。
- 合法夹具：四类 `["free","risky","infeasible","unknown"]`，summary 各 1，`grants_motion: false`，brake stopping 0.098667 m / margin 1.0 m，`valid_until 102.0`，`assessment_id trav-fbc07a5501eb6cca`，重复评估 id 一致。
- 8 项拒绝全部命中预期错误码：unknown_as_free、expired、map_mismatch、robot_mismatch、cell tested_prohibited、capability prohibited、speed 超限、brake margin 不足。
- `PROBE_RC=0`（`r305a_probe.log`）。
- 安装文件 sha256 与源码逐一相同：
  - `assessment.py` `6b49091c…`、`fixtures.py` `dee6d109…`、`__init__.py` `0daba342…`（`r305a_install_tree.txt` 对比 `r305a_source_sha256.txt`）。

## 6. 证据清单

- `r305a_source_sha256.txt`：五个源码文件的 sha256
- `r305a_unittest_lib.log`、`r305a_catalog_test.log`、`r305a_verify_cli.log`
- `r305a_build.log`：容器内代际构建日志；`r305a_build_rc.log`：宿主侧构建完成输出（BUILD_RC=0）
- `r305a_generation_identity.json`、`r305a_install_ready.json`、`r305a_generation_sha256.txt`
- `r305a_probe.log`：安装态 import/行为探针
- `r305a_install_tree.txt`：安装包文件清单与 sha256

## 7. 非目标

- 不改 `offline_capability_cost.py`、`enforcement.py` 或任何 CAP 门禁。
- 不新增在线节点、launch、manifest 消费者。
- 不宣称任何物理通行能力；`2D 调优` 与在线防火墙仍按 v9.1 后续工作包处理。
