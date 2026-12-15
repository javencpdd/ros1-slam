# T-20261215-12 · P4 HDL 地图/评测口径对齐与四工况

> 卡片：`.ai/tasks/T-20261215-12.md`；交接：`交接给qoder_R5-01正式出口非真机任务_2026-12-15.md` §4。
> 目标：基于 T-20261211-03 诊断把 HDL 地图/初始位姿/GT 口径对齐，并在最终安装代际按原判据跑 P4 四工况；
> 不改阈值；真机/ARM 保持 NOT_RUN；只 commit 不 push。

## 0. 结论

- **地图/评测口径对齐**：选同一世界 `m1_world.world`（sha `6da40073…`）+ 同源采集
  `data/maps/collections/m1_world_20261211_175756/scan.pcd`（sha `32df9169…`），按 T-20261211-02 生成支撑图
  `m1_world_v1` 时相同的 `frame-transform 0,0,0.45,0,15.0` 派生评测夹具 `fixtures/m1_world_scan_map.pcd`
  （sha `6372ebda…`，z 范围 -0.2554..1.0374，地面 z≈0）；**未复制/修改受管 `data/maps` 正式面、registry 未动**。
  `map_alignment.txt` 记来源/变换/sha。原代诊断指出直接载 raw tilted PCD 会让 HDL TF 姿态带 ~-16.6° 俯仰并令
  perception 把地面误聚成障碍（首轮 nav 曾因此 E_LOCAL_COLLISION，尝试原件保存在 `nav_case_attempt1/2_*`）；
  对齐后 HDL `/hdl_odom` 姿态水平、place（6s 中位，gt-shift 0）0.029–0.040 m（限 0.15）、perception 正常。
- **评测夹具**：`fixtures/graph_3d_m1_world_hdl_bt_gated.yaml`（由 `graph_3d_m1_hdl_bt.yaml` 复制，diff 见
  `graph_m1_world_hdl_gated.diff`：map_json→`data/maps/generated/m1_world_v1.json`、loc lio_topic→`/hdl_odom_gated`、
  global 显式包络 `robot_radius_m=.25`/`robot_height_m=.35`/`min_clearance_m=.45`/`budget=20000`，不改判据/阈值）；
  在容器 /tmp 副本运行并归档副本原件；未改生产 fixture 源代码。
- **最终安装代际四工况（a1916d7a…，原判据 p4_judge）**：**2 PASS / 2 FAIL**（`p4_judge_summary.txt`，不宣称 P4 全过）：
  - **normal FAIL**：`nav_probe` 140s 窗，est 到点 0.102 m（est_travel 1.5757 m）但 GT 到点 0.8394 m
    （gt_travel 1.2527 m）、BT 未报 reached → `p4_judge` FAIL（est/gt 轨迹发散，属 HDL 运动期 NDT 滑动/估计器线，
    非地图轴系或阈值问题；不改阈值）。
  - **obstacle PASS**：离线 A/A2/B/C/D 5/5 PASS；在线 spawn 箱子 @ [1.233,-0.062]，pen 0、zero_run 1.67s、
    max_travel 0.733m、box deleted。
  - **locloss FAIL**（正式注入成功、恢复不自行复动，但新任务未解锁）：注入走服务
    `bash scripts/verify/hdl_gate_set.sh /hdl_gate/set_enabled false`（`success: True`/`enabled=False`；未用旧 rosnode kill）；
    `stop_delay 0.367s`、`coast 0.0221m`、`after_v 0`、`zero_window_sim 10.88s`、恢复 10s 无复动；`loc_rearm`
    新任务从正式入口有运动（travel .9318m）但 `bt_reached=false`/`rearmed=false` → p4_judge FAIL（与 normal 同源的
    HDL 运动期轨迹发散）。
  - **cancel PASS**：取消注入 `moving_at_inject=true`、`ack=1:cancelled`、`after_v 0`、`zero_window_sim 11.80s`、
    5 s 仿真位移 0.0048 m≤0.05、`cancel_replay` 旧 stamp 被拒/新 stamp 被收 PASS。
- **边界**：判据/阈值未改；真机/ARM NOT_RUN；R5-01 出口仍「未达」；剩余阻塞登记为 HDL 运动期估计漂移
  （估计器线，另案），并以证据 `runtime_summary.txt`/`p4_judge_summary.txt`/各 case 目录为准；L1 独立复核后归档。

## 1. 验收表

| 判据 | 读数 / 证据 |
| --- | --- |
| 基于 T-20261211-03 诊断选同一世界同源地图/初始位姿/GT 口径；不改到达/停稳/定位失效/取消阈值 | `map_alignment.txt`：world m1_world + collection scan.pcd 同源、frame-transform 0,0,0.45,0,15.0 派生对齐夹具、gt-shift 0、spawn start 0.05,-0.05；place 0.029–0.040 m（限0.15）；`p4_judge.py` 阈值未改（diff/源码未动）；`fixtures/` 与 `graph_m1_world_hdl_gated.diff` |
| 若改地图资产/评测夹具按 P8 与地图资产纪律登记；不复制一次性采集产物进受管 data/maps 正式面 | `map_alignment.txt`：`data/maps` 正式面/registry 未动，源 scan.pcd 未改；派生素材仅落本证据目录 fixtures；`code_checks.txt` 显示 `data/` diff 空；评测图副本仅 /tmp 运行并归档 diff/原件 |
| 最终安装代际跑 normal/obstacle/cancel/locloss；locloss 经 /hdl_gate/set_enabled 正式注入，不用旧 rosnode kill；每例给窗口/节点/话题/判决与退净 | `runtime_summary.txt` + `p4_judge_summary.txt`：normal FAIL（140s，est 0.15/gt 0.839/BT未reached）、obstacle PASS（离线5/5+在线 zero1.67/pen0）、locloss FAIL（服务注入 success/enabled=False、stop 0.367/coast.022、恢复不动、rearm 未解锁）、cancel PASS（zero11.80/5s move.0048/replay PASS）；nodes=9、topics hdl_odom_gated/nav/local/pose/localization_ok/nav_support_map；`cleanup.txt` 11313/11355 端口释放；各 `*_case/` 日志与 JSON |
| 更新 R5-01 结果面新增节；note/04 追加；证据落盘；L1；只 commit 不 push | `R5-01_RESULT_MATRIX.md` 新增 §41、`R5-01_EXIT_ASSESSMENT.md` 新增 §2b.17；`note/04` 尾部 T-12 段；本目录证据 + L1 报告；只本地 commit |

## 2. 证据清单

`README.md`、`map_alignment.txt`、`runtime_summary.txt`、`p4_judge_summary.txt`、`cleanup.txt`、
`graph_m1_world_hdl_gated.diff`、`fixtures/{m1_world_scan_map.pcd,graph_3d_m1_world_hdl_bt_gated.yaml,local_native_app_mapped.yaml}`、
`p4_judge_root/`、`nav_case/`、`obstacle_case/`、`loc_case/`、`cancel_case/`、`nav_case_attempt1_missing_global_params/`、
`nav_case_attempt2_tilted_map/`、`cancel_case_attempt1_default_oldcoords/`、`docs_lint.txt`、`pitfall_validate.txt`、
`code_checks.txt`、`L1_独立复核报告_T12_r1.md`（后置归档）。
