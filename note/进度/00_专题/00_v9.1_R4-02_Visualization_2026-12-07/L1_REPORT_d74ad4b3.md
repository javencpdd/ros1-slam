# L1 独立复核报告 · R4-02I · d74ad4b3

- 被审提交：d74ad4b3770f4a0923a137cc795ccd8f1c1f13b5（feat(R4-02I): 生产中机器人模型只读渲染，VIS-T04 模型）
- 任务卡：T-20261207-14（plan R4-02I）；作用域：subprojects/visualization + 本专题目录
- 复核方式：只读；r4c-run 容器内整链重跑（--rviz-model），独立 L1 session
- 结论：**PASS**

## 1. 提交面（git show --stat / --name-status）

41 文件：production_model.rviz（+180）、joint_observer_check.sh（+14/-2）、README §14（+12）、VIS_T_MATRIX T04 行（1 行改）、evidence_i/ 其余证据。全部落在卡内白名单，无越界。

## 2. 实现检查

- production_model.rviz：fixed frame=map；rviz/RobotModel 显示 `robot` Enabled、Visual Enabled、Robot Description=robot_description；global_path（/v8/3d/global/path）、est_pose（/v8/local/pose）、TF 均启用。
- joint_observer_check.sh：新增 `--rviz-model`；`rosparam get /robot_description | head -c 200`、`rosparam list | grep -c robot_description`、DISPLAY=:99 `rviz -d production_model.rviz` → sleep 12 → `xwd -root` + convert → kill；块位于 probe 之后、MEASURE 之前，不阻断到达。

## 3. 独立重跑（r4c-run，2026-12-07 04:2x–04:27）

/opt/ros1-slam/workspaces/navigation/x86_sim/linux-amd64-noetic/eb60a068…/install，输出 /tmp/l1_i：
- robot_description_head.txt：非空 URDF XML（YAML 引号包裹，xacro 自动生成头）；robot_description_params.txt=1；
- rviz_production_model.png（62215 B）：Read 打开确认 `robot` 勾选，map 帧下 base_link 处灰色机体可见，global_path/EST 轴/TF 同屏；
- probe_prod.out：HANDSHAKE OK、TOPICS n=121、TF edges=7、**VERDICT PASS**、PROBE_RC=0；
- result.json：ok=true、gt_distance=0.0018 ≤0.15、last_1s_disp=0.0、gt_v_final=0、last_cmd_vx=0、outside_active=0；runner_rc：RUNNER_RC=0。

## 4. 已提交证据交叉核对

evidence_i：dist 0.0126、robot_description_head/params 存在、probe VERDICT PASS、截图与布局一致；README §14 读数与证据相符；VIS_T_MATRIX T04 转“通过（本地）”。后续 88318054 仅证据瘦身（raw 转 .gz、移除 payload/urdf），未改读数。

## 5. 边界与备注

- 模型/TF 权威仍属 Robots/Localization；本切片只读渲染，remote/formal 观察归 OPN-06（仅记录，不判）。
- 小瑕疵（不影响判定）：head 首字符为 YAML 引号；params 计数 grep 任意含 robot_description 的参数；`grep -c … || true` 会把 0 吞成非失败（本次实测=1）。
