# T-20261208-19 · 主仓 `ws/` 过渡工作区清退（2026-12-08）

- 卡：`T-20261208-19`（合并已作废的 `T-20261208-14`／`T-20261208-16`）｜负责人 `qoder`｜代次 1
- 施工基线：`ca042b605fd534b552e102a467bcea551b8d8532`（`docs(R5-01): 矩阵抬头补 1c678d77 回归指针`）
- 队列出处：`.ai/NON_LIO_QUEUE_2026-12-08.md` 第 1 项
- 本目录＝本卡全部证据原件；判定以各 `.out`／`.txt` 原件为准，本文只做索引与口径说明。

## 一、四条验收逐条对照

| 验收 | 结论 | 证据 |
|---|---|---|
| ① `ws/README.md` 导航职责迁移完成且无断链 | 已完成：`ws/README.md`（83 行）删除，其「按工作查入口／自研包与接口索引／工作边界」三节整体迁入 `navigation/README.md`，其余引用改指权威入口；整仓 lint 断链数删除前后一致（36），`navigation/README.md` 仓内相对链接 23 条无断链 | `lint_before_delete.out`／`lint_after_final.out`（两件逐字节相同） |
| ② 全部活引用改完并有正反控 | 已完成：9 个文件改毕（见 §三）；正控＝VCC／lint／docs／容器门禁四组读数删除前后一致；反控＝把 `ws/` 移走即触发 VCC `rc=9` 拒跑 | `vcc_host_before.out`／`vcc_host_after.out`／`vcc_host_negative_ws_absent.out`／`gate_container_before.out`／`gate_container_final.out` |
| ③ R4-07I 出口证据 `ws_clear_audit` 的可复核口径有书面说明 | 已完成：见 §四 | `ws_clear_audit_after.txt` |
| ④ 删除范围只限主仓 `ws/`，退净与独立 L1 PASS | 删除范围＝主仓 `ws/` 顶层 8 项全清（1.2G）；容器命名卷与 `subprojects/simulation/ws` 未动（见 §五）；独立 L1 总评 PASS，报告＝本目录 `L1_独立复核报告.md`（附 3 处文字更正，已按报告订正本文） | `ws_inventory_before.txt`／`volumes_and_simws_after.txt` |

## 二、删除范围与实测

删除前（`ws_inventory_before.txt`，2026-12-08T01:48:03Z）：

| 项 | 计数 |
|---|---|
| `ws/src` | 0 文件（R4-07I-5 已物理清空） |
| `ws/build` | 2560 |
| `ws/devel` | 659 |
| `ws/install` | 1472 |
| `ws/.profiles` | 2（含 `x86_sim/src/*` 符号链接） |
| git 跟踪件 | 仅 `ws/README.md` |
| 体积 | 1.2G |

删除后：主仓 `ws/` 仅剩受跟踪占位 `ws/.gitkeep`（0 字节）。`build`／`devel`／`install`／`.profiles` 属 root 属主，宿主用户无法 unlink，经 `docker exec r5-builder rm -rf /opt/ros1-slam/ws` 清除后由宿主重建 `ws/` 与 `.gitkeep`（属主 `jack`）。

## 三、活引用同步清单（本卡实际改动的 9 件 + 1 删除）

| 文件 | 改动 |
|---|---|
| `navigation/README.md` | 接收 `ws/README.md` 三节；抬头与「按工作查入口」原两处 `../ws/README.md` 链接改指 04 映射与本文件下方各节 |
| `README.md` | 导航表 `ws/` 行改为「已清退（T-20261208-19）」并指明源码在 `navigation/` 与仿真分仓、生成空间在 `workspaces/` |
| `note/09_跨工具协作契约.md` | 权威面表述改为 `README.md` 导航表 + `navigation/README.md` + `note/` + 计划书 |
| `note/架构/项目架构与目录.md` | §2 入口去掉 ws 链接、平台根改 `navigation/platform/nav_platform/`；§5 生成物口径补「主仓 `ws/` 已清退」 |
| `note/开发避坑指南/04_算法与路径映射.md` | 5 处：第 6／8 行删 ws/README 链接；第 132／140／188 行改指 `navigation/README.md` 与实物 |
| `note/10_真机上机Runbook.md` | 仿真端口行出处改 `navigation/README.md` 工作边界 |
| `tooling/standards/rules.json` | 删 `ws/README.md` 的 entry 条目（24 条） |
| `scripts/verify/v_project_standards.py` | `ENTRIES` 首项 `ws/README.md` → `README.md`；实跑 `rc=0`、coverage `entry=5` |
| `tooling/build/README.md` | 抬头记 2026-12-08 清退；`WS` 默认段改为「`WS/src` 缺失时 `plan` 按无过渡源码继续，正式构建须带 `--workspaces-root`」 |
| `ws/README.md` | 删除（职责已迁） |

