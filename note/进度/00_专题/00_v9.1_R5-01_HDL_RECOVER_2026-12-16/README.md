# T-20261216-03 · HDL 定位链恢复：IMU 预测语义校正与原生 global_localization 接入

> 任务卡：`.ai/tasks/T-20261216-03.md`；基线 `9aa0ee52806d`；目标：用单变量实测厘清 Gazebo IMU 数据语义与
> HDL IMU 预测发散根因，在原生 `hdl_global_localization` 与对齐地图夹具上验证恢复效果，仅在发散消除且现有判据
> 通过后固化生产默认，否则如实记录未达。真机/ARM 保持 NOT_RUN；旧失败证据不回改；只 commit 不 push。

## 0. 结论

- **根因（单变量实测）**：发散主因是粗 NDT（`ndt_resolution=2.0` / `downsample_resolution=1.0`）叠加 IMU 预测，
  不是 Gazebo IMU 本身。相同对齐地图/轨迹下，粗参数 `use_imu=false` xy mean/max 0.2805/1.2133 m、yaw max 0.8305 rad；
  细参数 `use_imu=false` 降到 0.0618/0.1080 m、yaw 0.0652 rad；细参数 `use_imu=true` 进一步降到 0.0539/0.1099 m、
  yaw 0.0181 rad。运动期 Gazebo 指令阶跃加速度尖峰（±50–60 m/s²，各运动试验 8 次）在细参数下未导致发散；
  静止试验无尖峰。
- **原生 global_localization 接入**：项目侧显式承载 `hdl_global_localization_node` 与 BBS 参数（不改第三方 config），
  对齐地图夹具下 `/relocalize` 3/3 ok，单次查询 4.17–5.05 s；错误先验（2.03–3.32 m）经重定位后 dwell 窗口
  xy 0.0174–0.0493 m、yaw ≤0.0153 rad。BBS 平移搜索范围仿真取 ±10 m（vendor ±50 m 会让单次查询约 40 s）；
  通用入口缺省仍保留 vendor 值。
- **生产默认已固化**（最终代际 `c05e56ba065151deea7bd2ec06672c99c8121f7fc97def6d42d64872d842f3a1`，
  identity_sha256 `5557aaf80fe7683ff331ebffcafd6af3ae00fbcf784a02705c2121f4b80121ff`，`verify_install.py` rc=0）：
  3 件源码改动、第三方未改，源与 install 同哈希见 `build/build_receipt.txt`。仿真默认 `use_imu=true`、
  `ndt_resolution=1.0`、`ndt_downsample_resolution=0.3`、`use_global_localization=true` 与对齐地图 BBS 参数。
- **P4 四工况（原 `p4_judge.py`，阈值未改）**：基线评测图（local `goal_tolerance_m=0.15`）2 PASS/2 FAIL，
  normal/locloss 失败原因与 HDL 漂移无关，而是 local 在 0.15 m 圈内收口致 BT `WaitArrival distance=0.05` 永不触发
  （HDL 定位本身 est/gt 均厘米级）；按 R4-01C 先例在评测夹具副本把 local 容差设为 0.005（仅评测副本，已归档
  `fixtures/`，生产夹具与判据阈值未动）后 **4 PASS / 0 未通过**（judge_rc=0）。
- **边界**：真机/ARM NOT_RUN；旧失败证据与中间失败 attempt 均保留不回改；mcl_3dl 仅做适配评估、LIO 仅界定相对源
  边界，均未实装、不宣称；R5-01 正式出口仍「未达」（其他项未闭合）；只本地 commit，不 push。

## 1. 单变量实验（`experiments/experiment_summary.json`）

对齐世界/地图夹具与固定短线运动，仅变 `use_imu` 与 NDT 参数：

| 试验 | use_imu | NDT / downsample | xy mean (m) | xy max (m) | yaw max (rad) | inlier min | matching max | 运动期 acc 尖峰 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| exp_default_false | false | 2.0 / 1.0 | 0.28049 | 1.21335 | 0.83053 | 0.49515 | 0.07405 | 8（±49.8–59.8） |
| exp_fine_false | false | 1.0 / 0.3 | 0.06180 | 0.10803 | 0.06520 | 0.98753 | 0.01151 | 8（±49.8–59.8） |
| exp_fine_true | true | 1.0 / 0.3 | 0.05388 | 0.10988 | 0.01810 | 0.98228 | 0.00948 | 8（±49.8–59.8） |
| exp_global_reloc | true | 1.0 / 0.3 | —（重定位） | — | — | — | — | 0（静止） |

- 重定位实验（`exp_global_reloc`）：3 次错误 `/initialpose` 后调用 `/relocalize` 全部 `ok=true`；dwell 窗口
  xy 0.0116–0.0504 m、yaw ≤0.0153 rad。
