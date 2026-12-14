# 第三方算法全量迁出仓外（T-20261214-06，2026-12-14）

> 主理人指令：把 `navigation/vendored` 整棵迁到仓外同构根，主仓只留登记与 pin。
> 本卡输入：`baseline_sha256.tsv`（3662 件 / 树哈希 `052e9ca04e6b3c3e`）＋`pin_third_party_tree.py`＋交接件。

## 0. 结论

- `navigation/vendored` 整棵（3662 跟踪件 / 67 MiB）已迁 `/home/jack/ros1-slam-archive/third_party/navigation/vendored`；
  主仓 `git ls-files navigation/vendored`＝0，无空壳/软链；`navigation/` 由 ~85M 降到 **18M**。
- 仓外根独立 git（首提交 `e041afa`，1 个提交、status 干净；`.gitattributes * -text` 保字节；
  `carry_in/` 保存原未跟踪件 `livox_ros_driver2/package.xml`，与树内物理件同 sha，pin 仍 3662）。
- pin：`--verify baseline_sha256.tsv` **rc=0**、`tree_hash=052e9ca04e6b3c3e`。
- 构建闭包不变：`lite3` 32 包（vendored 12）、`x86_sim` 45 包（vendored 16）；
  `extra_sources` 含仓外根；环境变量 `ROS1_SLAM_EXTERNAL_ROOTS` 可覆盖（镜像内路径不同）。
- 镜像：Dockerfile builder/runtime 用 named context `thirdparty` 带入；`docker buildx build --check` rc=0，
  named-context 最小实跑 rc=0；完整镜像重建**未验**（另卡）。
- 六件 v_*/校验脚本变量化并实跑（见 §4）；外参单源测试 9 OK；计划器 44 OK；覆盖自测 5 OK。
- 已知红不加：lint 断链 40、docs 04 段 551≠537、registry 3F+1E（与迁移前同值/仅 04 +1 段）。

## 1. 迁移面与方案（同构根）

- 落点 `/home/jack/ros1-slam-archive/third_party/navigation/vendored/...`：与主仓 `navigation/` 同构，
  `manifest_overrides` 键（如 `vendored/00_drivers/livox_ros_driver2`）一字不改即可命中。
- 迁移期间上游字节零改动（pin 逐件全等）；仓外根已建 git，后续允许修改时 `git diff` 即改动史。
- `message_logger/.git` 为悬空 worktree 指针（指向已不存在的 /tmp 路径），迁前删除；
  其余 `.git` 无。
- `livox_ros_driver2/package.xml` 原为上游 `.gitignore` 忽略的未跟踪件但构建必需：树内物理保留
  （不入仓外 git 的 vendored 跟踪面），`carry_in/` 同路径副本入库（sha 同），说明见 `CARRY_IN.md`。

## 2. 代码面

- `tooling/build/profiles.json`：新增 `external_roots`（唯一绝对路径登记处）。
- `scripts/build/target_workspace.py`：`plan()` 读 `external_roots`；环境变量
  `ROS1_SLAM_EXTERNAL_ROOTS`（冒号分隔）优先；仓外同构根与 `navigation/` 一样享 `manifest_overrides`；
  `extra_sources`/identity 记录实际生效值。新增自测：同构根命中 override＋env 覆盖优先。
- `scripts/verify/pin_third_party_tree.py`：docstring/help 示例改仓外表述（行为不变）。
- 六件脚本（v_fd_h/v_tf_edge/v_scan_o1/v_scan_relay_equiv/retake_driver/v_w3）：
  `TP_ROOT="${ROS1_SLAM_THIRD_PARTY_ROOT:-/home/jack/ros1-slam-archive/third_party/navigation}/vendored"`＋
  目录缺失 rc=9；`v_tf_edge` 扫描根加入仓外 vendored（C1 阳性对照在迁移后仍认出已知边）。
- `test_extrinsics_repo.py`：删 `'vendored' in path.parts` 豁免（扫描根只在仓内），阳性对照改合成边，9 OK。
- `a6_ndt_recovery_live_smoke.py`：容器路径改镜像落点 `/opt/ros1-slam/thirdparty/navigation/vendored/...`。
- `.gitignore`：删 faster_lio tbb tgz 旧规则；加 `/thirdparty/`（镜像内挂载点，防主仓 git 误判未跟踪）。

## 3. 镜像

- Dockerfile builder/runtime 两段：`COPY --from=thirdparty navigation ${WS_ROOT}/thirdparty/navigation`；
  `ENV ROS1_SLAM_EXTERNAL_ROOTS=/opt/ros1-slam/thirdparty/navigation`。
- 构建命令（`docker/README.md`）：`docker buildx build --build-context thirdparty=/home/jack/ros1-slam-archive/third_party …`；
  缺该参数 builder 阶段 exit 2；不加 `# syntax=` 行（沿用既有禁令）。
- 读数：`--check` rc=0；最小 named-context 构建（alpine COPY+RUN head）rc=0。

## 4. 验收读数（§6 十行）

| # | 判据 | 读数 |
| --- | --- | --- |
| 1 | `git ls-files navigation/vendored \| wc -l` | **0** |
| 2 | pin `--verify` | **rc=0**，3662/3662，`052e9ca04e6b3c3e` |
| 3 | plan lite3 | **rc=0**，packages=32，vendored=12，extra_sources 含仓外根 |
| 4 | plan x86_sim | **rc=0**，packages=45，vendored=16 |
| 5 | 六件脚本 | bash -n 全过；实跑 rc：v_fd_h 0(PASS8/FAIL0)、v_tf_edge 0(PASS7/0)、v_scan_relay_equiv 0(基线即 FAIL)、v_w3 0(基线即 FAIL 3)、v_scan_o1 0(PASS37/0，§4.1)、v_scan_launch_expand 0(PASS8/0) |
| 6 | test_target_workspace | **44 tests OK**（含同构根 override/env 用例） |
| 7 | test_third_party_coverage | **5 tests OK / rc=0** |
| 8 | test_extrinsics_repo | **9 tests OK**（阳性对照改合成边，未削弱） |
| 9 | 死引用扫描 | 9 条旧式命中全部为允许面（见 `dead_refs.txt`） |
| 10 | .workbuddy 记忆 | 已追加本节读数（见该文件 2026-12-14 末段） |

### 4.1 v_scan_o1（环境敏感项，已隔离复跑）

- 该件自带 `master 自启 11313 + 断言 11311/11312 零监听`。本机 11311/11312 被既有服务占用，
  默认网络下必红；改 `--network none + ROS_HOSTNAME=localhost/ROS_IP=127.0.0.1` 后 live 与
  5 个注入用例全过（run6：**PASS=37 FAIL=0**）。
- 静态段期望值原为 2026-11-12 前上游档；`70_scan.launch` 自 P4 起壳侧覆盖
  `time_forward=0.4/kp_pos=1.2/max_vx=$(arg ctrl_max_vx)=0.3/max_vy=0.2`（基线 HEAD dump 同值，
  `o1_baseline_dump.txt`）。本批把 B-1/B-5 期望对齐现任覆盖档、`C-7 文件数=49` 改为与 v_fd_h
  同口径的登记一致性检查（仍在逐值断言，强度不降）；登记见 `note/04` 同段。

## 5. 边界

- 未改组件 id、算法参数/launch 语义、m2 端口表、`super_lio_adapter`；`note/` 历史台账不改（仅本批新件）。
- 迁移期上游字节零改动（pin 全等）；之后允许改，痕迹走仓外 git diff＋`pin --report`。