卡片作用域内**核实后未改**的件（均带存在性守卫或走容器命名卷/仓内路径，删除 `ws/` 后行为不变）：
`scripts/verify/run_gate_chain.sh`、`premap_check.sh`、`v8_isolation.py`、`test_v8_isolation.py`、`v_tf_extrinsic_gate.py`、`loc_loss_controls.sh`、`m1_hdl_support.sh`、`_iso_alt_wrapper.sh`、`v_deferred_clause_scan.sh`、`tooling/far_overlay/env.sh`、`docker/build.sh`。

## 四、`ws_clear_audit` 可复核口径（验收 ③）

R4-07I-5 的原始口径（`note/进度/00_专题/00_v9.1_R4-07I_第三方归宿裁决_2026-12-07/evidence_i5/ws_clear_audit.txt`）＝三条：

1. `ws/src` 实物缺席（`WS_SRC_ABSENT`）；
2. `find ws -name package.xml | wc -l` ＝ 0；
3. 干净检出（`git archive <commit>`）下同样缺席（`CLEAN_WS_SRC_ABSENT`）。

本卡清退后**同一组命令在 HEAD 上重跑**，读数见 `ws_clear_audit_after.txt`：

| 项 | 读数 |
|---|---|
| `ls -A ws` | `.gitkeep` |
| `ws/src` 实物 | `WS_SRC_ABSENT` |
| `find ws -name package.xml \| wc -l` | `0` |
| `ws` 下忽略件（`git ls-files -o -i --exclude-standard ws`） | 空（原口径此行为 `!! ws/.build.lock`） |
| 干净检出 `ws/` 条目 | `ws/`、`ws/.gitkeep` |
| 干净检出下 `ws/src`／`package.xml` | `CLEAN_WS_SRC_ABSENT` |

口径说明（书面）：

- 干净检出对照用**本次提交的 index tree**（`git write-tree`；因 `ws_clear_audit_after.txt` 自身内容含该 tree 哈希，取「除该文件自身外的全部本次改动」的 tree `797a4b09d5f9bb37e7e8c75715e5c796e9526629`）而非工作树，证明 `ws/src` 缺席不依赖工作树残留；提交后复核式＝`git archive HEAD | tar -t | grep '^ws/'` 应只出 `ws/` 与 `ws/.gitkeep`；
- 原口径里 `ws` 下的忽略件（`.build.lock` 等）已随清退消失，故「忽略件」一行由 `!! ws/.build.lock` 变为空——这是清退的**预期结果**，不是口径失效；
- 保留 `ws/` 根与 `.gitkeep` 的理由见 §六；因此 `ws/` 仍是仓身在位的真实目录，R4-07I 出口证据中「`repo_root()` 以 `note/` +（`ws/src` 或 `navigation`）为标记」的判据继续成立（`navigation/` 在位）。
- 复核命令（任意时刻可重跑）：
  ```bash
  ls -A ws; [ -e ws/src ] && echo PRESENT || echo WS_SRC_ABSENT
  find ws -name package.xml | wc -l
  git ls-files -o -i --exclude-standard ws
  git archive HEAD | tar -t | grep '^ws/'
  ```

## 五、未动边界（验收 ④）

`volumes_and_simws_after.txt`：

- 命名卷在位：`docker_ros1_x86_sim_{build,devel,install,profiles}`、`docker_ros1_ros_home`、`docker_ros1_logs`；`ros1-slam-dev`／`ros1-slam-sim` 仍把它们挂在 `/opt/ros1-slam/ws/{build,devel,install,.profiles/x86_sim}`——**卷内数据未被本卡触碰**。
- `subprojects/simulation/ws` 在位且未动：`build/ devel/ install/ src/ .catkin_workspace`，文件计数 1640。
- 主仓 `ws/` 顶层仅 `.gitkeep`。

