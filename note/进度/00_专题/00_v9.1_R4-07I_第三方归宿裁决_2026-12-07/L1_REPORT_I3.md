# L1 复核 · R4-07I-3 — PASS

被审：b76fea67（七包迁移/引用同步）、8e9d92e0（四工况探针/证据）；基线 9dea77cc，区间恰 2 提交，报告前工作树为空。

- 同字节：138 同/0 改/0 缺；extra 8（README+7 PROVENANCE），与 blob_compare.txt 一致。
- 门禁：FD-H PASS=8 FAIL=0 ABSENT=1；coverage 单测 5 OK。
- 解析：lite3/x86 plan rc=0，与 evidence JSON 全等；七包均落 vendored/30_3rd。
- 安装：66e664da identity=34227c42（复算同）；symlinks=0；七包 share 在位；scan_planner_node 可执行；无 launch 为上游无 install() 既有缺口（已登记，活体走 devel）。
- 证据：normal3/flat FAIL（6406.7/831.1 m）、obstacle INVALID（occ 0<20）、cancel FAIL（ack null/0.5645 m）、locloss PASS（0.578 s/0 m）；7/7 节点、bspline 收发、path_ready 120 有出处；未把 SCAN 写成通过。
- 引用：旧根仅剩测试夹具与 vcc 登记；registry/coverage/FD-H/仿真脚本指新根；探针与 v_scan_bt 改动在提交内。

非阻断备注：
1. README §4「SCAN 四工况未通过」偏粗：locloss 实为 PASS，表内已分列。
2. b76fea67 夹带 .gitignore+data/maps/README.md（I-2 主题、闭合 L1_REPORT_I2 备注），在 T-64 作用域外，内容无害。
3. R4-07_CLOSURE_MATRIX 仍记「保留 ws/src」（历史裁决，已被 I-3 取代，待统一）。
4. diag/locloss harness.log 末行「SCAN-BT 结论=PASS」为 rc=0 通用文案，判读以 probe.json 为准。
- 绑定提交（完整）：`b76fea6724a63a669b646533d1a4ebc433dbda1f`（迁移/引用同步）、`8e9d92e027fac4ab7c44db9e84224d1aba8051c0`（四工况探针/证据）。
