# R3-06-G7 lite3_localization 适配层迁入目标树（T-20261206-09）

> 基线：`efd8e252`（2026-12-06）。口径：路径/字节等价迁移（CMakeLists 仅增安装规则、verify 仅路径锚点）；
> 不改 HDL 第三方与判据。依据：G7 盘点（`00_v9.1_R3-06_归属盘点_2026-12-05`）、用户待办清单第 4 项。

## 1. 迁移与改动

- 9 受管文件 `ws/src/20_localization/lite3_localization` → `navigation/algorithms/localization/lite3_localization`：
  8 件 sha256 全同（launch×3、package.xml、README、两脚本、测试；见 `g7_sha_before/after.txt`），
  `CMakeLists.txt` 仅新增 `catkin_install_python(scripts)`＋`install(launch)`（基包此前不安装 launch/scripts，
  安装态无法 `$(find)/rosrun`，G7 退出条件要求安装探针）；`verify/v_fd_h_name_contract.sh` 仅 HDL 路径锚点。
- 消费者改指（8 文件）：`manifest_global_localization_lite3.json` source、`provenance_core.json` source、
  `a6_native_recovery_live_smoke.py` TRACK_LAUNCH、`hdl_native_relocalize_smoke.py` LAUNCH、
  `SIM_TO_REAL_PARAM_SHEET.yaml.template`（7 处 source）、`scripts/verify/syn_face.txt`、
  `v_deferred_clause_scan.sh`（T4 假阳性夹具）、`ws/README.md` 包索引。
- 旧路径在活动树（除 archive/historical 注记）0 功能引用；第三方 `hdl_localization` 等仍留 `ws/src/20_localization`。

## 2. 验证

- `test_loc_status_codec.py`：7 项 OK；两脚本 `py_compile`；verify 脚本 `bash -n`。
- 双目标 plan rc=0，`lite3_localization` 路径均为 `navigation/algorithms/localization/lite3_localization`
  （lite3 roots 21/packages 30；x86_sim 31/43）。
- 双代际重建（`environment_sha256=3ea6015f…`、`builder_sha256=b2f42a4b…`、`profiles_sha256=f14a2a33…`）：
  lite3 `aaeb91048eb07d802809aa47fd4b508d15a884aa73885df271655cbab75906ea`（identity `fb543d5d…`、ready
  `3fc743fb…`、roots 21/packages 30）；x86_sim `b196871f15b9c537a65937909a27343d096edc4195534ef63d013d28ea4b6581`
  （identity `3bddc9d2…`、ready `47f0ed57…`、31/43）。两 identity 中该包路径均为目标树，manifest sha256
  `d7318762…`；安装树含 `share/lite3_localization/launch`（3 launch）与 `lib/lite3_localization`（两脚本可执行）。
- 无源码探针（两代际各一遍，`PROBE_FAIL_COUNT=0`）：`rospack find lite3_localization` 指向代际；安装
  launch/脚本在位；`loc_status_codec` 从安装 lib 导入成功；`roslaunch --files` rc=0（首次未给外参被
  `tf_x` 必填守卫拒绝 rc=1，补 `tf_x/y/z/pitch:=0` 后通过——fail-closed 契约生效）；既有 8 模块、
  task_tools 消息、入口 shim、x86 cache pub/sub 回归均过。日志：`g7_probe_lite3.log`、`g7_probe_x86_sim.log`。

## 3. 作用域

- 卡作用域＋扩围登记：`a6_native_recovery_live_smoke.py`、`SIM_TO_REAL_PARAM_SHEET.yaml.template`、
  `v_deferred_clause_scan.sh`（均为旧路径消费者）；CMakeLists 安装规则按 G7 退出条件新增。
- 未改第三方 HDL、未改冻结判据/外参/ROS2。

## 4. 索引

- 本目录 `index.sha256`：自索引（排除自身），干净检出 `sha256sum -c`。