# L1 复核 · R4-07I T-68 残留读者同步 · 42360a54

- 被审提交：`42360a54ad4c775b116b303fe515e001240d7709`（fix(R4-07I): 残留测试读者优先 navigation 源根）。
- 审验方式：独立 L1 子代理、只读复核，2026-12-07；主代理未参与判断。
- 结论：**PASS（7/7，无阻断）**

## 清单与证据

1. **变更面 PASS**：`git show --stat` 5 文件（m2 smoke、catalog.py、v_tf_extrinsic_gate.py、
   R4-07I_EXIT.md、t68_readers.txt）；diff 仅路径/命名解析，`MATCH_EPS` 与判据逻辑零改动。
2. **catalog 定位 PASS**：从 `/tmp` 与仓根两次均输出
   `/home/jack/ysc-code/ros1-slam`；`marked()` 为 note+(ws/src 或 navigation)，
   源码不再要求 ws/src 存在。
3. **v_tf 包根 PASS**：自测 8/8 OK；`package_roots('.')` = 45 包，
   `scan_planner → ./navigation/vendored/30_3rd/plan_manage`，`lite3_bringup`/
   `livox_ros_driver2` 两键存在；`--entry …mode_localize.launch --json` 解析出
   `navigation/vendored/00_drivers/livox_ros_driver2/launch_ROS1/msg_MID360s.launch`
   （`ok:false` 是恒等占位外参的既有判据结果，非解析失败）。
4. **m2 smoke PASS**：py_compile OK；源根列表 navigation 在前，ws/src 仅 `p.is_dir()`
   兼容回退（L70-71）。
5. **容器正式口径 PASS**：官方形式 rc=0，counts PASS 7 / FAIL 0 / INVALID 0 / NOT_RUN 0，
   verdict PASS。
6. **字面残留 PASS**：三文件 ws/src 仅注释或 legacy 回退；
   `dev.py lint` 断链 36、`docs --check` 548≠537 为既有基线，本提交无新增链接、未触 note/04。
7. **工作区 PASS**：`git status --porcelain` 0 行，无 `__pycache__` 残留（复核全程 `-B`，
   容器只读挂载）。

**L1 判定：PASS。**