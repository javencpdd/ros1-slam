# L1 独立复核报告（第二轮）· T-20261220-05 清理旧安装代际与中性化活跃环境变量

- 复核日期：2026-12-20
- 复核单元：`l1-independent-subagent-a1180e13`
- 复核会话：`l1-review-round2-a1180e13`
- 复核员：独立只读 L1 复核子代理（未参与施工；未修改源码/配置/历史证据，仅新增本报告）
- 被审提交：全 SHA `a1180e13de83bf8841a4b2ee2dc4e6328fe25d58`（`fix(T-20261220-05): 按 L1 低项订正证据说明并归档首轮复核报告`）
- 父提交：`54372fa63cf4da57a2e65601aa1d5b847847b072`（首轮被审 `feat(T-20261220-05)` 提交）
- 首轮报告：`note/进度/00_专题/00_v9.1_INSTALL_GEN_ENV_CLEANUP_2026-12-20/L1_独立复核报告.md`（被审 `54372fa6`，PASS，blocker 0 / medium 0 / low 3 + 不可回溯基线 O-01）
- 证据 README：`note/进度/00_专题/00_v9.1_INSTALL_GEN_ENV_CLEANUP_2026-12-20/README.md`
- 被审范围：`git show --stat a1180e13de83`、`git diff 54372fa6..a1180e13`（2 文件，+109 / −3：新增首轮报告 106 行，README 改 3 行）；README 三处订正（L-01/L-02/L-03）对应事实的独立复验；工作树与远端状态核对
- 结论：**PASS**（blocker 0 / medium 0 / low 0 / info 2；首轮 3 个 low 全部闭合）

---

## 1. 检查表（逐项独立读数）

| 检查项 | 独立读数 | 结论 |
| --- | --- | --- |
| 被审提交与父提交绑定 | `git rev-list --parents -n 1 a1180e13de83` = `a1180e13de83bf8841a4b2ee2dc4e6328fe25d58 54372fa63cf4da57a2e65601aa1d5b847847b072`；`HEAD` == `a1180e13de83bf8841a4b2ee2dc4e6328fe25d58`（SAME） | PASS |
| 改动面与越界检查 | `git diff --numstat 54372fa6..a1180e13`：`L1_独立复核报告.md` A +106/−0、`README.md` M +3/−3；无代码/脚本/配置/`.ai`/`data`/`archive`/历史证据改动；两路径均在任务卡 `.ai/tasks/T-20261220-05.md` 白名单 `note/进度/00_专题` 内；`git diff --check` rc=0 | PASS |
| 工作树洁净 | 复核开始时 `git status --porcelain=v1 -uall` 输出为空（仅本报告落盘后新增一项） | PASS |
| 未 push 核对 | `origin/main` = `fd104a07e54861b64bb6796550530a2906b74205`（`docs(T-20261220-04)`）；`git merge-base --is-ancestor HEAD origin/main` rc=1；`git branch -r --contains a1180e13` 为空 → 本地 `main` 领先 2 提交（`54372fa6`、`a1180e13`），**未 push** | PASS |
| 首轮报告原样归档 | `git show --stat a1180e13` 显示 `L1_独立复核报告.md` 为新增文件（106 行，blob `229bdb81ea72d2c4968684f7e076179e16f02922`）；`git hash-object` 与 HEAD 树对象一致；全仓仅此一份（`grep -rl "general-purpose-subagent-独立L1-T05"` 命中 1 处）；内容自洽：被审 `54372fa6`、结论 PASS（low 3：L-01/L-02/L-03 + O-01），与本卡背景一致；与 README 同目录 | PASS |
| L-01 容器状态订正 | `docker ps`：5 容器均 `Up`（`sim-viz` 37h、`dev` 2d、`sim` 2d、`rosbridge` 2d (healthy)、`roscore` 2d (healthy)）；`docker inspect`：`rosbridge`/`roscore` `Healthcheck=yes` 且 `Health=healthy`，`sim-viz`/`dev`/`sim` `Healthcheck=no`、`Health=none`；与 README 第 13 行「5 个容器均为 Up（其中带 healthcheck 的 `ros1-slam-roscore`、`ros1-slam-rosbridge` 为 healthy，其余 3 个无 healthcheck）」逐字一致；`docker exec ros1-slam-{sim-viz,dev}` `source "$NAV_INSTALL_PREFIX/setup.bash"` 均 `SOURCE_OK`（前缀 `d76385a55537…/install`） | 闭合 |
| L-02 第三方宏名订正 | `subprojects/simulation/ws/src/local_sensing/include/GL/glew.h:6967` 为 `#define GL_DU8DV8_ATI 0x877A`（同段相邻宏 `GL_DUDV_ATI`/`GL_BUMP_ENVMAP_ATI`）；README 第 50 行已为 `GL_DU8DV8_ATI`，与实物一致；`git grep -n -E '(^|[^A-Za-z0-9_])V8_' -- ':!note/**' ':!data/**' ':!archive/**'` 仅余作用域外 `navigation/platform/nav_platform/framework/README.md:99` 一处文档文字 | 闭合 |
| L-03 Console 单测口径订正 | 目录共 19 个 `test_*.py`：`test_executor_ros.py`（需 rospy，排除）、`test_bt_config.py`（脚本式）、`test_tasks.py`（目录模块）之外恰 16 个 unittest 模块；独立运行该 16 模块 **Ran 106 tests / OK**（10.130s）；`python3 test_bt_config.py` 输出 `ALL PASS`、rc=0；`python3 test_tasks.py` 直接执行 rc=0 且无 unittest 用例（无 `__main__` 自检）；`grep -n "test_tasks" agent.py` 命中 `:50 import test_tasks`、`:385 test_tasks.prepare_dispatch(...)`、`:1563 test_tasks.catalog()`，确认其为被 `agent.py` 导入的固定任务/场景目录模块；`python3 -m unittest test_console_tasks_api` **Ran 9 tests / OK** 覆盖该目录逻辑；与 README 第 51 行表述逐项一致 | 闭合 |
| README 订正外其余文本 | `git diff 54372fa6..a1180e13 -- README.md` 仅第 13、50、51 行 3 处替换，均与上述 L-01/L-02/L-03 一一对应，无夹带修改；README 其余主张未变动（首轮已核，本轮不重复全量复测） | PASS |

