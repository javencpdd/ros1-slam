# 建图算法去壳：参数归机器、启动归算法（T-20261214-05，2026-12-14）

> 最新更新时间：2026-12-14。按交接件
> `交接给qoder_建图算法去壳与参数归机器_2026-12-14.md` 执行：删除 `lite3_slam` 壳包，
> 参数迁 `lite3_bringup`，启动归 `faster_lio_adapter`；组件 id `v8.odometry.lite3_slam`
> 未动。只 commit 不 push。

## 0. 结论摘要

- **结构达成**：代码面 `lite3_slam` 引用归零（白名单只剩组件 id 字符串）；机器参数逐键 0 差异迁入
  `navigation/robots/lite3_bringup/config/mapping/faster_lio.yaml`；算法启动集中在
  `navigation/algorithms/mapping/faster_lio_adapter`，launch 不含任何机器路径/话题名/外参。
- 真机 `mode_mapping.launch` 直连 adapter；仿真 `m1_mapping`/`m2_mapping` 均 include adapter；
  外参置零与 `map→camera_init` 锚点仍留仿真侧；新增 `lite3_gazebo_sim/launch/lio_sim.launch`
  接替旧 `10_slam_mapping_sim.launch`。
- 外参唯一真源仍是 `robot_extrinsics.json`；`test_extrinsics_repo` 改指新路径，新增
  「`robots/*/config/mapping/*.yaml` 之外不得出现非零生产 `extrinsic_T`」扫描＋阳性对照。
- **运行级读数**：见 §5（安装态构建/真机链起停/仿真 smoke/v_scan 门禁）。
- 未改：组件 id、`faster_lio` 上游源码、外参数值、`super_lio`；未留 `lite3_slam` 空壳或软链。

## 1. 改动清单（按 A–I 分组）

| 组 | 文件 | 改动 |
|---|---|---|
| A | `navigation/algorithms/mapping/lite3_slam/`（6 件） | **整包删除**（git rm，无空壳/软链） |
| 新 | `navigation/algorithms/mapping/faster_lio_adapter/{CMakeLists.txt,package.xml,README.md,launch/mapping.launch}` | 新算法适配包；launch 参数 `config`（必填）/`use_sim_time`/`liveness`/`pcd_save`/`name` |
| B | `lite3_bringup/launch/mode_mapping.launch` | M1 改 **直连** `faster_lio_adapter/mapping.launch`（传 config/liveness） |
| 新 | `lite3_bringup/launch/lio_mapping.launch` | 真机机器入口 wrapper（v8 框架真机清单用；adapter＋机器 yaml＋liveness） |
| B | `lite3_bringup/CMakeLists.txt` | `install(DIRECTORY launch config)`（此前 config 不安装） |
| 参 | `lite3_bringup/config/mapping/faster_lio.yaml` | 自旧 outdoor.yaml `git mv`，仅头注释改写；结构化逐键比对 0 差异（`yaml_migration.txt`） |
| C | `lite3_gazebo_sim/launch/m1_mapping.launch`、`m2_mapping.launch` | 改 include adapter：机器 yaml 原值＋`use_sim_time=true`/`liveness=false`/`pcd_save=false`；外参置零/锚点 TF 原位（include 之后覆盖） |
| 新 | `lite3_gazebo_sim/launch/lio_sim.launch` | 接替旧 sim 入口（`faster_lio_sim.yaml`、VELO32 口径、无心跳、pcd 尊重 yaml） |
| C | `lite3_bringup/launch/m2_mapping_sim.launch` | 同型去重：inline 启节点改 include adapter（参数/锚点不变） |
| C | `lite3_gazebo_sim/package.xml`、`verify/m2_smoke.sh`、`config/faster_lio_sim.yaml` 注释 | 依赖/自检名单/底稿路径同步 |
| D | `contracts/fixtures/manifest_odometry_v11.json`、`registry/data/manifests/manifest_odometry_{lite3_slam,faster_lio}.json`、`registry/data/provenance_core.json` | `uri`/`adapter_entry`/`source` 改新路径；**组件 id 未动** |
| D | `framework/fixtures/manifests/manifest_faster_lio{,_sim}.json`、`framework/fixtures/package_index.json` | 真机→`lite3_bringup/lio_mapping.launch`，仿真→`lite3_gazebo_sim/lio_sim.launch`；索引增 `faster_lio_adapter`/`lite3_bringup`/`lite3_gazebo_sim` 键 |
| D | `framework/tests/test_framework.py`、`test_runtime.py`、`framework/localization_compare.py`、`smokes/demo_slam_survey.py` | 断言更新；运行入口改 `sim_lio_command()`（roslaunch adapter＋sim 机器 yaml，路径经 rospack/相对路径解析） |
| E | `navigation/algorithms/localization/tests/test_extrinsics_repo.py` | 生产路径改 bringup yaml；新增单源扫描＋阳性对照 |
| F | `scripts/verify/` 15 件 `lio_*diag*.sh`、`premap_check.sh`、`lio_cause_analysis.py`、`lio_simreal_diff.py`、`lio_offline_bag_deskew_replay.sh` | needle 由旧 rosparam 行改指 m2 的 `/publish/tf_imu_frame` 锚点（后插语义不变）；路径/标签同步 |
| G | `scripts/mapping/m_run_slam.sh`、`scripts/mapping/README.md` | 改 `roslaunch lite3_bringup lio_mapping.launch` |
| H | `tooling/build/profiles.json`（3 处）、`docker/Dockerfile` | 包名替换；镜像自检名单同步 |
| I | `scan/verify/v_scan_launch_expand.sh`、`scan/package.xml` | L4 判据重写（旧件=0＋新 relay≥1＋合成反控=1）；依赖改 `faster_lio_adapter` |
| 文档 | `navigation/README.md`、`subprojects/simulation/README.md`、`lite3_gazebo_sim/README.md`、`scripts/mapping/README.md` | 断链/叙事同步 |
| 台账 | `note/04_配置改动diff.md` | 新增「2026-12-14 / T-20261214-05」段 |