- 生产安装态复测（`installed/reloc_probe_summary.json`）：3/3 ok，查询 4.42/5.05/4.17 s，每次 dwell 2.9 sim s（146 样本），
  窗口 xy min/max 0.0174–0.0493 m、yaw max ≤0.0153 rad；状态 309/309 converged，`loc_converged` 309/309 true，
  `loc_quality` 0.4588–1.0。
- Gazebo IMU 语义：`exp_default_false`/细参数运动试验的 8 次尖峰来自指令阶跃瞬间，细 NDT 下未诱发发散；
  静止生产探针 0 次 >15 m/s² 尖峰。

## 2. 生产改动与构建代际

| 文件 | 改动 | 源 sha256 / blob |
| --- | --- | --- |
| `navigation/algorithms/localization/localization/launch/hdl_localization.launch` | `ndt_resolution`/`downsample_resolution`/`cool_time_duration` 参数化（通用默认 2.0/1.0/2.0）；显式 `hdl_global_localization_node` 与引擎/BBS/降采样参数（默认 vendor 值，tx/ty ±50）；`status_topic=/status` | `2a2021cb…761c3` / `074f565e…` |
| `navigation/algorithms/localization/localization/scripts/hdl_status_adapter.py` | `~status_topic` 默认 `/status` | `dc6d1234…6bbb` / `1bc8fbb6…` |
| `navigation/robots/bringup/launch/mode_sim_hdl.launch` | 仿真默认 `use_imu=true`、NDT 1.0/0.3、`use_global_localization=true`；BBS 降采样 0.2/0.2、map z 0.05..1.0、scan z -0.3..0.3、map_res 0.1、max_range 20、512x1024、pyramid 6、tx/ty ±10 并透传 | `5572fbdb…5f88d` / `8591c4cb…` |

- 最终构建代际：`build_key=c05e56ba065151deea7bd2ec06672c99c8121f7fc97def6d42d64872d842f3a1`，
  `identity_sha256=5557aaf8…`，`install.ready.json` setup_sha256 `42e35f97…`、python_inventory `e4be182b…`；
  `build_rc=0`、`verify_install.py` rc=0（`build/`，首轮 `efab0200…` 归档 `build/superseded_efab/`）。
- 三处源码与 install 副本 sha256 逐一相等（`build/build_receipt.txt`）；未改第三方源码/配置。

## 3. 运行态与重定位

- 链启动：`roslaunch bringup mode_sim_hdl.launch map_name:=../../note/进度/00_专题/00_v9.1_R5-01_T12_HDL_2026-12-16/fixtures/m1_world_scan_map`；
  节点 `/gazebo /globalmap_server_nodelet /hdl_gate /hdl_global_localization /hdl_localization_nodelet
  /hdl_status_adapter /imu_relay /liveness_m2 /robot_state_publisher /sim_adapter /spawn_planar
  /velodyne_nodelet_manager` 就绪；`/relocalize` 服务存在。
- 运行参数（`installed/runtime_surface.txt`）：`use_imu=true`、`ndt_resolution=1.0`、`downsample_resolution=0.3`、
  `cool_time_duration=2.0`、`use_global_localization=true`、`invert_acc/gyro=false`、`status_topic=/status`；
  `hdl_global_localization/global_localization_engine=BBS`、降采样 0.2/0.2、`bbs/min_tx=-10/max_tx=10/min_ty=-10/max_ty=10`、
  `min/max_theta=-3.15/3.15`、`max_range=20`、map z 0.05/1.0、scan z -0.3/0.3、`map_resolution=0.1`、
  `512x1024`、`max_points_per_cell=5`、`map_pyramid_level=6`；globalmap pcd 指向对齐夹具。
- 样例（`installed/*_sample.txt`）：`/status` has_converged=True、matching_error=0.0020、inlier=1.0；
  `/nav/local/loc_converged` True；`/nav/local/loc_quality` 1.0；`/hdl_odom` map→base_link 正常。
- 重定位探针（`installed/reloc_probe.jsonl.gz` + `reloc_probe_summary.json`）：三次错先验后 `/relocalize`
  ok=true，窗口读数见 §1；探针脚本/主机 `/tmp/t17_*` 仅诊断，不入 `note/`。

## 4. P4 四工况与夹具披露

- **基线夹具原判据（`p4/p4_judge_summary.txt`，`judge_rc=1`）**：2 PASS / 2 FAIL。
  - normal FAIL：`gt=0.133 m est=0.135 BT未报reached`（`gt/est` 均满足到达阈值，但 local `goal_tolerance_m=0.15`
    使 BT `WaitArrival distance=0.05` 78.6 s 超时）。
  - obstacle PASS（attempt2；attempt1 因前次 nav 的 stale ROS master 节点 URI 端口撞车，perception 被旧 loc
    shutdown 请求误杀，已保留原件）。
  - locloss FAIL：服务注入/停稳/恢复不动均过，仅 rearm `bt_reached=false`（同上 BT 阈值不匹配）。
  - cancel PASS。