## 2. 首轮 3 个 low 闭合情况

- **L-01（容器健康措辞）— 闭合**：README 第 13 行改为「5 个容器均为 Up（其中带 healthcheck 的 `ros1-slam-roscore`、`ros1-slam-rosbridge` 为 healthy，其余 3 个无 healthcheck）」，与 `docker ps`/`docker inspect` 实测完全一致。
- **L-02（宏名笔误）— 闭合**：README 第 50 行改为 `GL_DU8DV8_ATI`，与 `glew.h:6967` 实际宏名一致；「第三方宏非环境变量」判断不变。
- **L-03（测试定性）— 闭合**：README 第 51 行改为「16 个模块 … 106 tests OK；`test_bt_config.py` 独立运行 `ALL PASS`；`test_tasks.py` 为被 `agent.py` 导入的固定任务/场景目录模块（逻辑由 `test_console_tasks_api.py` 覆盖）」，模块计数（19−1 排除 rospy−1 脚本−1 目录模块=16）、106 tests、`ALL PASS`、`agent.py` 导入关系与 `test_console_tasks_api.py` 9 tests 均独立复现一致。

## 3. 发现项

### 阻断（blocker）

无。

### 中危（medium）

无。

### 低风险（low）

无新增残留低项；首轮 L-01/L-02/L-03 均闭合。

### 提示（info）

- **I-01（口径说明）**：README 第 51 行「16 个模块，排除宿主机无 `rospy` 的 `test_executor_ros.py`」从字面看 19−1=18 个文件，实际 16 指 unittest 模块（另 2 个文件 `test_bt_config.py`、`test_tasks.py` 已在该条内单独说明），语义无歧义、非缺陷。
- **I-02（沿袭首轮非缺陷项）**：首轮 O-01（清理前「106 个代际/约 108 GB」无法从删除后宿主状态回溯复算）仍有效，属既有不可回溯基线声明，不因本轮订正改变，非缺陷；本轮仅确认 README 仍如实保留该表述且现态可验证部分（2 个保留代际、2.5 GB 等）未被本轮改动。

## 4. 复跑命令与关键读数