**scope 扩围（主理人 2026-12-14 答复「扩至 5 件」）**：scan/package.xml、
scan/v_scan_launch_expand.sh、docker/Dockerfile、navigation/README.md、
subprojects/simulation/README.md。

## 2. 引用归零读数

```
grep -rn "lite3_slam" --include=*.{launch,py,json,yaml,sh,xml} navigation/ subprojects/*/ws/src/ tooling/ scripts/ \
  | grep -v "v8.odometry.lite3_slam"     → 0 行
```
白名单命中仅组件 id（`declarations.py`/`test_declarations.py`/两份 manifest 的 `id` 字段/
`provenance_core` 键名），见 `grep_zero.txt`。

## 3. 参数未漂移

- `yaml_migration.txt`：旧 `git HEAD` 版 outdoor.yaml 与新 bringup yaml 经 PyYAML 结构化比对
  `STRUCTURAL_EQUAL = True`（键与值全等；仅头注释改写）。
- 迁移同时把 `extrinsic_T=[-0.011,-0.02329,0.04412]` 原值带入新位置，外参数值未动。

## 4. 单测与静态门禁

| 套件 | 读数 |
|---|---|
| `test_framework.py` | **31 tests OK** |
| `test_runtime.py` | **12 tests OK**（lio 默认命令改 `launch/lio_sim.launch`） |
| `adapters/tests/test_declarations.py` | **4 tests OK** |
| `localization/tests/test_extrinsics_repo.py` | **9 tests OK**（含新扫描＋阳性对照） |
| `contracts/test_*.py`（附跑） | 32 tests OK |
| `scripts/build/test_target_workspace.py` | 43 tests OK |
| `docker/test_build_entrypoints.py` | 11 tests OK |
| `v_scan_launch_expand.sh` | **PASS=8 FAIL=0**；L4：目标数=2、旧件=0、新 relay=1、反控命中=1；另做负控（注入旧目标→stale=1，应判 FAIL） |
| `v_sh_py_syntax.sh`（17 脚本＋v_scan） | `PY SYNTAX OK（被检件数=18，内嵌 python 段合计=36）` |
| `dev.py lint` | rc=5，断链 **40**（既有基线）、空件 0 |
| `dev.py docs --check` | rc=9（04 段数 549≠537；基线原 548，本卡 +1 为新登记段） |
| `nav_platform/registry` 套件（附跑） | 3 failures+1 error，**基线 HEAD worktree 同数复现**（缺 `v8.controller.teb_adapter`，非本卡引入；`registry_baseline_red.txt`） |

静态展开（`static_expand.txt`）：

```
roslaunch faster_lio_adapter mapping.launch config:=… --nodes  → /faster_lio_online /liveness_m1  rc=0
roslaunch lite3_bringup lio_mapping.launch --nodes             → /faster_lio_online /liveness_m1  rc=0
roslaunch lite3_gazebo_sim lio_sim.launch --nodes              → /faster_lio_online               rc=0
roslaunch lite3_gazebo_sim m2_mapping.launch --nodes           → /faster_lio_online /map_to_lio_world /map_to_odom_compat  rc=0
```

