# T-20261215-13 · SCAN 最终代际四工况回归与正式换代

> 卡片：`.ai/tasks/T-20261215-13.md`；交接 §5。目标：单一路径、super_lio 默认、最终安装代际（a1916d7a…）复跑 SCAN
> normal/obstacle/cancel/locloss，判据不变、历史 FAIL 原件保留、如实记录；真机/ARM NOT_RUN；只 commit 不 push。

## 0. 结论

- **链/代际**：用 `v_scan_bt.sh`（`SCAN_WS_SETUP=<a1916d7a>/install/setup.bash`、`NAV_INSTALL_PREFIX=<a1916d7a>`）逐例独立启动
  roscore 11313 → m2_gazebo → m2_mapping（默认 **super_lio**，mapping.log 实载 `super_lio_online`/`super_lio_output`/
  `velodyne_relay`）→ 60_safety → 70_scan → scan_bt_nav；每例 7/7 节点，收尾残留进程空、11313 监听 0（`*/harness.log`）。
- **结果（原判据，不伪造）**：
  - **normal PASS**：`probe.json` outcome=reached、path_points=120、ready_s=0.14、reached_s=31.93、dist_end_m=0.034、
    arrived=true、events arrival_reset→request_path→arrival_start→path_ready→dwell(reached)。
  - **obstacle INVALID**：`p4_bt_probe.py` 120 s 等待期未见 occupancy/odom/BT status（probe.err 空），verdict
    `INVALID / occupancy/odom/BT status not ready`；保留为前置未成立，不伪造 PASS。
  - **cancel 双口径**：整体 `verdict FAIL`；`verdict_new PASS`（ack=1:cancelled、归零 0.101 s、5 s 窗 GT 停稳位移 0.0 m
    ≤0.01 m），`verdict_legacy INVALID`（LIO 运动前置 `lio_moved=false`，lio_disp 0.1847 m < MOVE_MIN 0.25；GT 位移
    0.2677 m 成立）；阈值未改（5 s/0.01 m 等原值），两种口径原样保留。
  - **locloss FAIL**：`scan_locloss_probe.py` verdict FAIL reason `cmd never zero after LIO loss`（探针 kill `/super_lio_online`
    与 `/faster_lio_online`；super_lio 默认节点在位；归零窗超时）；历史 PASS/FAIL 原件保留不回改。
- **边界**：无源码/阈值/判据/场景/世界/生产配置改动（本卡仅证据 + 文档追加）；真机/ARM NOT_RUN；R5-01 出口仍「未达」；
  cancel legacy INVALID 因 LIO 位移前置不足属测量前置未满足，不当作 PASS；obstacle/locloss 如实记 INVALID/FAIL。

## 1. 验收表

| 判据 | 读数 / 证据 |
| --- | --- |
| 复跑 normal/obstacle/cancel/locloss；无正式入口则如实标 NOT_RUN/INVALID | `runtime_summary.txt` + 四 case `probe.json`/`harness.log`/日志：normal PASS（outcome=reached, dist_end .034）；obstacle INVALID（readiness 120s）；cancel 双口径（new PASS zero .101s/still 0.0m，legacy INVALID lio_moved false）；locloss FAIL（cmd never zero after LIO loss） |
| cancel 5 s / 0.01 m 双口径，判据不变；正式换代绑最终代际和 identity；历史 FAIL 保留 | `cancel/probe.json`：`verdict_new PASS` cancel_to_zero_new_s 0.101、still_disp_new_m 0.0；`verdict_legacy INVALID`；`scan_cancel_probe.py` 阈值 AST/源码未改（本卡无 navigation diff）；四例 graph/log 路径落 `a1916d7a.../install`（`*/scan.log` mapping.log）；旧失败证据未改/未删 |
| 每例记录世界/云/占用图分层读数、动作与到达/避让/停稳、退净、窗口回执；不把 cloud 诊断上限当硬门 | `runtime_summary.txt`：每例 v_scan_bt 链/7节点/super_lio 实载/窗口/退净（残留空、11313=0）；normal 到达/停稳；cancel 停稳；obstacle readiness 未成立；locloss 归零失败；`*/harness.log`、`*/mapping.log`、`*/scan.log`、`*/probe.json`、`*/fsm_transitions.log`、`*/trace.jsonl`（cancel/locloss） |
| 更新 R5-01 结果面新增节；note/04 追加；证据落盘；L1；只 commit 不 push | `R5-01_RESULT_MATRIX.md` §42、`R5-01_EXIT_ASSESSMENT.md` §2b.18；`note/04` T-13 段；本目录证据 + L1 报告；只本地 commit |

## 2. 证据清单

`README.md`、`runtime_summary.txt`、`{normal,obstacle,cancel,locloss}/`（`harness.log`、`probe.json`、`probe.err`、
`roscore.log`、`gazebo.log`、`mapping.log`、`mux.log`、`scan.log`、`bt.log`、`speed_cap.log`、`fsm_transitions.log`、
`trace.jsonl` 等）、`docs_lint.txt`、`pitfall_validate.txt`、`code_checks.txt`、L1 报告（后置归档）。
