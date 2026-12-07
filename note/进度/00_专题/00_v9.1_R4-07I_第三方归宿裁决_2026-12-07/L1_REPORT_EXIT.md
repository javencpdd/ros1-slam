# L1 复核 · R4-07I 出口登记 · 183aeea3

- 被审提交：`183aeea3b48f68775d182b6042c64c5b0b688dd1`（docs(R4-07I): 出口登记与矩阵终版）。
- 审验方式：独立 L1 子代理、只读复核，2026-12-07；主代理未参与判断。
- 结论：**PASS（8/8）**

## 清单与证据

1. **变更面 PASS**：`git show --stat` 仅 5 文件（3 md + 证据 txt + 1 md），369/40 行；
   numstat 无代码/二进制；提交信息与内容相符。
2. **26 包去向 PASS**：EXIT 表脚本抽验 25 条新路径全部存在；
   `deeprobotics_local_height_map` 无新路径且注“退役删除”；6 CSV 合计 **152,841,025 B**、
   `map.pcd` **32,752,512 B**；sha256 `aa486c66…553`、`a54b84b5…e91` 实测一致。
3. **唯一性与清空 PASS**：46 清单/45 包名，唯一重名 livox_ros_driver2 双清单（同包切换件）；
   25 名在 `navigation/` 逐名命中（Sophus→sophus、plan_manage→scan_planner、
   livox_ros_driver 在 faster_lio/thirdparty）；`ws/src` 不存在、`find ws -name package.xml`=0。
4. **入口读数 PASS**：`test_launch_xml.sh` 93 份/0 失败 RC=0；compose 中 ws/src 仅 4 行注释，
   活动挂载 0。
5. **矩阵终版 PASS**：`R4-07_CLOSURE_MATRIX.md` §2 已改 29/29，与
   `R4-07_DEBT_O_SIGNOFF.md` 逐项签署一致；§5 三项读数与 EXIT 同源，无算术错误。
6. **出口评估同步 PASS**：`R4-07_EXIT_ASSESSMENT.md` 26 包行已改“已全审（R4-07I 终版）”，
   §5 与 EXIT 一致。
7. **架构文档 PASS**：`note/架构/项目架构与目录.md` 48 链接自解 0 断链（父版 33 条旧
   `ws/src` 断链）；`dev.py lint` 断链 36 均在本提交未触碰的既有文件（本提交 5 文件均 0 断链）；
   `docs --check` 仅既有 `04 段数 548≠537`；diff 仅路径映射与分层表，未改判据语义。
8. **诚实性 PASS**：EXIT §3 如实列 T-68 待收尾（`catalog.py:11/15`、
   `v_tf_extrinsic_gate.py:39` 实测仍含 ws/src 字面），不称已清零；§5 明示 R5-01
   安装态全量矩阵/最终门禁未执行。

## 非阻断

- “31 处”按改写行计改为“33 条链接”，已在 EXIT 订正（链接条数口径）。
- `项目架构与目录.md` 文内日期早于提交日期，属既有提示项。
- `exit_audit.txt` 记录 HEAD=37d956d3（父提交），读数经复跑一致。

**L1 判定：PASS。**