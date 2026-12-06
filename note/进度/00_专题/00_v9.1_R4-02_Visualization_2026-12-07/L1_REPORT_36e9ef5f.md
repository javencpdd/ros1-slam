# L1 独立复核报告 · R4-02 切片 H

- 被审 SHA：36e9ef5ffe93db01315c49cf8517efde7b8d1f2d（"feat(R4-02H): 协议负控与布局完整性自检（VIS-T01/T08）"，2026-12-07）
- 任务卡：T-20261207-13；执行环境：容器 r4c-run，仓库 /opt/ros1-slam
- 复核方式：只读（代码阅读 + 容器内实跑）；报告外未落任何改动

## 1. 提交范围

`git show --stat 36e9ef5f`：14 文件，+321/−3。

- 新增工具 2：`subprojects/visualization/tests/layout_check.py`（91 行）、`subprojects/visualization/connections/ws_protocol_negative.py`（116 行）
- 文档：专题 README §13（15 行）、`VIS_T_MATRIX.md`（6 行改动）
- 证据 `evidence_h/` ×9：doctor_offline、layout_positive_replay、layout_positive_sim、layout_negative_extra_key、layout_negative_gt_visible、layout_negative_bad_panel、protocol_negative、gateway_h.log、replay_start
- 另含前序切片 G 的 L1_REPORT_5a9a0f3b.md 一并提交

判定：全部落在任务卡作用域内，无越界。

## 2. 工具实现核对

`layout_check.py`：
- 顶层键精确等值 `{configById, globalVariables, userNodes, playbackConfig, layout}`（集合不等即判负，多键/缺键都会报）；
- 面板前缀白名单 `3D! / RawMessages! / Plot! / Image! / Table! / Publish!`，`configById` 每项须为 dict；
- `layout` 须为 JSON 字符串；递归 walk 校验 `first/second/reference` 引用的面板必须存在于 `configById`；
- 名册绑定：仅收集 `3D!` 的 `topics` 键与 `RawMessages!` 的 `topicName`，须在 `--roster` 中（豁免 `/tf`、`/tf_static`、`/visualization/replay/*`）；
- GT 隐藏规则：`--replay` 时任一 `3D!` 面板 `/sim/odom_gt.visible=true` 即判负。

`ws_protocol_negative.py`：
- 同连接依次发非 JSON、`subscribe_all`、Foxglove 风格 `hello`，按 `op=status/level=error` 文本分类计入 REFUSED，再以 `call_service /rosapi/topics` 验证网关存活（`gateway_alive=True`）；
- 关闭端口检查：子进程 `--closed-only`，TCP 连接失败即 `fast_fail=True`，子进程 RC=0 才计入；
- 主进程 VERDICT + 子进程 fast_fail 同时成立才 OVERALL PASS；任一 MISSING 判 FAIL。

## 3. 实跑读数（本轮新鲜执行）

| 项 | 读数 | 判定 |
|---|---|---|
| (a) `env -u ROS_MASTER_URI visualization.py doctor` | 9 项全 PASS，`ROS_MASTER_URI <unset>`，`production graphs started no`，VERDICT PASS，RC=0 | PASS |
| (b) 回放布局 ×3（`--replay`，名册 evidence_replay/topics.txt，29 行） | 三份 `ok=true`，problems 全空，RC=0 | PASS |
| (b) sim 布局 ×3（名册 evidence_joint/topics_before_attach.txt，121 行；文件在 docker/foxglove/） | 三份 `ok=true`，RC=0 | PASS |
| (c) 负样本 extra_key（/tmp 现造） | `ok=false`，报顶层键集合不等，RC=1 | 判负成立 |
| (c) 负样本 gt_visible（3D! topics 置 /sim/odom_gt visible=true，`--replay`） | `ok=false`，"GT must default hidden in replay layout"，RC=1 | 判负成立 |
| (c) 负样本 bad_panel（改键为 Unknown!x） | `ok=false`，未知前缀 + 树引用缺失双报（预期内：键被改名），RC=1 | 判负成立 |
| (d) replay(rate=3, master 11499) + gateway 19148，`ws_protocol_negative.py ws://127.0.0.1:19148 --closed-port 19199` | non_json/unknown_op/foxglove_hello 均 REFUSED，gateway_alive True，VERDICT PASS；closed_port_fast_fail True；OVERALL PASS，RC=0；gateway.log 三条 refused total=1/2/3 与读数一致 | PASS |
| (d) detach 与清理 | `DETACH stopped=['roscore','gateway'] remaining=[]`；端口 11499/19148 已释放，session 文件消失，无残留 replay/gateway 进程；/tmp 负样本与日志已删除 | PASS |

（说明：回放输入使用仓库内最小合格 jsonl，隔离域端口与证据中 11497/19146 不同，属端口变量，不影响语义。）

## 4. 证据与文档交叉核对

committed `evidence_h/` 9 件与本轮实跑逐项吻合（doctor 9 行、布局正样本 3+3、3 个负样本 RC=1、协议 5 行读数）；专题 README §13 表格六行读数与 evidence_h 一致，无夸大表述。专题 README §13 明确声明：布局校验不替代真实 Foxglove 浏览器导入导出（T03 仍受限），协议负控在隔离回放域执行。

## 5. 边界（记录性）

真实 Foxglove 浏览器导入导出仍为作用域外，已在 VIS_T_MATRIX / README §13 记录为 T03 受限项，与本切片声明一致。仅记录，不构成缺陷。

## 6. 结论

**PASS**。提交范围、两个新工具的实现语义、正/负样本与协议端到端负控读数、证据与文档一致性均通过；未发现需阻断的异常。建议以 36e9ef5f 收口切片 H（VIS-T01/T08）。