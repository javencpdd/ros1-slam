# 第二层 EST 链安装态基线（代际 `86197a0a`）

> 2026-12-05 CST，卡 `T-20261205-02`。本目录是 `m2_est_chain_probe.py` 正式入仓后的
> 真实现场一轮：主 JSON、逐帧 raw、标定 A/B 离线复算、运行日志与代际身份。
> 探针字段定义见 [`scripts/verify/m2_est_chain_probe_fields.md`](../../../../../scripts/verify/m2_est_chain_probe_fields.md)，
> A/B 定义见 [`scripts/verify/m2_extrinsic_ab_fields.md`](../../../../../scripts/verify/m2_extrinsic_ab_fields.md)。

## 1. 身份与绑定

| 项 | 值 |
| --- | --- |
| 安装代际 | `86197a0a1468f5d6c1f01788d7a274e335e96689ad8f39f8637c672a61505085` |
| 代际身份文件 | `generation_identity.json`（sha256 `a675b6fe…`，与 `install.ready.json` 的 `identity_sha256` 一致） |
| 安装完成标志 | `generation_install_ready.json`（sha256 `d76801b5…`） |
| 探针运行时仓库 HEAD | `cab5d93d0607d55a3eed5a76a5f32c5e71bb5689`（探针退出与 `git_status` 修复；安装侧由代际键绑定，未按此提交重建） |
| 探针脚本 blob | `e89c4894ca5b…`（= 主机 `scripts/verify/m2_est_chain_probe.py` 实测 sha256） |
| 安装侧外参文件 | `robot_extrinsics.installed.json`，sha256 `5ad7ee94…`，与仓库 v1 文件逐字节一致 |
| 主轮 raw | `run_main_cab5d93d/m2_est_chain_probe.raw.jsonl`，sha256 `a06de110…`，4370 行 |
| 主轮 JSON | `run_main_cab5d93d/m2_est_chain_probe.json`，sha256 `a9ec474a…` |
| 主轮 A/B | `run_main_cab5d93d/m2_extrinsic_ab.json`，sha256 `14303807…`，`verdict=PASS` |

代际键由导航包源码计算；`scripts/verify` 不进入安装包，`05654c20`/`cab5d93d` 两次探针提交
不改变代际，故沿用 02:05 构建的 `86197a0a` 安装空间。

### `identity.git_dirty=true` 的解释

容器只把仓库的 `navigation/ scripts/ note/ ...` 等子树 bind mount 进 `/opt/ros1-slam`，
`.gitignore`、`README.md`、`docs/`、`web/` 等 30 个跟踪文件不在容器工作区，且 `.gitignore`
缺失使被其覆盖的挂载数据（`data/maps/...`）显示为未跟踪。运行时 `git status --porcelain`
分类计数为 `entries=378, deleted=30, modified=0, untracked=348, other=0`；HEAD 与主机一致
（`cab5d93d`），探针 blob 与主机一致。**该 dirty 是容器挂载裁剪，不是人为改动。**
该分类计数由 `cab5d93d` 起写入 `identity.git_status`，旧 JSON 没有此字段。

## 2. 运行口径

- 底座：`M2_ISOLATE_GT=1 M2_MAP_SPAWN_X=5.2 M2_MAP_SPAWN_Y=2.45 M2_MAP_SPAWN_Z=0.45
  bash docker/sim.sh base m2`；私域 master `11441` / gazebo `11451`。
  容器 entrypoint 会注入旧代次环境，运行脚本先 `unset _ROS1_RUNTIME_ENV_DONE
  ROS_PACKAGE_PATH PYTHONPATH LD_LIBRARY_PATH CMAKE_PREFIX_PATH` 与 Gazebo 路径，
  再以 `env -i` 最小环境启动；`NAV_INSTALL_PREFIX=<代际>/install`。
- 门控中继：`run_gate_relay.py __name:=lio_gate _in_topic:=/Odometry
  _out_topic:=/Odometry_gated _tf_parent:=camera_init _tf_child:=body _enabled:=true`。
