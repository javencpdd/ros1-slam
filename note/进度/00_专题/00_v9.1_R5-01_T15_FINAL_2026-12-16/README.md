# T-20261215-15 · R5-01 最终代际全矩阵门禁与出口评估

> 卡片：`.ai/tasks/T-20261215-15.md`；交接 §7。冻结最终源码/安装/容器身份并评估 R5-01 正式出口；
> 仅在所有适用项于最终代际、原判据下有独立 L1 支持时才可改判达到；真机/ARM 保持 NOT_RUN；只 commit 不 push。

## 0. 结论：R5-01 正式出口仍为「未达」

- **冻结（最终）**：最终源码/安装代际 `build_key=a1916d7a3bd4275383cffb023079231d93a125ef1541a5ccff73a01290981f63`
  （`install.ready.json` identity `1acebef1…`/setup `42e35f97…`/python inventory `e4be182d…`）；
  自该代际构建提交 `77954c9e` 起生产面（navigation/subprojects/scripts/tooling/docker/data）无改动
  （`freeze.txt production_diff_since_build=none`）；容器 `verify_install.py rc=0`、`NAV_INSTALL_PREFIX` 指向本代际；
  `main` 领先 `origin/main` 13 个提交（只 commit 不 push）。
- **最终代际已有运行读数（原判据，不互代）**：
  - **P4 HDL（T-12）**：normal FAIL（HDL 运动期 est/gt 发散，est 0.150/gt 0.839/BT未reached）、obstacle PASS、
    locloss FAIL（formal `/hdl_gate/set_enabled` 注入成功、stop .367s/coast .0221m、恢复不动，rearm false）、cancel PASS
    ⇒ 2 PASS / 2 FAIL。
  - **two_floor（T-11）**：upper_detour PASS、blocked PASS（E_PLAN_NO_ROUTE）；default/upstairs FAIL（E_LOCAL_SUPPORT，
    navigation/tracking v3 互斥 cell 跨面过渡缺陷，作用域外未改）、downstairs FAIL（app 到达但 validation Z 积分失败）
    ⇒ 2/5 PASS。
  - **SCAN（T-13）**：normal PASS；obstacle INVALID（p4_bt_probe readiness 120s 未成立）；cancel 双口径 new PASS
    （归零 0.101s/5s 停稳 0.0m≤0.01）而 legacy INVALID（lio_moved false .1847<0.25），整体 FAIL；locloss FAIL
    （kill super_lio_online 后 cmd never zero）⇒ 1 PASS / 2 FAIL / 1 INVALID。
  - **R5-01 既有面**：源码矩阵 58/61、安装态 57/2/2 仍按既有登记；T-09 m2 stageA/B（10/0、8/0）读数属代际
    `c5587021…`，不洗成最终代际；T-09 的 13 栈/super_lio 默认/存图、T-10 结果同步、T-14 三项裁定（FAR 实验后端不阻塞、
    Safety 仅仿真/安装态边界且真机 NOT_RUN、OPN-03 在线未授权/离线 traversability.public PASS）在册。
- **门禁/文档**：`gate_chain.txt`（宿主 dev gate：sim-viz 服务未运行，未解析到 rc=N，gate_rc=9）；
  容器 `gate_chain_container.txt` 见本目录；不把空输出/链 rc 当绿，按成员自身 rc 与在册调用式判读。
  `docs --check` 既有 `04 段数 566 ≠ 期望 537`（本卡追加后）；lint/pitfall 见证据。
- **出口判定**：仍有未闭合适用项——two_floor 3/5（navigation/tracking 跨 cell 过渡缺陷）、P4 HDL normal/locloss
  运动期估计漂移、SCAN obstacle INVALID/cancel legacy INVALID/locloss FAIL、最终代际全矩阵/门禁未全绿（含既有 VCC/
  文档基线红与 gate 未解析项）；按卡面“仅当所有适用项在最终代际、原判据下有独立 L1 支持时才可把出口改为达到”，
  **R5-01 正式出口继续「未达」**，列剩余项如上；真机/ARM 仍 NOT_RUN，不宣称真机已验证；不启 R5-02/R5-03。
- 证据：`freeze.txt`、`gate_chain.txt`、`gate_chain_container.txt`、`matrix_final.txt`、`docs_lint.txt`、`pitfall_validate.txt`、
  `code_checks.txt`、L1 报告（后置归档）。

## 1. 剩余项与边界

1. two_floor default/upstairs/downstairs：需在含 `navigation/` 作用域卡修复 tracking 互斥 cell 过渡/边界渐近驱动后复跑。
2. P4 HDL normal/locloss：地图/评测口径已对齐（place 0.029–0.040m），但 HDL 运动期估计漂移导致 GT 未到/rearm 未解锁（估计器线）。
3. SCAN obstacle/locloss/cancel legacy：readiness 未成立、kill super_lio_online 后未归零、legacy LIO 运动前置不足（应继续查明或按适用工况另案）。
4. 最终代际全矩阵/门禁：未全量重跑；既有 VCC/ISO/docs 04 段数（566≠537）等基线红仍在册，不得只看链 rc。
5. 真机/ARM：NOT_RUN；R5-02/R5-03 未启动。
