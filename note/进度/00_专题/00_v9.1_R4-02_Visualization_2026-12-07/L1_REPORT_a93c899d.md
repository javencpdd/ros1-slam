# L1 独立复核报告 · `a93c899d` · T-20261207-06（R4-02A）

- 复核人：qoder（独立 L1 会话，只读；唯一写入本报告）
- 复核时间：2026-12-07（CST）
- 复核对象：`a93c899d6d3e23f0fb8c65c35f2e36e02f00ba92`（author jack，2026-12-07 03:22:20 +0800）
- 环境：容器 `r4c-run`（仓库挂载 `/opt/ros1-slam`），ROS Noetic
- 基线注意：复核时工作树 HEAD 已至 `87a2b0b8`（"docs(R4-02A): detach 退净证据注解"）。`git diff --stat a93c899d HEAD` 仅 `note/...R4-02.../README.md` +2 行，无代码路径变化；所有代码/证据读数均按 `a93c899d` 内容核对（工作树无未提交改动命中代码路径）。

## 结论总览

| # | 检查项 | 判定 |
|---|---|---|
| 1 | 提交范围（25 文件，全部在卡作用域内） | **PASS** |
| 2 | 迁移等价（转发器 / 布局 / 探针默认值） | **PASS**（附异常 A1） |
| 3 | 隔离护栏（生产端口拒绝、话题名册镜像） | **PASS** |
| 4 | 独立复跑（隔离回放 + WS 探针 + detach） | **PASS**（附异常 A2） |
| 5 | 单元测试 3/3 | **PASS** |

**总体判定：PASS**（A1/A2 均为非阻断异常，见文末）。

## 检查 1 · 提交范围 —— PASS

`git show --stat a93c899d`：25 个文件，均落在任务卡白名单内：

- `docker/viz.sh`、`docker/foxglove/README.md`（2）
- `note/进度/00_专题/00_v9.1_R4-02_Visualization_2026-12-07/`：README + `evidence_replay/` 10 件（11）
- `scripts/ops/gen_foxglove_layouts.py`、`scripts/verify/foxglove_ws_check.py`（2）
- `subprojects/visualization/`：README、connections、launchers（2）、layouts/foxglove（gen_layouts + 3 布局）、replay、tests（10）

无作用域外路径（无 `note/04`、无 `ws/` 生产码改动）。

## 检查 2 · 迁移等价 —— PASS

- `docker/viz.sh`（9 行）为 `set -eo pipefail` + `exec bash subprojects/visualization/launchers/viz.sh "$@"` 的薄转发；新入口保留旧五种模式（`doctor|check`、`gzclient`、`rviz-raw`、`rviz-map`、`rviz-nav`），与 `0f48166a:docker/viz.sh`（167 行）的模式集一致。
- `scripts/ops/gen_foxglove_layouts.py`、`scripts/verify/foxglove_ws_check.py` 均为 `runpy.run_path` 薄转发（argv/`__main__` 语义保留）。
- 布局内容等价：`python3 subprojects/visualization/layouts/foxglove/gen_layouts.py /tmp/l1_layouts` 生成三份 sim 布局；逐面板话题绑定与仓库内 `docker/foxglove/ros1_slam_sim_{loc,nav,task}_layout.json` **逐项一致**（脚本比对输出三行均 `BINDINGS_IDENTICAL`）。未要求字节相同（缩进/路径无关字段不比较）。
- 探针默认值与旧硬编码一致（对照 `0f48166a:scripts/verify/foxglove_ws_check.py`）：
  - `--need-topics` 默认 `/v8/local/pose,/v8/bt/status,/v8/local/status` ＝ 旧硬编码 `need = ['/v8/local/pose', '/v8/bt/status', '/v8/local/status']`；
  - `--tf-chain` 默认 `map:base_link` ＝ 旧硬编码 `lookup_transform('map','base_link')` 与 ws 边集 `base_link→map`；
  - `--min-data` 默认 3 ＝ 旧 `if self.got_data >= 3: finish()`；DATA 打印阈值仍为 ≥1，与旧一致。
- 附注：证据 `layout_sha256.txt` 三行与实际文件 `sha256sum` 逐一相符（fb96cf…、8ed606…、23eacc…）。

### 异常 A1（非阻断，建议后续切片修）
`subprojects/visualization/layouts/foxglove/gen_layouts.py` 的默认输出目录含 3 层 `dirname(__file__)`：新位置下解析为 `subprojects/visualization/docker/foxglove`，而旧脚本（位于 `scripts/ops/`）解析为仓库根 `docker/foxglove`。docstring「默认 docker/foxglove」与 `docker/foxglove/README.md:130` 的无参调用示例因此会写到一个游离目录，而非覆盖 `docker/foxglove/`。布局内容/绑定无差异，提交内 `docker/foxglove/*.json` 未被改写，故不阻断本次验收；建议改为 4 层 dirname 或显式 `$ROS1_SLAM_ROOT/docker/foxglove`。