参数求值（`--dump-params`）：默认 `pcd_save` 不覆盖（yaml 值 true 保留）；显式 `pcd_save:=false`
即覆盖为 false；`use_sim_time` 随 arg 切换。

## 5. 安装态与运行级读数

### 5.1 构建（x86_sim）

- **builder 镜像构建 PASS**：`ros1-slam:noetic-sim-builder`（setuptools 69.5.1），
  `environment_sha256=09e9029912120983626253296d8f28dc8066371c9053c081fbf9a261282220e1`；
  新代际目录 `workspaces/navigation/x86_sim/x86_64/625e22af…/`，`install.ready.json`
  `identity_sha256=dd13e5864bfca4182232e7afa7978f27fde39f9ce30dfd6f8c26a3c7537b264a`。
- **runtime 镜像构建未出 ready（环境限制，非代码）**：先用 `ros1-slam:noetic-sim`
  （env `1337dfc0…`、key `3709ffe9…`）在最后公共包安装步骤被拒
  `public packages need setuptools>=61, build environment has 45.2.0`（坑 P-112）；
  已改 builder 镜像重跑通过。两份目录并存，最终读数一律取 builder 代际 `625e22af…`。

### 5.2 安装态 find 解析（`install_state.txt`）

```
rospack faster_lio_adapter = <prefix>/share/faster_lio_adapter
rospack lite3_bringup      = <prefix>/share/lite3_bringup
rospack lite3_gazebo_sim   = <prefix>/share/lite3_gazebo_sim
rospack faster_lio         = <prefix>/share/faster_lio
<prefix>/share/lite3_bringup/config/mapping/faster_lio.yaml  → 在位
<prefix>/share/faster_lio_adapter/launch/mapping.launch      → 在位
rospack find lite3_slam → Error: package 'lite3_slam' not found
--nodes：adapter(2)/lio_mapping(2)/lio_sim(1)/mode_mapping(7) 全部 rc=0
```

### 5.3 真机链起停（`runtime_real.txt`，隔离 master 11314）

- `roslaunch lite3_bringup lio_mapping.launch` → `/faster_lio_online`、`/liveness_m1` 起；
- rosparam：`/common/imu_topic=/livox/imu`、`/common/lid_topic=/rslidar_points`、
  `/mapping/extrinsic_T=[-0.011,-0.02329,0.04412]`（外参数值未动）、
  `/mapping/extrinsic_est_en=true`、`/pcd_save/pcd_save_en=true`（机器 yaml 值，未被 adapter 默认篡改）、
  `/use_sim_time=false`；
- 心跳：`/lite3/liveness/m1_slam` **average rate 1.000 Hz**；
- 停止：SIGINT 后 `rosnode list` 仅剩 `/rosout`，`ps` 复核无 `run_mapping_online` 残留（pgrep 计数 2 为
  命令串自匹配，已另证）；`data/maps/lite3.pcd` 起前/停后均 ABSENT（无点云输入不写盘）。
- 说明：无硬件时不跑完整 `mode_mapping`（含 livox 驱动/SUP），真机链运行级取 LIO 子链；
  `mode_mapping` 已给静态展开（7 节点）证 include 直连。

### 5.4 仿真 smoke（`sim_smoke.txt` / `m2_stageA.log`，安装代际 625e22af）

```
SMOKE drift=0.486 gt_drift=0.486 rate_pts=10.0 rate_imu=200.0 fly_ratio=0.0004 rtf_motion=0.455
[PASS] A 闭环 / A③ 0.486≤0.5 / A① 10Hz / A② 200Hz / A④ 0.0004<1% / A0 RTF 0.455≥0.25
[PASS] 退净/端口面、端口身份面、进程面（四口零新增、零残留）
SUMMARY marks pass=10 fail=0；M2 SMOKE: PASS
```

### 5.5 v_scan 门禁（安装代际，`v_scan_install.txt`）

`SLE VERDICT: PASS=8 FAIL=0`；L3 解析到 `<prefix>/share/lite3_scan/launch/lio_relay_sim.launch`；
L4 目标数=2、旧件=0、新 relay=1、反控命中=1。

## 6. 自主决策与理由

1. **`pcd_save` 用 `yaml` 哨兵**（交接件建议默认 false）：不传就不覆盖，尊重机器 yaml——
   真机保持 `pcd_save_en=true`（GAP-5 存盘语义不变），仿真显式传 `false`。避免算法默认值篡改
   机器存盘策略。