- 定位适配器：`run_localization_source.py _source:=faster_lio
  _lio_topic:=/Odometry_gated _pose_topic:=/v8/local/pose _quality:=converged
  _lio_to_map:=true _lio_origin_x:=5.2 _lio_origin_y:=2.45 _lio_origin_z:=0.45
  _lio_origin_pitch:=0.2617993877991494 _t2_source:=extrinsics
  _extrinsics_file:=<install>/share/nav_platform/configs/lite3/robot_extrinsics.json
  _publish_tf:=true _pose_plan_topic:=/v8/local/pose_plan _plan_ref_z:=-0.11
  _frame:=map _max_age_s:=1.0 _eval_gt_topic:=/sim/odom_gt`。
- 探针：`m2_est_chain_probe.py --seconds 120 --skip 5 --pair-tol 0.02
  --git-root /opt/ros1-slam`。`_eval_gt_topic` 只做统计配对，不进位姿。
- 墙钟 120.23 s，仿真跨度 54.489 s（RTF≈0.453）。

## 3. 主轮读数（`run_main_cab5d93d`）

### 3.1 计数与频率（按消息戳，非墙钟）

| 项 | 读数 |
| --- | --- |
| `/rslidar_points` | 546 帧 / **9.982 Hz** / 5223.99 点/帧（5184–5275） |
| `/livox/imu` | 10939 帧 / **199.996 Hz** |
| `/Odometry`（原始 LIO） | 546 帧 / 9.982 Hz |
| `/v8/local/pose`（EST） | 545 唯一戳 / 546 条 / **9.984 Hz** / 最大间隔 **0.207 s** |
| `/sim/odom_gt`（GT） | 2734 帧 / 50.0 Hz |
| `/v8/local/localization_status` | 2926 帧 / `ok=2926` / `ok_false=0` / 解析失败 0 |

配对 544 对 / 545 EST 帧（`pair_quality=0.998`）；稳态窗口（EST 首帧后 5 s）**n=495**。
末帧状态面 `ok=true`、`quality=converged`、`fresh=true`、`model_check=ok`、
`calibration_id=lite3-m2-mid360-factory-20261128`；`rejected` 四类与 `duplicate` 累计计数全 0，
`samples=563`。`status_last.age_s=-0.508` 表示该状态消息在探针截止后才被回调处理，仅作末帧状态快照。

### 3.2 TF 实读（`rospy.Time(0)`）

| 边 | xyz (m) | rpy (deg) |
| --- | --- | --- |
| `map→camera_init` | 5.2 / 2.45 / 0.45 | 0 / 15 / 0 |
| `camera_init→body` | 0.20422 / −0.09902 / 0.06634 | 0.073 / −0.088 / −0.067 |
| `body→base_link` | 0.077 / −0.02329 / −0.28429 | 0 / −15 / 0 |
| `base_link→rslidar` | 0 / 0 / 0.34 | 0 / 15 / 0 |
| `map→base_link` | 5.41565 / 2.32796 / 0.16667 | 0.053 / −0.088 / −0.084 |

### 3.3 稳态 EST vs GT（同参考点 `base_link`）

| 项 | 读数 (m) |
| --- | --- |
| `dx`（EST−GT） | **+0.2355 ± 0.0300**（0.1796–0.2986） |
| `dy` | **−0.1243 ± 0.0092**（−0.1526 – −0.0957） |
| `dxy` | **0.2666 ± 0.0287**（0.2174–0.3286） |
| `dz` | **0.0623 ± 0.0138**（−0.0163–0.0973），斜率 −1.09e-4 m/s |
| EST z | 0.1723 ± 0.0138（0.0937–0.2073） |
| GT z | 0.1100 ± 0.0000 |
| 原始 Odom z（同配对） | **0.0770 ± 0.0174**（−0.0073–0.1227） |
| 不变式残差 `max‖EST − T1∘Odom∘T2‖` | **0.0**（n=495） |

不变式残差为 0 说明适配器链只有 T1∘Odom∘T2，变换实现没有引入误差；EST 与 GT 的差全部来自
Odom 本身与静态口径。

