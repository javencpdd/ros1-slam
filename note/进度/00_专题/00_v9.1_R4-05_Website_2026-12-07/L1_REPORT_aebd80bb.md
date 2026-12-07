# L1 独立复核报告 · R4-05C（aebd80bb）

- 任务：T-20261207-30（R4-05 Website / C）
- 复核对象：`4f350cae`（feature）+ `aebd80bb`（路径修复），证据 `cb29d5d5`
- 复核方式：只读独立复核（代码通读 + 全新复跑 + 独立负面夹具 + 实机离线服务）
- 结论：**PASS**

## 1. 作用域

- `4f350cae`：web/README.md、web/build.py、web/index.html、web/reports.json、web/tests/test_build.py（+253/−1）；`aebd80bb`：仅 web/build.py + 测试路径修正（4 行）。全部落在卡片 web/** 内；证据提交仅新增 `note/.../evidence_c/**` 6 个文件。
- 观察（非阻断）：`evidence_c/shots/` 为未跟踪目录，未纳入证据提交（截图类，建议登记或清理）。

## 2. 代码审查（web/build.py 262 行）

- `load_reports`：校验 schema=1、10 个必填字段、id 唯一、scope/status 白名单（PASS/FAIL/LOCAL_EXIT/IN_PROGRESS × formal/local）、commit 长度≥7、`l1_ref` 文件存在且正文含 commit（提交绑定）、formal PASS 且含 checks 时分母 passed==checks、local 必须非空 not_run。
- `render_reports`：全部插值经 `html.escape`，无时间戳等易变字段 → 确定性。
- `design_check`：以仓库为 cwd 运行 `scripts/ops/verify_design_baseline.py`，非零即 `SystemExit` 拒绝构建；脚本缺失时返回 `skipped`（fail-open，见观察）。
- `build`：生成页写入 `web/reports/index.html`（manifest 同路径），manifest files 按 path 排序，原子切换前自校验；`--verify` 检测缺文件/多余文件/hash 不符。

## 3. 全新复跑（本机，2026-12-07）

- `python3 web/tests/test_build.py`：**12/12 OK**（3.262s）。
- `env -i` 洁净环境 `build.py --out /tmp/l1_c`：count=**112**，source_dirty=**false**，source_commit=cb29d5d5，whitelist_sha256=e07c4d2c…（与 evidence_c/build.out 一致）。
- 连跑两次：manifest sha256 均为 `63fb5a29d5576570520f089d4bddc30dc766bc986dfeaa598c29ef2f7dc64f22` → 确定性成立；证据对 `1dc480dd…` 两次相等（该次在 aebd80bb 构建，故数值不同，方法一致）。
- `--verify /tmp/l1_c`：`ok=true`，count=112，与 evidence_c/verify.out 一致。

## 4. 独立负面对照（临时夹具）

- (a) formal PASS 且 l1_ref 正文无 commit → SystemExit「L1 记录未绑定提交」，out 未创建。
- (b) local LOCAL_EXIT 且 not_run=[] → SystemExit「本地出口缺 NOT_RUN 披露」。
- (c) 伪造根 `scripts/ops/verify_design_baseline.py` exit 3 → `build.design_check()` 抛 SystemExit；真实仓库返回 `ok`。
- 篡改 `--verify`：改字节 rc=1「hash/size 不符」；加未登记文件 rc=1「未登记文件」。

## 5. 离线实机服务（/tmp/l1_c，端口 8913）

- `/web/` 200；`/web/reports/` 200 且页内 `NOT_RUN`×**7**（与 reports_notrun_count.out=7 一致）；`/note/` 404；`/manifest.json` 404。
- 结束服务后端口 8913 无监听，连接拒绝。

## 6. 边界与数据集

- 未做任何真实发布；OPN-08 仍待签，仅本地出口。
- 5 个 `l1_ref` 文件全部存在；`d74ad4b3` 在 R4-02 报告正文出现 2 次、`fc97f5bc` 在 R4-03 报告正文 4 次；构建期亦逐条复检提交绑定。reports.json 共 112 条（formal PASS 分母、local NOT_RUN 均受门禁约束）。
- 首页 `web/index.html` 含 `href="reports/"` 入口。

## 观察（非阻断，建议后续）

1. `design_check` 在核验脚本缺失时 fail-open（`skipped`），建议改为 fail-closed；`--no-design-check` 为调试旁路（帮助文本已注明正式构建不得使用，且未出现在证据命令行中）。
2. `evidence_c/shots/` 未跟踪目录游离于证据提交之外。

## 复核提交（完整 SHA）

- 4f350cae90c1f771cca4aa4fc68c12ade4cb1d32（feat）
- aebd80bb6978ae905a78dea23c05d5a606140cc3（fix，复核主提交）
- cb29d5d5f4ee727396f2cc3d4de054e2702a0baf（docs/证据）