2. **framework 清单指向机器入口 wrapper**（真机 `lite3_bringup/lio_mapping.launch`、仿真
   `lite3_gazebo_sim/lio_sim.launch`）而非直接指 adapter：`runtime.default_command` 把 include
   args 原样拼进 roslaunch CLI，`$(find …)` 在 CLI 参数里不会被解析；wrapper 让 roslaunch
   在 launch 文件内原生解析。算法包本身仍不含机器路径。
3. **m1/m2 保持原机器 yaml（C16 契约）**，不切 `faster_lio_sim.yaml`：现网 m1/m2 一直加载
   outdoor 原值（注释明写「C16 契约零改动」），切 sim yaml 会把 lidar_type 4→2、改变点布局；
   `lio_sim.launch` 为需要 VELO32 口径的旧调用方保留 sim yaml 路径。
4. **bringup `m2_mapping_sim.launch` 一并去重**：同型 inline 启动（清单外同类），include adapter
   后参数/锚点不变，属 scope 内（lite3_bringup）自主处理。
5. **诊断脚本 needle 换锚点**：m2 不再有 rosparam 行，统一改指
   `<param name="/publish/tf_imu_frame" value="lio_body_raw"/>`（仍"后插"、全局参数语义不变）。
6. **v_scan L4 判据重写**：原判据统计"名字含旧包名的 relay"，包删除后会零命中假过；改为
   旧件=0＋新 relay≥1＋合成反控=1，且旧包名用拼接构造避免本件自身被归零 grep 计入。

## 7. 未改与遗留

- 未改组件 id、`faster_lio` 上游源码、外参数值、`super_lio`（T-20261214-04 面）。
- 历史文档仍以旧名叙事（按日期快照不回改）：`nav_platform/configs/lite3/SENSOR_ODOMETRY_INVENTORY.md`
  （2026-11-09）、`MIGRATION_READINESS.md`（2026-11-24 复核）、`scan/verify/p4_selfmask_probe.py`
  的行号注释；`workbuddy` 记忆文件同。
- `mode_mapping.launch` 头注仍写 "interval 10"（旧注释与 yaml 现值 -1 不符，历史遗留，未顺手改）。
- `super_lio` 纳入按 T-20261214-04 交接件按新结构读。

## 8. 证据清单

```
grep_zero.txt            验收 grep 归零与白名单残留
yaml_migration.txt       结构化 0 差异比对
unit_tests.txt           四套主单测读数
gates.txt                docs/lint/构建计划器
static_expand.txt        四个入口 --nodes 展开
scan_gate.txt            v_scan L4 PASS＋负控
registry_baseline_red.txt  registry 基线红复现（HEAD worktree）
install_state.txt        安装态 rospack/find/节点展开
runtime_real.txt         真机链起停/参数/心跳/无残留
sim_smoke.txt / m2_stageA.log   仿真 stageA 全 PASS 摘要与原件
v_scan_install.txt       新代际 v_scan 8/0（L3/L4）
```

## 9. L1 注记（2026-12-14）

- 独立 L1：**PASS**（被审 `73cead4b`；无 FAIL，N1–N6 非阻断）。10 项复跑：改动面/整包删除/上游零 diff、
  验收 grep 0、yaml 结构等值、四套单测 31/12/4/9、静态展开 2/2/1/7、安装态 find、运行证据与 READING
  一致、profiles+plan 闭包、披露完整性。
- 审后订正：N1 本机空目录已清、N2 `lio_offline` resolve.txt 引号瑕疵已修（`bash -n`＋SYN 复过）。
- **二轮复核 FAIL（仅 N4）**：`17e57100` 中 N4 措辞修改因批量脚本首步断言失败而未落盘，
  记载与实物不符；已在本轮补丁真正改 README/launch 文本（「除约定心跳话题外不含机器话题名」，
  心跳可 `liveness:=false` 关闭），并追加三轮复核绑定最终提交。
- 其余 N 登记备查：
  - **N3** `note/开发避坑指南/04_算法与路径映射.md` 仍以旧名作现行（scope 外活文档，按该件自定
    "迁移/改名后立即核对"规则**另卡**同步）。
  - **N5** gitignored `subprojects/simulation/ws/install/...` 旧 launch 与 `web/index.html` 历史运行行
    保留旧名（生成物/发布快照，源码构建不受影响）。
  - **N6** `manifest_odometry_v11.json.param_schema` 指向的 `adapters/faster_lio.params.json` 仓内不存在
    （旧值同样不存在，assembly 仅透传；非本提交回归）。
- 报告：`L1_独立复核报告.md`。
