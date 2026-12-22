#!/usr/bin/env bash
# v_scan_p4_boxface_probe.sh —— 箱体OBB探针的启动壳（R76：按真实几何 0.8³ 重测四层，修 R70/R72/R74/R75 共用的圆柱/球口径）
#
# 链与 v_scan_p4.sh 同序（roscore → m2_gazebo → m2_mapping → 60_safety → 70_scan），
# 差别只有一处：**不投 goal** ⇒ 机体不动、无轨迹、无重规划，探针只量「注入的箱子在云里/图里各有多少点」。
# 零改点：不动 p4_replan.py、不动 SEE_RADIUS/SEE_MIN_PTS/AVOID、世界件一字不动（运行时搬 obs_5 并还原）。
#
# 调用姿势自证：bash navigation/algorithms/planning/local/3d/scan_planner/plan_manage/verify/v_scan_p4_boxface_probe.sh
# rc：0=PASS（八方位都看得见⇒静态条件下不复现 O-9）1=FAIL（定位到感知面或建图面）2=env/锁 9=前置不成立

P4_NAME='P4 箱体OBB探针'
P4_PROBE_FILE='p4_boxface_probe.py'
P4_ENV_VAR='BX_EVIDENCE'
P4_OUT_SUFFIX='p4_boxface_probe'
P4_OUT_VAR='BX_OUT'
P4_OUT_FILE='bx.json'
P4_STEP_DESC="跑箱体OBB探针"
P4_SUMMARY_STYLE='default'
P4_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$P4_DIR/v_scan_p4_probe_common.sh"
p4_probe_main