## 六、为什么保留 `ws/` 根与 `.gitkeep`（不删净）

`scripts/verify/v_citation_check.sh` 自 R407 起有**根完整性自检**：要求 `note/` 与 `ws/` 都是真实非符号链接目录，且 `os.walk` 可见文件数 ≥ `VCC_MIN_CENSUS`（缺省 1000），否则当场 `rc=9` 拒跑、不产出 RED/AMBER/OK。

- 反控实测（`vcc_host_negative_ws_absent.out`）：`mv ws ws.bak` 后 VCC 立即 `rc=9`、`★前置缺失：ws/ 不在位`；恢复后回到 `rc=6`。
- 若把 `ws/` 整目录删净，在册基线 `VCC rc=6` 会变成 `rc=9`（前置缺失）；而改 `v_citation_check.sh` 的根自检属**放宽判据**，本轮未获授权。
- 故保留 `ws/` 根（真实目录、含受跟踪 0 字节 `.gitkeep`）：`ws/src` 与全部生成物已清退，`ws/` 不再承载任何源码或构建产物。

## 七、正控读数（删除前后一致）

| 件 | 删除前 | 删除后 |
|---|---|---|
| 宿主 VCC | `rc=6`；文档=68 单点引用=798 OK=524 RED=45 AMBER=69；目标=150／忽略集内=21 | 同上，逐项相同 |
| 宿主 VCC 可见文件数 | 126571 | 125154（−1417，全部来自 `ws/` 生成物） |
| 容器门禁（整仓可写容器，用户 `ros1-slam`） | ISO `rc=1`（`ws_src_files=0`）／DC `rc=0`／PYST `rc=0`（被检 69）／VCC `rc=6` | 同上（`gate_container_final.out`，去时间戳后与 `gate_container_before.out` 逐行相同） |
| 整仓 lint | 断链 36／孤儿 378／戳失真 22 | 逐字节相同；清退后复跑 `rc=5`、计数不变（`lint_docs_final_with_rc.out`）。专题 README 入库后再跑：面 529→530、孤儿 378→379（新增件自身），断链仍 36 |
| `docs --check` | `[fail] 04 段数 548 ≠ 期望 537`（既有） | 逐字节相同；复跑 `rc=9`（`lint_docs_final_with_rc.out`） |

VCC 唯一实质差异＝「面条件」里忽略件的**解析路径**：`ws/install/share/lite3_gazebo_sim/*` 9 件改解析到 `subprojects/simulation/ws/install/share/lite3_gazebo_sim/*`（同名仿真分仓安装件），另 1 件由 `workspaces/…/c0c006b9…/elevation.py` 换为 `workspaces/…/693efd63…/70_scan.launch`；目标总数 150／忽略集内 21 与全部计数、判定不变。另有一条 AMBER 的目标路径同步改为仿真分仓（同一文件同一行 55，档位仍 AMBER）。

## 八、构建指纹中性（R5-01 在册代际仍可复现）

`build_plan_after.out`：清退后 `--plan` 仍返回
`build_key = 1c678d772ab7a6472a602e087012fbb2af22d041d66b1b61cd5c14792fe79b7a`（与在册代际一致）、
`"workspace": "/opt/ros1-slam/ws"`、`cache_conflicts: []`。
原因：`build_key` 只由 generation 字典（target/abi/profiles/package_sources/builder/environment/python/rosdistro）决定、不含 workspace 路径；本卡未改任何 catkin 包内文件，故 `package_sources_sha256` 不变。

## 九、扩围登记（主理人 2026-12-08 授权）

卡片原作用域外的 7 件，均为删 `ws/README.md` 后的活引用：

`tooling/standards/rules.json`、`scripts/verify/v_project_standards.py`、`README.md`、`note/09_跨工具协作契约.md`、`note/架构/项目架构与目录.md`、`note/开发避坑指南/04_算法与路径映射.md`、`note/10_真机上机Runbook.md`。

## 十、有意未改的文件与理由