## 检查 3 · 隔离护栏 —— PASS

- 活路径拒绝（容器内，sourced ROS）：`ROS_MASTER_URI=http://127.0.0.1:11313 timeout 20 python3 subprojects/visualization/replay/replay_jsonl.py --input <cancel_r1 raw.jsonl.gz>` →
  `FAIL: ROS_MASTER_URI 端口 11313 属于生产/开发图，拒绝回放写入`，`EXIT=2`。护栏位于 `rospy.init_node` 之前（读码确认 L181-187 先于 L194），无任何发布动作。
- launcher 侧同域护栏：`visualization.py replay` 对 `FORBIDDEN_PORTS={11311,11312,11313,11345,11537}` 直接 exit 2，且对已占用端口拒绝接管；本次复跑用 11439/19092，未触碰生产端口。
- 话题名册镜像（证据 `evidence_replay/topics.txt`，29 条）：**无** `/cmd_vel`；存在 `/visualization/replay/cmd_vel`（另有 `/visualization/replay/cmd_vel_arb`、`goal`、`local_goal`、`cancel`、`cancel_ack`、`obstacles`、`status`）。命令/目标只出现在镜像前缀下，未绑生产话题名。

## 检查 4 · 独立复跑（以本次实测为准）—— PASS

容器内：`source /opt/ros/noetic/setup.bash`；`VIZ_SESSION_FILE=/tmp/l1_viz/session.json`；启动
`visualization.py replay --input note/.../evidence_c4/cancel_r1/raw.jsonl.gz --rate 6.0 --master-port 11439 --bridge-port 19092 --log-dir /tmp/l1_viz`（LAUNCH_EXIT=0）。

探针（`ROS_MASTER_URI=http://127.0.0.1:11439`，
`foxglove_ws_check.py ws://127.0.0.1:19092 --need-topics /v8/local/pose,/v8/bt/status,/v8/local/status,/v8/3d/global/path --tf-chain map:base_link --timeout 30`）：

```
HANDSHAKE OK
TOPICS n=29 m2_ok=True
DATA OK n=3 topic=/v8/local/pose
TF(local ROS) map:base_link OK
TF(ws client)   map:base_link OK  edges=1
VERDICT PASS
```

`/tmp/l1_viz/replay_summary.json`：`rate 6.0, records_total 13716, published_total 13716, first 4.537, last 27.437, derived_tf map->base_link(display-only)`——记录数与源时间戳首末值与提交内证据（rate 2.0 那轮）完全一致（rate 6 仅为墙钟节流选择，源时间戳未变）。

detach：`stopped=['roscore','replayer','rosbridge']`，`remaining` 同为三项、**DETACH_EXIT=1**；随后核查：11439/19092 端口已关闭，无 roscore/replay_jsonl/rosbridge 存活进程，会话文件已删除（`/tmp/l1_viz` 已清理）。这与提交内 `detach.out` 同一措辞一致。

### 异常 A2（非阻断，环境语义）
detach 的 `remaining` 依赖 `os.kill(pid,0)`；本容器 PID 1 不回收子进程，SIGTERM 后三进程成僵尸（`/proc/<pid>` State: Z，61907/62059/62060 复查均为 zombie），故 `remaining` 恒非空、退出码恒为 1。实际效果（端口关闭、无活进程、会话删除）正确；容器内本就有大量历史僵尸（gzserver/far_planner 等），属既存环境特征。建议 detach 判定将 zombie 视为已退出，或在文档注明该口径。

## 检查 5 · 单元测试 —— PASS

容器内 `python3 subprojects/visualization/tests/test_replay_jsonl.py` →
`OK 3 tests (direct runner, pytest absent)`（TESTS_EXIT=0）。

## 范围声明：VIS-T03（远程客户端渲染）

本卡非目标为「不启用远程/正式观察服务（OPN-06 待裁）」，VIS-T03 不在本切片验收面内，**不作判定**（未验、不判 FAIL）。本次仅验证本地隔离回放域 + 回放布局文件（`ros1_slam_replay*_layout.json`，sha256 与证据相符）。

## 异常汇总

- **A1**（代码/文档小偏差）：gen_layouts 默认输出目录解析到 `subprojects/visualization/docker/foxglove`，与 docstring/README「默认 docker/foxglove」不符；内容等价，建议后续切片修正或文档注明显式传目录。
- **A2**（环境语义）：detach 在非回收 init 下退出码 1、remaining 非空（zombie 假活）；进程实际已退净、端口已关。
- 观察：工作树另有多份历史未跟踪 L1 报告（其他专题），与本次提交无关；HEAD 较 `a93c899d` 仅 note README +2 行。

**总体判定：PASS**（A1/A2 非阻断；两处均已在提交证据/行为中可溯源复算）。
