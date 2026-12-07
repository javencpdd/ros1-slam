# L1 复核 · R5-01 HDL nodelet 安装补装 · e3c5ddd4

- 被审提交：`e3c5ddd421f003b683393f13aef2894e8d35657e`
  （fix(build): 安装后补装 package.xml 声明的 nodelet 插件 XML）。
- 任务卡：`T-20261208-04`；新安装代际
  `ee805c1189edb19224090f6903dbff4b56559b289dbb1c85727a357b5c45a2ed`
  （identity `fb36267d…`）。
- 审验方式：独立 L1 子代理、只读复核；2026-12-08 逐件读原件，并在
  `ros1-slam:noetic-sim-builder` 容器 `r5-builder` 内对代际 `ee805c11…`
  安装树实算 sha256 / `cmp` / `rospack`，另在仓外临时目录用真实 vendored 包
  复跑补装函数；主代理未参与判断。
- 结论：**PASS（11/11，无阻断；6 条非阻断）**

## 清单与证据

1. **变更面与作用域 PASS**：`git show e3c5ddd4 --stat` 共 13 件 ——
   `scripts/build/target_workspace.py`（+45）、`scripts/build/test_target_workspace.py`
   （+22）、`HDL_INSTALL.md`（新 59 行）、`R5-01_RESULT_MATRIX.md`（2±）、
   `evidence_hdl_install/` 9 件、`evidence_hdl_probe/hdl_probe.out`；全部落在
   任务卡白名单（两个 build 脚本 + 本专题目录）。`.ai/TASKS.md`、`HANDOFF.md`、
   `state.json` 未动；复核前后工作树干净。
2. **vendored 源件未改 PASS**：`git diff e3c5ddd4^ e3c5ddd4 --
   navigation/vendored/20_localization/hdl_localization` 输出为空；源件
   `nodelet_plugins.xml` 401 B、sha256
   `d31bcc595d73c9a368e8706ff14a3a96c74f495f4ba5952b9e6cf3db5b8155f3`
   （最近一次触及为 3df45407，本提交未改）。
3. **补装函数实现 PASS**：`backfill_declared_plugin_assets`
   （`scripts/build/target_workspace.py:601-642`）遍历 source view 顶层项——
   容器内实测 src 视图为包级符号链接（`hdl_localization ->
   ../../../../../../navigation/vendored/20_localization/hdl_localization`）；
   解析 `package.xml` 的 `${prefix}/…` nodelet 声明，仅对 `install/share/<name>`
   已存在者复制；非空目标跳过、零字节目标重拷（`copy2`）；写
   `install/backfilled.plugin_assets.txt`。生产调用点 `_build` install 分支
   `:761`，位于 `materialize_external_symlinks` 之后、`install.ready.json`
   落盘之前，`install=True` 即执行。
4. **单测 PASS**：`test_backfill_declared_nodelet_plugin_assets` 用符号链接视图
   安装包，覆盖首次补装、二次调用返回 `[]`（幂等/非空不覆盖）、零字节重拷；
   `python3 scripts/build/test_target_workspace.py` 实跑
   `Ran 43 tests in 0.239s` / `OK`。另以真实 vendored 包在临时目录干跑：
   copied `["share/hdl_localization/nodelet_plugins.xml"]`，401 B，
   sha `d31bcc59…`，manifest 同串，二次调用 `[]`。
5. **新代际安装树 PASS**：容器内
   `/opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/ee805c1189…/` 含
   `identity.json`、`install.ready.json`；其 `identity_sha256` 为
   `fb36267de2f0cce442cfabde38364709a88c7d6d9191609859292e6c99c14b36`，
   `identity.json` 实算 sha256 相同；`generation.build_key` 为 `ee805c11…`。
   `install/share/hdl_localization/nodelet_plugins.xml` 为常规文件 401 B，
   与源件 `cmp` 为 `CMP_OK`，sha `d31bcc59…`；`backfilled.plugin_assets.txt`
   1 行同 sha/路径；`find install -type l | wc -l` = 0。
6. **构建日志 PASS**：`evidence_hdl_install/build.log` 5544 行，路径均为
   `ee805c11…` 代际，尾部 `rc=0`。过程失败日志均在盘：
   `build_aborted_oldcode.log`（配置中途截断、无 rc 行）、
   `build_aborted_no_guard.log`（`rc=143`）、`build_rglob_miss.log`
   （`rc=0`，其代际 `a1cd8e25…/install/share/hdl_localization` 实测仅
   cmake/msg/package.xml，确缺 XML）、`build_r4c_setuptools_fail.log`
   （`rc=2`，setuptools 45.2.0 拒绝 public 包原文）。
