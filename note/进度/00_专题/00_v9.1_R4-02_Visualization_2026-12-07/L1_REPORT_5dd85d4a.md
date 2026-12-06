# L1 独立复核报告 · R4-02F（T-20261207-11）

- 被审 SHA：`5dd85d4a821c94c3adcfaef3ef316805cc85ed2a`（HEAD 实测一致）
- 复核环境：容器 `r4c-run`，仓库 `/opt/ros1-slam`，只读复核（仅新增本报告）
- 复核人：独立 L1（未参与本切片实现）
- 结论：**PASS**（4/4 检查项通过；边界项如实登记、不判负）

## C1 提交面检查 — PASS

`git show --stat 5dd85d4a`：19 文件、+522/−18，与声明一致。路径全部落在任务卡白名单内：
`subprojects/visualization/{replay,connections,tests}` 与
`note/进度/00_专题/00_v9.1_R4-02_Visualization_2026-12-07/`（README、VIS_T_MATRIX、evidence_f/*）。

## C2 代码检查 — PASS

- `replay_jsonl.py`：遇 `/v8/local/cancel_ack` 时向 `/v8/3d/global/path` 发布空 `Path()`（frame `map`），
  并向控制通道广播 `String{"op":"identity_clear","reason":"cancel_ack"}`；summary 新增 `identity_clears`。
- `tf_inject.py`：新增 `--mode {dup_parent,loop}`；loop 模式发布 `parent->child`（x=9.0）与
  `child->parent`（x=0.0）双向边，构成 2-环。
- `tf_tree_check.py`：环路检测由单父链 walk 改为全图三色 DFS（`_dfs` 遍历所有未着色 child，灰边回判），
  对所有 `parents` 入口覆盖，结果 `sorted(set(...))` 去重。

## C3 全新实跑 — PASS（RC=0，ok=true）

单脚本：`source noetic; rm -rf /tmp/l1_f; timeout 220 python3 subprojects/visualization/tests/tf_identity_check.py --input <R4-01C cancel_r1 raw.jsonl.gz> --out /tmp/l1_f`，本机读数：

- `cancel_clear`: pass=true, ack_seen=true, clear_delay_s=**0.0**，paths=`[2,2,2,2,0,2,2,2,2]`（n=0 出现，位于 ACK 后 1.5 s 窗内）
- `loop_negative`: verdict=**FAIL**，cycles=`["map_bad"]`，multi_parent={base_link:[map,map_bad]}
- `stale_negative`: verdict=**FAIL**，stale=`[{edge:[map,base_link], age_s:**12.64**}]`（>4 s 阈值）
- 清理：11487/11489/11491/19140/19142 均无监听；无残留 replay/roscore 活动进程（仅历史 defunct 僵尸）；
  `/tmp/l1_f` 已删除。

## C4 证据与 README §11 对读 — PASS

committed `evidence_f/identity_result.json` 与 README §11 完全一致：clear 0.0 s、路径序列
`[2,2,2,0,2,2,...]`、cycles=[map_bad]、stale age 10.5（>4）。本次实跑复现同等读数，仅存在良性时序抖动
（路径序列清屏前多一个 `2` 样本、stale age 12.64 vs 10.5），不改变三场景判定。

## C5 边界登记（不判负）

- robot model 标记：需 Robots 模型资源接入，README §11 已明确列为后续切片；
- 生产图身份切换：环路/超龄负控均在隔离回放域注入，未写生产 TF 图。
两项均在卡片非目标/后续范围内，如实登记。

## 异常与备注

1. 控制消息字段名为 `op=identity_clear`（非字面 `control_status`）；测试按
   `/visualization/replay/cancel_ack` 的 String 负载消费，语义等价，不影响判据。
2. 容器内存在大量历史 `[roscore] <defunct>` 僵尸（今日 17:44–20:10），均无监听端口，非本切片产生，建议后续容器重建时顺带清理。
3. `/tmp/ros1_slam_viz_replay/`（mtime 12-06 19:21）为既有遗留目录，非本次实跑产物。

## 判定

**PASS** — 三态通道记 PASS，证据可复算，作用域无越界。