## 4. 标定 A/B 离线复算（同一份 raw）

`m2_extrinsic_ab.py` 用同一份 raw 的逐帧 Odom/GT/T1，仅替换 T2 重算：

| profile | T2 `body→base_link` xyz (m) | dz 均值 | dxy 均值 |
| --- | --- | --- | --- |
| `production`（工厂外参） | 0.076998 / −0.02329 / −0.284295，rpy −15° | **0.0623** | 0.2666 |
| `sim_zero_body`（仿真 body=identity） | 0.087998 / 0 / −0.328415，rpy −15° | **0.0169** | 0.2558 |

逐帧配对差（production − sim_zero_body）：`dx=+0.0007`、`dy=−0.0233`、`dz=+0.0455`，
**norm 恒为 0.0511（std=0）**；A/B 不变式残差 0，`verdict=PASS`。差值与 LIO 漂移无关，
是两组标定的常量差。

### 4.1 dz 的逐项分解（本窗口，可复算）

`dz = T2 常量 + [raw_z·cos15° − dx·sin15°] + 残差`

- T2 常量（A/B 配对差）＝ **+0.0455 m**
- 投影项＝0.0770×0.9659 − 0.2355×0.2588 ＝ **+0.0134 m**
- 残差＝0.0623 − 0.0455 − 0.0134 ＝ **+0.0034 m**（用未舍入值算得 0.00346）

本窗口原始 LIO z 自身漂了 +7.7 cm，经水平漂移 +23.6 cm 的 15° 投影抵消掉 6.1 cm，
再叠加 4.55 cm 标定常量，得到实测 6.2 cm。**旧 L1 窗口（下方 §5 的 A 轮）raw z≈0，
“dz 不是 LIO z 误差”只对那一窗成立；本窗口不能沿用该措辞。**

## 5. 轮间对照（同代际、同 launch）

`run_compare_05654c20/` 是同日同代际、探针修复前的首轮（提交 `05654c20`，git blob
`a1208bb4…`），保留完整 JSON/raw/A/B，仅作轮间差异对照。

| 轮次 | 探针提交 | raw 行数 | dx | dy | dxy | dz | raw Odom z | sim_zero dz |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A：旧 L1 留档（代际 `dd59f14f`） | 更早版本 | 未留 raw | −0.2065 | +0.0359 | 0.2098 | 0.0991 | −0.0019 | 未做 |
| B：对照轮 | `05654c20` | 4354 | −0.2764 | −0.0304 | 0.2783 | 0.1392 | +0.0189 | 0.0937 |
| C：**本证据主轮** | `cab5d93d` | 4370 | +0.2355 | −0.1243 | 0.2666 | 0.0623 | +0.0770 | 0.0169 |

三轮的 dxy 都在 0.21–0.28 m，但漂移方向（dx/dy 符号）与 raw z 逐轮变化；正确仿真 T2 的剩余
dz 也从 B 的 9.4 cm 变到 C 的 1.7 cm。**静止单窗的误差数字不是定位精度，也不能当成可外推的常量。**

## 6. 与旧 JSON 的字段差异

旧 JSON 指 `../m2_est_chain_probe.json`（T-20261204-04 留档）。字段差异：

| 差异 | 说明 |
| --- | --- |
| 新增 `schema` | `m2_est_chain_probe/2`，旧 JSON 无 schema 标识。 |
| 新增 `identity` | 运行身份块（提交、脚本 blob、argv、环境、TF 话题、`git_status` 等）。 |
| 新增 `raw_readings` | raw 文件路径、sha256、行数与字段文档；旧 JSON 没有逐帧 raw 落盘。 |
| `counts` 新增 `est_raw/gt_raw/odom_raw` | 区分“消息条数”和“1 ms 唯一戳个数”；配对索引用后者。 |
| `counts` 新增 `ok_false/status_parse_errors` | 旧 JSON 把 `ok_false` 放在顶层，现已并入 `counts`。 |
| 新增 raw JSONL | 逐帧 `est/gt/odom/pair` 与 residual，A/B 复算的直接输入。 |
| 新增 A/B JSON | schema `m2_extrinsic_ab/1`；旧 JSON 无离线标定复算。 |

