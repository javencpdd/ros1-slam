# L1 独立复核报告 · R4-02E 回放控制（T-20261207-10）

- 被审 SHA：`f5ef4f874250648a6aad62ae786162ef7705b600`（f5ef4f87）
- 复核时间：2026-12-07（UTC+8），独立环境 r4c-run
- 结论：**PASS**

## 1 提交面
6 个文件：`replay_jsonl.py`、`tests/replay_control_check.py`、专题 `README.md`、`VIS_T_MATRIX.md`、`evidence_e/control_result.json`、`evidence_e/control_stdout.json`。均在任务卡作用域内（可视化回放与 R4-02 专题证据），无越界。

## 2 代码实查（replay_jsonl.py）
- sha 校验（L173-177）先于 dry-run 分支（L179）与 `rospy.init_node`（L205）；不符以 exit 2 拒绝且不启动 ROS。
- 控制通道 `/visualization/replay/command` 支持 pause/resume/rate/seek（L237-248），状态回报 `control_status`。
- seek 用源时间戳：`flat_stamp` 前向填充后用 `bisect_left` 定位（L258-280），设置 `vpos` 基线；先发空 `Path`（n=0 清屏，L284-287），随后正常续播。
- 暂停：`continue` 前已刷新 `last=now`，虚拟时钟 vpos 不前进，恢复后不补帧。
- 摘要含 `rate=state[rate]` 与 `controls` 列表（L332-341）。

## 3 实跑复证（fresh run，r4c-run，port 11485/19138）
命令：`timeout 150 python3 subprojects/visualization/tests/replay_control_check.py --input <R4-01C cancel_r1 raw> --out /tmp/l1_e --master-port 11485 --gateway-port 19138`
- RC=0，`ok=true`，**11/11 checks 全 true**（sha_bad_rejected/ sha_good_accepted/ prepause_flow/ pause_zero_data/ resume_flow/ seek_done_event/ seek_clear_path/ seek_resumes_data/ seek_forward_stamp/ controls_recorded/ rate_applied）。
- 本次读数：prepause 5（提交 4）、pause_window **0**、resume 7、seek_clear_events `[0,2,2,2,2]`（首 n=0）、after_seek 19（提交 20）、last_pose_stamp **24.438 ≥22.0**、controls `[pause,resume,rate,seek]`。
- 清理：运行前后 11485/19138 无残留进程；session 文件无遗留；/tmp/l1_e 已删除。

## 4 证据与文档一致性
`evidence_e/control_result.json`（11/11、pause 0、seek 清屏首 n=0、末戳 24.639≥22、controls 四元、rate 3.0）与 README §10 表逐项一致；本次独立复跑读数在窗口时序抖动范围内吻合（prepause/after_seek ±1 帧），不构成矛盾。

## 5 边界（记录，不判负）
Foxglove 客户端 UI 播放、跨平台时间轴、生产图回放未覆盖，属超出本切片口径；VIS-T07 覆盖以隔离回放为准。

## 6 异常
无阻断项。仅帧数微差（±1）归因于实时窗口起止抖动，属可接受复现差异。
