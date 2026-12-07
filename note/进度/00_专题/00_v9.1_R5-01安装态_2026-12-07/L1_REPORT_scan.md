# L1 复核 · R5-01 SCAN 安装态 · b638d61a

- 被审提交：`b638d61a985a6efc3668af940f2143528cc01dac`
  （feat(R5-01/SCAN): 安装态启动与四工况取证）。
- 审验方式：独立 L1 子代理、只读复核 + 安装代际复跑，2026-12-07；主代理未参与判断。
- 结论：**PASS（8/8，无阻断）**

## 清单与证据

1. **变更面 PASS**：38 文件仅 SCAN/verify/note；`navigation/vendored/30_3rd` 自
   `83f2518e^..b638d61a` diff 为空，上游未改。
2. **资源 PASS**：`scan_advanced_param_base.xml` 与上游 `advanced_param.xml` `cmp` 0
   （sha256 同 `71760e5e…`）；`70_scan.launch:37` 默认指壳包 base 副本。
3. **代际 PASS**：`10644a56…` 存在；identity `e7662526…` 与 install.ready 一致；
   install symlink=0；`share/lite3_scan/launch` 两件在位且副本 cmp 0。
4. **安装展开 PASS**：`SCAN_WS_SETUP=<gen>/install/setup.bash` 下
   `v_scan_launch_expand.sh` **PASS=8 FAIL=0**；L3/L8 均落 install。
5. **工况证据 PASS**：normal FAIL（goal -0.474,3.598、dist_end 3872.659、arrived=false；
   start -0.0918,-0.00295，规划段漂移）；cancel FAIL（ack null、still_disp 0.4983、
   cancel_unacked）；locloss PASS（3.572 s/0.0）；障碍 NOT_RUN（未证注入）均明示。
6. **安装实载 PASS**：三工况 `gazebo.log` 均 `load csv file name` 自 10644a56 install；
   harness 均「节点: 7/7」。
7. **诚实性 PASS**：未把正常/取消失败洗成 PASS、未称 SCAN 正式出口。
8. **基线 PASS**：docs 548≠537、lint 36 为既有。

## 更正说明

- 主代理初稿把 normal 失败写成“地图目标 vs LIO 原点帧不一致”；复核确认本工况
  `m2_gazebo` 未传 spawn（默认 0,0），BT 目标与 SCAN 首段同帧；失败根因是
  **既有里程计/规划发散**（后续重规划段持续漂移），已在 SCAN_INSTALL 订正。

**L1 判定：PASS。**