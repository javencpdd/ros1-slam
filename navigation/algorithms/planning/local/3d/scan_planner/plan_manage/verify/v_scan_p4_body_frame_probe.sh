#!/usr/bin/env bash
# v_scan_p4_body_frame_probe.sh —— 机体系/地图系归属探针的启动壳（#57／请求单 B9）
#
# 链与 v_scan_p4_cloud_map_probe.sh 同序（roscore → m2_gazebo → m2_mapping → 60_safety → 70_scan），
# 两处差别：**不投 goal**（无轨迹无重规划）＋**逐档原地转机体偏航**（用 set_model_state，不发 /cmd_vel）。
# 零改点：不动 p4_replan.py、不动 SEE_RADIUS/SEE_MIN_PTS/AVOID/到达门、世界件一字不动（运行时搬模型并还原）。
#
# 调用姿势自证：bash navigation/algorithms/planning/local/3d/scan_planner/plan_manage/verify/v_scan_p4_body_frame_probe.sh
# rc：0=判出机体系（盲区随机体转）1=判出世界/地图系（盲区固定）2=env/锁 9=前置或自锁不过
# 注意：**无判据行 ⇒ 改判 INVALID(9)**（"跑不动"不等于"跑不过"，坑30 同族）

P4_NAME='P4 机体系归属探针'
P4_PROBE_FILE='p4_body_frame_probe.py'
P4_ENV_VAR='BF_EVIDENCE'
P4_OUT_SUFFIX='p4_body_frame_probe'
P4_OUT_VAR='BF_OUT'
P4_OUT_FILE='bf.json'
P4_STEP_DESC="跑机体系/地图系归属探针（偏航档 ${PROBE_YAWS:-0,30,60,90}）"
P4_SUMMARY_STYLE='body'
P4_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$P4_DIR/v_scan_p4_probe_common.sh"
p4_probe_main