```bash
cd /home/jack/ysc-code/ros1-slam

# 提交与改动面
git status --porcelain=v1 -uall                       # 空（复核开始前）
git rev-list --parents -n 1 a1180e13de83              # a1180e13... 54372fa6...
git show --stat a1180e13de83                          # 2 files changed, 109 insertions(+), 3 deletions(-)
git diff --numstat 54372fa6..a1180e13                 # +106/0 L1报告; +3/-3 README
git diff --check 54372fa6..a1180e13                   # rc=0
git merge-base --is-ancestor HEAD origin/main; echo $?   # 1（未 push）
git branch -r --contains a1180e13                     # 空
git rev-parse origin/main                             # fd104a07e54861b64bb6796550530a2906b74205
git hash-object note/进度/00_专题/00_v9.1_INSTALL_GEN_ENV_CLEANUP_2026-12-20/L1_独立复核报告.md
# -> 229bdb81ea72d2c4968684f7e076179e16f02922（与 a1180e13 树中 blob 一致）

# L-01 容器
docker ps --format '{{.Names}}\t{{.Status}}'
# ros1-slam-sim-viz  Up 37 hours / ros1-slam-dev Up 2 days / ros1-slam-sim Up 2 days
# ros1-slam-rosbridge Up 2 days (healthy) / ros1-slam-roscore Up 2 days (healthy)
docker inspect --format '{{if .Config.Healthcheck}}yes{{else}}no{{end}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' <c>
# sim-viz/dev/sim -> no none ; rosbridge/roscore -> yes healthy
docker exec ros1-slam-sim-viz bash -lc 'source "$NAV_INSTALL_PREFIX/setup.bash" && echo SOURCE_OK'  # SOURCE_OK
docker exec ros1-slam-dev     bash -lc 'source "$NAV_INSTALL_PREFIX/setup.bash" && echo SOURCE_OK'  # SOURCE_OK

# L-02 宏名与残留
grep -n "GL_.*DV8_ATI" subprojects/simulation/ws/src/local_sensing/include/GL/glew.h
# 6967:#define GL_DU8DV8_ATI 0x877A
git grep -n -E '(^|[^A-Za-z0-9_])V8_' -- ':!note/**' ':!data/**' ':!archive/**'
# 仅 navigation/platform/nav_platform/framework/README.md:99

# L-03 Console 单测
cd subprojects/console/console
ls test_*.py | wc -l                                  # 19
python3 -m unittest test_agent_contract test_bt_tree test_capability test_capability_runner \
  test_console_features_api test_console_tasks_api test_console_ui_features test_deploy_guard \
  test_maps_guard test_r5_api test_route_planner test_runs_api test_scenarios_api test_sim_tools \
  test_tasks_api test_voxel_stream                    # Ran 106 tests in 10.130s / OK
python3 test_bt_config.py; echo rc=$?                 # ALL PASS, rc=0
python3 test_tasks.py; echo rc=$?                     # 无输出, rc=0（非 unittest、无 __main__ 自检）
python3 -m unittest test_console_tasks_api            # Ran 9 tests in 0.339s / OK
grep -n "test_tasks" agent.py                         # 50: import test_tasks; 385 prepare_dispatch; 1563 catalog
```

## 5. 限制披露

- 本轮为第二轮只读复核，聚焦被审提交 `a1180e13de83` 相对父提交 `54372fa6` 的增量（首轮报告归档 + README 3 处订正）及三个 low 项的现态复验；父提交 `54372fa6` 的 50 文件全量代码/历史证据/运行面结论沿用首轮复核（已独立完整验证），本轮仅复跑与三个 low 直接相关的轻量测试与只读命令。
- 未启动 Gazebo/导航/重型仿真，未重构建、未触碰 `/home/ysc` 与 `/data/ros1-slam/ws`，未执行 `git add`/`git commit`/`git push`；全程唯一写入为本报告文件。
- 首轮报告在入仓前作为未跟踪文件生成，Git 中无更早版本可比对；「原样归档」依据为：单份存在、blob 哈希与 HEAD 一致、内容与被审 `54372fa6` 首轮结论（L-01/L-02/L-03/O-01）逐项吻合、且施工者订正内容与首轮建议一一对应。
- 清理前「106 个代际/约 108 GB」仍不可回溯（O-01/I-02），本轮未重新评估。
