# L1 独立复核报告 · T-20261205-23（R3-06F 2D 导航退役）

被审提交：`8f575c0681f82feb9e85b4ad2dc5342eae4b9cd9`（父 `0d603a6b`）。单元 `agent-l1-r306f`／会话 `l1-8f575c06`，未参与施工；证据逐件复核，不采信 README 结论。

1. **删除与保留：PASS**。`git diff --diff-filter=D 0d603a6b 8f575c06` 共 355 件，与 `r306f_deleted_manifest.tsv` 逐行同集；抽 15 件（planar/lite3_navigation/flat2d/launch）按 `git show 0d603a6b:<path>` 重算 sha256/bytes 全符；三树五 launch 已删，calibration/terrain/`lite3_scan`（navigation/algorithms/planning/local/spatial/scan）/共享接口保留。
2. **构建：PASS**。profiles 两目标去 `lite3_navigation`；Dockerfile 自检、`gen_shell_pkgs.sh` 同步；两代际 build_key `1447bf02…`/`693efd63…`、identity `00d40859…`/`ad72a51a…`、install.ready `d4fe130d…`/`52b6985d…` 与 README 一致；setup `42e35f97…`、inventory `f222650e…`；`BUILD_RC=0`。
3. **安装态：PASS**。两 install 树三退役包名 0 命中；probe 日志 `SOURCE_TREE_PRESENT=NO`、`PUBSUB_OK`、MapDelta MD5 `588bc239…`；lite3 闭包 roots=22/packages=31、退役名 0。
4. **门禁/测试：FAIL（阻断 B1）**。复跑 SYN 88 rc=0、PYST 70 rc=0、mapping 9/9 PASS、nav_bt Ran1 OK，与留存同值；framework 454 项 3F/5E 全为既有 `E_LAUNCH_TYPE`。但 `test_v8_isolation.py` 改写指向不存在的 `ws/src/40_navigation/lite3_scan`，现跑 2F/31E（基线 2F/19E）⇒ 新增 12 ERROR；旧路径测试入口改写失效，README§6 未登记。
5. **计划/清单：PASS**。施工计划 R3-06 行与任务队列已登记；清单分类 6/25/296/5/23 复算合计 355。
6. **L1 绑定**：本报告绑定上述提交。

不阻断：B2 `verification/catalog.py` 仍登记已删 `test_nav_init_readiness`（navigation.app 缺模块 rc=1，基线同 rc 异因）；B3 白名单外改动 4 件未登记扩围（nav_platform/README.md、contracts/expected_components.txt、scripts/preflight_navigation.sh、framework/nodes/nav_init_readiness_node.py）；B4 docker/README§4.6.1 与 bringup README 仍以 MBF/已删 launch 叙述；DC 自测以 `DC_ROOT` 复跑 rc=0。

**总评：FAIL**（阻断 1 项：B1）。