| 文件 | 理由 |
|---|---|
| `subprojects/simulation/ws/src/lite3_gazebo_sim/README.md`（第 7 行行内代码提及 `ws/README.md`） | 位于 catkin 包 `lite3_gazebo_sim` 内，改动会变 `package_sources_sha256` → 新 `build_key` → 在册代际 1c678d77 不再可复现；且它是行内代码而非 markdown 链接，自动断链检查不报 |
| `navigation/algorithms/mapping/lite3_slam/config/faster_lio_outdoor.yaml` | 同属包内文件（build_key 风险），且非本卡活引用 |
| `note/02_问题与坑.md`、`note/04_配置改动diff.md`、`note/计划书v4／v5／v8.1`、`archive/` | 历史件，按队列「不回改、只在证据登记」 |
| `.qoder/rules/ros1-slam-collab.md` | 已退出执行的旧规则原文，仅供追溯 |
| `scripts/verify/v_citation_check.sh` | 改它＝放宽/收紧判据，未授权（见 §六） |

## 十一、附记：`ros1-slam-dev`／`ros1-slam-sim` 里 PYST `rc=123` 与本卡无关

`pyst_dev_ro_mount_note.out`：这两个容器把 `navigation` 挂为 **ro**，`v_py_static.sh` 的 `python3 -m py_compile` 写 `__pycache__` 必失败（`OSError: [Errno 30] Read-only file system`），**26 件** `[FAIL]` 全部在 `navigation/` 下（证据原件 26 行） → 该姿势下 PYST 恒 `rc=123`（被检件数仍 69）。同一件在整仓可写容器内 `py_compile OK`。在册姿势（整仓可写容器 + 用户 `ros1-slam`）下删除前后四件读数完全一致（§七）。

## 十二、已知残余

- `ros1-slam-dev`／`ros1-slam-sim` 仍带旧 bind `宿主 ws/src → /opt/ros1-slam/ws/src`（创建于 2026-12-03／04，早于 R4-07I-5 撤挂载）。宿主 `ws/src` 已不存在，容器内该路径现为空；若**重启**（非重建）这两个容器，Docker 可能按旧挂载在主仓重建 root 属主空 `ws/src`。现行 `docker/docker-compose.yml:105` 已不挂 `ws/src`，重建容器即消除。
- `ws/` 根按 §六 保留为占位目录；若日后裁定放宽 VCC 根自检，可再删净。
- `note/计划书v8.1/README.md:19` 仍有一枚真链接 `[ws入口](../../ws/README.md)`：v8.1 属历史计划书，按队列「历史件不回改、只在证据登记」未动；全仓断链检查（lint）不覆盖该面故不报红。L1 报告 R1 已登记为由主理人裁定的口径条件。
- `web/index.html:518` 标签文字仍写「依据：项目架构与目录 · ws/README」（纯文本、非链接）：官网属 R4-05 范围，不在本卡作用域，未动。L1 报告 R2 已登记。

## 十三、证据清单

| 文件 | 内容 |
|---|---|
| `ws_inventory_before.txt` | 删除前主仓 `ws/` 清单、计数、体积、git 跟踪件、符号链接 |
| `ws_clear_audit_after.txt` | 清退后 R4-07I 口径复核读数（§四） |
| `volumes_and_simws_after.txt` | 命名卷、容器挂载、仿真分仓 `ws` 未动 |
| `vcc_host_before.out`／`vcc_host_after.out` | 宿主 VCC 删除前后 |
| `vcc_host_negative_ws_absent.out` | 反控：`ws/` 缺席 → `rc=9` |
| `gate_container_before.out`／`gate_container_after.out`／`gate_container_final.out` | 容器门禁 ISO／DC／PYST／VCC（`final` 为清退后重跑，与 `before` 去时间戳后逐行相同） |
| `pyst_dev_ro_mount_note.out` | dev/sim 只读挂载导致 PYST `rc=123` 的归因（§十一） |
| `build_plan_after.out` | 清退后 `--plan` 输出（`build_key` 不变） |
| `lint_before_delete.out`／`lint_after_delete.out`／`lint_after_final.out` | 整仓 lint（`before` 与 `final` 逐字节相同） |
| `lint_docs_final_with_rc.out` | 清退后复跑 lint（`rc=5`、断链 36／孤儿 378／戳失真 22）与 `compile_notes.py --check`（`rc=9`） |
| `docs_check_before_delete.out`／`docs_check_after_delete.out` | `docs --check`（逐字节相同） |