旧 JSON 的数值与本轮不可直接比（代际、LIO 漂移、探针版本均不同）；字段语义以
`m2_est_chain_probe_fields.md` 为准。

## 7. 能下 / 不能下的结论

能下的：

- 安装态第二层链（点云→IMU→Faster-LIO→lio_gate→定位适配器）在唯一安装来源下可复现启动；
  频段 9.982/199.996/9.982/9.984 Hz，0 拒帧、0 重复、EST 最大间隔 0.207 s。
- 适配器变换链与 TF 数值自洽（不变式残差 0）；EST 与 GT 已在同一参考点 `base_link` 比较。
- A/B 把 4.55 cm 的标定常量从 LIO 漂移里分离出来：`sim_zero_body` 精确去掉这 4.55 cm，
  剩余 1.69 cm 仍来自原始 LIO（本窗 raw z +7.7 cm 与水平漂移投影）。
- 轮间对照表明 LIO 漂移方向/幅度会变（B/C 两轮 dx 符号相反，raw z 0.019→0.077），
  单次静止窗不能作为精度结论。

不能下的：

- 不能把 0.27 m dxy 当“定位精度”或适配器缺陷；本卡只测静止、RTF≈0.45、约 54 s 仿真跨度。
- 不能把 4.55 cm 当缺陷修，也不能把“剩余 1.7 cm”当常量；两者都随运行域/窗口变化。
- 不能把 §4.1 的分解外推到移动工况；移动精度、长期漂移、建图质量仍未测。
- 扫描表来源仍未钉死（插件编译期路径），留给独立切片；本轮未改第三方插件。

## 8. 复算入口

```bash
cd <repo>
sha256sum note/进度/00_专题/00_v9.1_R3-03_第二层EST_2026-12-05/install_baseline_86197a0a/run_main_cab5d93d/*
python3 scripts/verify/m2_extrinsic_ab.py \
  --probe  note/进度/00_专题/00_v9.1_R3-03_第二层EST_2026-12-05/install_baseline_86197a0a/run_main_cab5d93d/m2_est_chain_probe.json \
  --raw    note/进度/00_专题/00_v9.1_R3-03_第二层EST_2026-12-05/install_baseline_86197a0a/run_main_cab5d93d/m2_est_chain_probe.raw.jsonl \
  --extrinsics note/进度/00_专题/00_v9.1_R3-03_第二层EST_2026-12-05/install_baseline_86197a0a/robot_extrinsics.installed.json \
  --out /tmp/m2_ab_recheck.json
```

预期：`verdict=PASS`、`pairs.matched=495`、`invariant_against_first_profile.resid_norm_max=0`、
production 误差与主 JSON `steady` 的 dx/dy/dz/dxy 均值一致；paired delta 的 norm 恒为 0.0511。
A/B 只用 raw 中 `steady=true` 的 pair（495），与主 JSON 稳态窗口一致。

## 9. 回归

2026-12-05 主机（python 3.10.12）跑 12 个可导入的 verify 测试模块，**212 tests OK**
（含探针 17 项、A/B 6 项），原始输出见 `regression_tests.txt`。全量 discover 另有 3 个模块
因主机缺 `rospy` 无法导入、2 个 `test_real_preflight_blocking` 用例依赖 roslaunch 时序；
这两类都是主机环境限制，与本卡改动的探针/A-B 代码无交集。

## 10. 已知局限

- 静止工况、单场景、约 54 s 仿真跨度；不能外推移动/长期。
- `estimated` 状态只取末帧；`status_last.age_s` 为负是回调晚于截止时刻，不影响累计计数。
- raw 的 pair 行保存 EST−GT 差值，未保存 GT 绝对 x/y；GT 绝对位置在 `kind=gt` 行中，A/B 用其重算。
- 代际安装空间位于容器 `/tmp/workspaces/.../install`，主机不可直接访问；本目录用
  `generation_identity.json` + `generation_install_ready.json` 绑定代际。