- **最终评测夹具（`fixtures/`，原 `p4_judge.py` 未改）**：复制 baseline 夹具，仅把 local 配置
  `goal_tolerance_m` 0.15→0.005（镜像 R4-01C LIO 验收入口 `local_native_app_mapped_m2_r401c.yaml`），并让图指向该副本；
  `fixtures/local_config_arrival005.diff`、`graph_arrival005.diff`、`fixture_sha256.txt` 归档。
  `p4_judge_summary_final_arrival005.txt`：**4 PASS / 0 未通过**，`judge_rc=0`：
  - normal PASS：gt 0.024 m / est 0.001 m，`bt=reached seq=1`，frames=562，travel 1.463 m（probe：est_dist 0.0277 /
    gt_dist 0.0513，all checks true；与 nav_arrival 口径差异按既有探针采样时刻保留如实读数）。
  - obstacle PASS：离线 A/A2/B/C/D 5/5 PASS；在线 box [1.25,-0.05]、penetrations=0、max_zero_run=1.37 s、
    max_travel=0.795 m、deleted=true。
  - locloss PASS：`hdl_gate_set.sh /hdl_gate/set_enabled false` 注入 success/enabled=False，stop_delay=0.260 s、
    gt_coast=0.006 m、max_speed_after=0、恢复 10 s moved=0.0、rearm task_identity/nonzero/real_travel/bt_reached/rearmed 全 true
    （travel 1.417 m / GT 1.473 m）。
  - cancel PASS：ack=1:cancelled、zero_window_sim=11.98 s、5 s 位移 0.0078 m、replay stale 拒绝/fresh 接受 PASS。
- 最终 `p4_judge_root_final_arrival005/` 的 13 个 JSON 来自四例最终 attempt 目录；基线 `p4_judge_root/` 与旧 attempt 保留。

## 5. 静态检查与清理

- `static/v_fd_h_name_contract.txt`：PASS=8 FAIL=0 ABSENT=1 rc=0（活体面按设计未计）；
  `static/test_launch_xml.txt`：82 份 0 失败 rc=0；`static/pytest_localization.txt`：42 passed rc=0；
  `static/pitfall_validate.txt`：`[ok]`。
- 既有基线红（非本卡引入）：`static/test_real_preflight_blocking.txt` 2 failures rc=1；
  `static/v_tf_extrinsic_gate.txt` FAIL rc=5（`01_sensors.launch` include_unresolved livox）。
- 清理（`cleanup.txt`）：roslaunch/roscore SIGINT 退出，无残留进程，端口 11313/11355 free；
  `installed/hdl_chain.log`/`roscore.log` 归档（carrier spawn=false 的 Gazebo model 报错为既有装配行为）。

## 6. mcl_3dl / LIO 评估与边界

- `assessment_mcl3dl_lio.md`：仓库/安装面无 mcl_3dl 包，给出接入所需适配点与未实装边界；LIO 类仅定位为相对运动源
  补漂移，不冒充地图定位；本卡不改 LIO 算法、不宣称实装。
- 真机/ARM 保持 NOT_RUN；不修改 T12/T15 历史证据；旧失败证据不回改；`note/` 无可执行代码副本；`p4_judge.py`
  与阈值零改动；`data/` 无 diff；只本地 commit，不 push；R5-01 正式出口仍「未达」。

## 7. 证据清单

`README.md`、`runtime_summary.txt`、`code_checks.txt`、`cleanup.txt`、`assessment_mcl3dl_lio.md`；
`experiments/{experiment_summary.json,exp_*.log,exp_*.jsonl.gz}`；
`build/{identity.json,install.ready.json,build_receipt.txt,build_log.txt.gz,build_rc.txt,verify_install.txt,verify_install_rc.txt,superseded_efab/}`；
`installed/{runtime_env_check.txt,runtime_surface.txt,*_sample.txt,roscore.log,hdl_chain.log,reloc_probe_collector.log,reloc_probe.jsonl.gz,reloc_probe_summary.json,superseded_efab_probe1/}`；
`static/*`；`fixtures/{local_native_app_mapped_hdl.yaml,graph_3d_m1_world_hdl_bt_gated_arrival005.yaml,local_config_arrival005.diff,graph_arrival005.diff,fixture_sha256.txt}`；
`p4/{nav_case/,nav_case_attempt2_arrival005/,obstacle_case/,obstacle_case_attempt2/,obstacle_case_attempt3_arrival005/,loc_case/,loc_case_attempt2_arrival005/,cancel_case/,cancel_case_attempt2_arrival005/,p4_judge_root/,p4_judge_root_final_arrival005/,p4_judge_summary*.txt,p4_judge_rc*.txt}`；
`docs_lint.txt`、`L1_独立复核报告_T03_r*.md`（后置归档）。