7. **pluginlib 解析 PASS**：`hdl_probe2.out` 第 1–3 行为 rospack 输出
   `hdl_localization …/ee805c11…/install/share/hdl_localization/nodelet_plugins.xml`
   与 `hdl_odom_present=1`，`== nodelet errors ==` 为空，topics 列 `/hdl_odom`；
   复核期在容器 source `install/setup.bash` 后重跑
   `rospack plugins --attrib=plugin nodelet`，同路径、rc=0；安装 XML 为合法
   `<library>` 根（两个 class）。
8. **出流未证如实记录 PASS**：`hdl_probe3.out` 为
   `hdl_odom_message=0 elapsed=180s`，错误为 Gazebo
   `Spawn service failed` 与 `m2_cmd_relay` 因 TF `base_link←rslidar` 不可得
   阻断 IMU；`HDL_INSTALL.md` §3 明写「出流未证」，阻塞归 Gazebo spawn/TF
   前置，未记 PASS。
9. **原问题证据在盘 PASS（有附注）**：`evidence_hdl_probe/hdl_probe.out`
   已提交在盘（36 行、5281 B），读数为 topics 无 `/hdl_odom`、hz 段空、日志
   尾部为常规节点；旧代际 `10644a56…` 与 `a1cd8e25…` 的
   `install/share/hdl_localization` 实测缺 `nodelet_plugins.xml`，根因坐实
   （附注见非阻断 1）。
10. **判定一致 PASS**：`HDL_INSTALL.md` §4「已修复并验证 / 出流未证 /
    不把 nodelet 可加载记作 P4 通过 / 不构成真机许可」与矩阵 P4 行一致
    （`P4 HDL 组合 | NOT_RUN`，阻塞=仿真启动链，退出=spawn＋IMU/TF 就绪后
    复跑探针并起 P4 四工况）；矩阵证据根新增 `evidence_hdl_install/`、
    `evidence_hdl_probe/`。无虚假 P4 通过、无真机许可。
11. **退净与未改判据 PASS**：`teardown.txt` 为 `residual_procs=0`、计数 0、
    `listeners=0`、`read_at=2026-12-08T02:44:45+08:00`；复核期容器
    11311/11313/11345 无监听。提交未改判据/阈值/判定代码
    （`target_workspace.py` 纯新增 45 行、测试纯新增 22 行），未提交生成件
    （无 build/install 产物、无 `.pyc`），无手改生成物。

## 非阻断

- `HDL_INSTALL.md` 第 4–6 行称 `hdl_probe.out` 报
  `nodelet_plugins.xml has no Root Element` 与
  `Failed to load nodelet [hdl_localization/...]`；盘上该文件无这两串
  （全文仅 topics 缺 `/hdl_odom`、hz 空）。缺 XML 根因已由旧代际实物独立
  坐实，不影响判定；建议补存原始报错控制台或订正引用措辞。
- 新代际 `install.ready.json`、`identity.json` 与
  `backfilled.plugin_assets.txt` 实物只在构建容器内，未抄入
  `evidence_hdl_install/`（文档仅有读数）；容器回收后无法复算，建议抄录。
- `hdl_probe2/3` 由 ad-hoc 探针脚本产出，脚本未入仓/未登记命令（note 禁代码
  符合规则，但复现入口缺失；仓内 `hdl_runtime_probe.py` 与两探针格式不同）；
  建议登记探针命令或脚本 git 引用。
- `hdl_probe.out` 尾部在 39 s 处行中截断（5281 B），属原始捕获截断；建议
  注明，以免误读为完整日志。
- 补装函数未对 destination 做 `within(prefix)`/`..` 校验
  （`materialize_external_symlinks` 有同类防护）；当前仅 hdl_localization
  一条声明且 manifest 由项目方差控，风险低；建议后续加防护。
- 矩阵表头仍以 `10644a56…`（identity `e7662526…`）为安装代际，新代际
  `ee805c11…/fb36267d…` 仅在 `HDL_INSTALL.md` 与 P4 行引用；建议在矩阵
  代际行补记，便于追溯。

**L1 判定：PASS。**