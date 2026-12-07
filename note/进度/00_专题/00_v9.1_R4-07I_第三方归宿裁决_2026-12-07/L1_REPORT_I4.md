# L1 复核 · R4-07I-4 — PASS

被审：a8a99499（kindr 族迁 vendored／deeprobotics 反例退役／04 路径映射同步／evidence_i4）；复核起点工作树为空（`git status --short` 无输出），本报告为唯一新增件。

- 范围：280 件全在作用域＝196 R100（kindr 156＋kindr_ros 40 → `navigation/vendored/30_perception/libraries/`，内容 0 改动）＋63 D（`ws/src/30_perception/deeprobotics_local_height_map` 整包）＋12 A（evidence_i4 11 件＋README_I4）＋9 M（test_extrinsics_repo、lite3_perception README、v_tf_edge_conflict.sh、SENSOR_ODOMETRY_INVENTORY、elevation_costmap.yaml、note/02、04 映射、profiles.json、ws/README）。
- kindr 同字节：`ls-tree` 按映射全量比对 196/196（mode＋blob 全等）、0 改、0 缺、无 extra；evidence 的 pre/post TSV 与两棵树实物逐行全等；与 kindr_blob_compare.txt 一致。
- deeprobotics 退役：a8a99499 树内仅 1 处命中＝证据件文件名 `deeprobotics_delete_stat.txt`（源码面为零）；`--name-status` D＝63 件（`--name-only` 64＝63D＋该证据件）；profiles.json 无 deeprobotics；test 的 ALLOWED_EDGE_FILES 仅 lio_relay；删除前 7 测 1 FAIL（height_map_mini.launch base_link→body 反向边，args "0.243 0 0.176"），删除后 Ran 7 tests OK；note/02 坑100 在位（第 2022 行）。
- 门禁（本机重跑）：extrinsics unittest OK（7 测）rc=0；FD-H PASS=8 FAIL=0 ABSENT=1 rc=0（N6 49/49＋登记一致）；v_tf PASS=7 FAIL=0 rc=0（C1 阳性认出 30_3rd body→base_link 1 条、C6a 阳性认出 base_to_torso、C3 反向边 0 条、C5 基线全等＋coverage rc=0）。
- 构建/安装：lite3、x86_sim plan 复跑 rc=0 且与 evidence plan JSON 全等（kindr/kindr_ros 落新根、无 deeprobotics）；代际 `0c7b9aca…` 实存 `workspaces/`，install.ready.json 复读 identity_sha256=f9de47c3…、install 内 symlinks=0、`share/kindr`＋`share/kindr_ros` 在位、deeprobotics 命中 0、`scan_planner_node` 755；BUILD_RC=0（build.log）。
- 04 映射：§1 入口→`navigation/robots/lite3_bringup`；SCAN 上游→`vendored/30_3rd`；HDL→`vendored/20_localization`＋`data/maps/hdl_localization_map.pcd`；建图本体→`vendored/10_slam/faster_lio`；感知→kindr vendored、deeprobotics 退役；驱动→`navigation/robots/drivers`＋`vendored/00_drivers`；第三方→vendored 三组＋数据面；`ws/src/30_3rd|10_slam|20_localization` 仅存于历史旧路径列（§6）。
- 诚实性：C3（改为零反向边＝收紧）与 C5（基线＋未入基线登记，旧计数条件本已失真）已在 README_I4 §3 与脚本内文如实登记；C1/C6a 阳性对照仍在；README_I4 未写"已验收一切"（BUILD_RC=0 与门禁读数按实记录，未代签验收结论）。

非阻断备注：
1. 期望读数两处口径按实物订正：`ls-tree | grep deeprobotics` 命中 1（证据文件名本身）；`show --stat/name-only | grep` 命中 64（63 删除＋该证据件），源码面确为零。
2. 04「安全/监控」行仍写 `ws/src/navigation/safety`、§9 核对命令仍写 `ws/src/70_bringup/…`——在本提交前即已陈旧（a8a99499^ 安全包已在 `navigation/platform/navigation_safety`），非 I-4 引入；建议下轮顺手改。
3. v_tf 文件头注释仍描述旧 C3 语义（"共存时核 enable_urdf"），与正文新口径不一致；正文与 README_I4 已登记，仅注释滞后。
4. README_I4 §3 扫描面描述偏窄：launch 面实际也扩到 `subprojects/simulation/ws/src`（脚本两段均如此），属扩面非放宽。

绑定提交（完整）：`a8a99499cebf29199f040bea89d86b11f9d9dbcd`