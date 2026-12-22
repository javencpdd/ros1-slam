#!/usr/bin/env bash
# v_scan_p4_prepost_probe.sh —— 四层刷分探针的启动壳（R74：raw → pre-voxel body → cloud → 占据图，定 faster-lio 的哪一步吃掉回波）
#
# 链与 v_scan_p4.sh 同序（roscore → m2_gazebo → m2_mapping → 60_safety → 70_scan），
# 差别只有一处：**不投 goal** ⇒ 机体不动、无轨迹、无重规划，探针只量「注入的箱子在云里/图里各有多少点」。
# 零改点：不动 p4_replan.py、不动 SEE_RADIUS/SEE_MIN_PTS/AVOID、世界件一字不动（运行时搬 obs_5 并还原）。
#
# 调用姿势自证：bash navigation/algorithms/planning/local/3d/scan_planner/plan_manage/verify/v_scan_p4_prepost_probe.sh
# rc：0=PASS（八方位都看得见⇒静态条件下不复现 O-9）1=FAIL（定位到感知面或建图面）2=env/锁 9=前置不成立

P4_NAME='P4 四层刷分探针'
P4_PROBE_FILE='p4_prepost_probe.py'
P4_ENV_VAR='PP_EVIDENCE'
P4_OUT_SUFFIX='p4_prepost_probe'
P4_OUT_VAR='PP_OUT'
P4_OUT_FILE='pp.json'
P4_STEP_DESC="跑四层刷分探针"
P4_SUMMARY_STYLE='default'
P4_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$P4_DIR/v_scan_p4_probe_common.sh"
p4_probe_main
