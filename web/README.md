# 项目介绍网页（纯文档面）

> 2026-12-30 更新。导航只使用 SCAN 局部规划。早期四组合实验记录保留为历史数据。

> 2026-12-24：按用户确认从官网移除「验收报告」「文档」导航入口与 `#docs` 文档索引版块，删除 `web/reports.json`，并移除 `build.py` 的报告校验/生成与 `serve.py` 的 `/web/reports/` 即时路由（旧链接返回 404）；验收材料继续留在仓库 `note/`。
>
> 2026-12-23：官网全版块核对并同步 T-20261223-01～09 进度：新增快照/心跳实时评价（T-01～05）、SCAN 异步 pending 修复（T-06）、
> Console 自由建图仅手动遥控 + 固定自动建图 + 后端安全 mux 遥控（T-07）、固定/自由任务停止接口与按钮（T-08）、
> local_native 首次 live pending 暂存重验/就绪门/fail-fast（T-09），并更新 Console 场景/世界清理边界与 R4-05 本地出口状态。
> 页面仅同步 x86 仿真与本地受控进度；formal、真机、ARM、M20 与 R5-01 出口判定保持 NOT_RUN/未达，不发布公网。
>
> 2026-12-22：FAR / SCAN-BT / P4 HDL suite 及其 launch/脚本已退役清理（`b7150bac` + `06ad7450`）；
> Console 场景目录当前仅保留 `two_floor`（support/pct × local_native/scan_planner）与 `p4_hdl`（support-only）；
> `mode_sim_bt.launch` 已固定 support，不再接受 `global_backend` 参数。
>
> 2026-11-13 拆分：官网只留文档与静态展示；3D 任务台迁至 `subprojects/console/console/ui/`，由宿主
> agent 在 `:8780` 独立提供（见 [`subprojects/console/console/README.md`](../subprojects/console/console/README.md)）。
> 静态服务改为文档白名单：`web/`、`docker/`、`tooling/`、根 `README.md`、`ws/src/**/*.md`、`subprojects/simulation/ws/src/**/*.md`（2026-11-23 补：仿真 11-14 分仓后其文档面不在 `ws/src` 下）；
> `note/`、源码、任务台数据一律 404。页面内指向 `../note/` 的深链已删。
>
> 2026-11-10：页面源码与静态展示图入库；`assets/data/` 是生成物，仍由生成器产出并忽略。
> 05 MuJoCo 子页新增「Lite3 AI 策略交互演示」卡（12 个厂商 ONNX、50 m 楼梯/坡面、键盘控制、
> CSV 参考回放）；09「3D 仿真测试盘面」由 `scripts/ops/collect_3d_runs.py` 生成
> `assets/data/3d_runs.json`，按类型/批次/结果筛选并链接证据，SLAM/2D MBF 分行不混算。

[`index.html`](index.html) 是无构建步骤的静态项目介绍页，使用本目录 `assets/` 的图片/GIF/SVG。顶部导航以 hash 切换 `main .page`，可直接分享 `/web/#status`、`/web/#nav3d` 等地址。页面只展示资料，不连接 ROS 或控制机器人。

多层 Gazebo 交互式 3D 导航测试流程位于 `index.html` 的 `#two-floor-interactive`（从 `#sim` 的交互导航标签进入）。当前页面按 v9.1/2026-12-23 口径展示离线自检、唯一窗口登记、原预检、RViz Publish Point、停止退净与结果判读；two_floor_nav 现为单级 0.11 m/上层 1.1 m 几何，当前用例为 upstairs/downstairs/upper_detour（blocked 已清退）；T-04 给出 x86 仿真 scoped 8/8 到达实验，T-09 后 upstairs 到达 26.791 s、upper_detour 以既有安全几何 E_LOCAL_NO_ROUTE fail-fast；旧 0.16 m 几何的 4/4 仅作为历史口径；命令真源以仓内场景 README 为准。

## 宿主 MuJoCo AI 策略演示

[`assets/demo/start_robot_mujoco_demo.sh`](assets/demo/start_robot_mujoco_demo.sh) 是宿主侧启动器：不依赖 Docker/ROS，资产默认在仓外 `~/.cache/lite3-policy-staging-20261109`，venv 默认 `~/.cache/mujoco-demo-venv`，可用 `LITE3_DEMO_ROOT`、`LITE3_DEMO_PY`、`LITE3_DEMO_DISPLAY` 覆盖。入口在 05 MuJoCo 子页「Lite3 AI 策略交互演示」卡；用法、依赖与能力边界见 [`assets/demo/README.md`](assets/demo/README.md)。它不是 Gazebo 官方运行面，也不替代 formal 判据或真机。

`web/index.html` 的历史版本文案是历史展示，已退出施工指挥。196 上的 `ros1-slam-web` 将工作树只读挂载至 `/srv`，编辑展示页会立即影响运行中的站点。网站发布范围及白名单按专项 11、OPN-08 在 R4-05 裁决。仓内工程入口于 2026-11-30 切换：当前结构见[项目架构](../note/架构/项目架构与目录.md)，验收与版本边界见[进度入口](../note/进度/README.md)，原包索引和技术债承接见[23 号 v9.1 任务索引](../note/计划书v9.1/23_v9.1任务队列.md)，工程规则见[工程标准](../note/架构/工程标准.md)（以上 `../note/` 链接仅供仓内阅读，官网不服务 `note/`）。各主板块和仿真子页均标注更新日期；带“历史”的数字不扩 scope，也不把 R1126、R1127 四窗或 two_floor_nav 演示结果视为 formal、四足物理或真机验收。

## 2026-11-23 治理（官网路径与文档面）

2026-11-14 仿真分仓、2026-11-21 拆算法层之后，本页有 10 处命令与 1 处文档链接仍指向已不存在的旧仿真目录与旧平台局部规划路径。本轮修正：

| 项 | 旧 | 新 |
| --- | --- | --- |
| 仿真命令与路径（9 处相对 + 1 处绝对） | `ws/src/95_simulation/...` | `subprojects/simulation/ws/src/...`（容器内 `/opt/ros1-slam/subprojects/simulation/ws/src/...`） |
| 局部规划文档卡 | 旧平台局部规划路径 | 旧算法局部规划路径 |
| 分层卡片 | `... 70 编排 · 90 平台 · 95 仿真` | `... 70 编排 · 80 算法 · 90 平台；仿真在 subprojects/simulation` |
| 静态服务白名单 | 只放行 `ws/src/**/*.md` | 增放 `subprojects/simulation/ws/src/**/*.md`（仍只放 `.md`，源码与数据仍 404） |

验证：`web/serve.py` 起服务后 `/web/`、两处新文档路径 200，`/note/*` 与 `.cpp` 源码 404。
页面数字、快照与 digest 未改；本轮只改路径与入口，不重算任何结论。

## 3D 测试盘面

`index.html` 的 09「历史 3D 仿真测试盘面」读取 [`assets/data/3d_runs.json`](assets/data/3d_runs.json)。它是 2026-11-23 生成的历史证据账本，不是当前 v9.1/T-04 结果；该文件由仓库根目录执行以下命令生成（只读证据，不跑 Gazebo）：

```bash
python3 scripts/ops/collect_3d_runs.py
```

数据源：R1127 `two_floor` 四窗与历史窗口、EVT-PREVIEW 预演、R1122/R1125/R1126 纯 SLAM 演示线、R980/R981/R866 的 2D MBF driver.json。缺项在页面显示“—”，不做推算；账本内 4/4 仅统计历史 two_floor 四窗（旧 0.16 m 几何），历史失败、SLAM 和 2D MBF 均分行列出、不并入当前 3D 导航口径。

## 3D 任务台（已迁出）

任务台页面与静态资源在 `subprojects/console/console/ui/`，由宿主 agent 在 `:8780` 提供；启动、栈白名单、
远程锁定、地图/世界数据生成与验证命令见 [`subprojects/console/console/README.md`](../subprojects/console/console/README.md)。
本服务不提供任务台，`/web/console.html` 返回 404。

## 本机浏览

在仓库根执行：

```bash
python3 web/serve.py
# 浏览器：http://127.0.0.1:8000/web/
```

[`serve.py`](serve.py) 将服务根设为仓库根，但只放行文档面：`web/`、`docker/`、`tooling/`、根 `README.md`、`ws/src/**/*.md`、`subprojects/simulation/ws/src/**/*.md`；其余路径（`note/`、源码、数据、任务台）返回 404。文本响应补 UTF-8 与 `Cache-Control: no-cache`，`/` 和 `/index.html` 跳转到 `/web/`。`--port` 改端口；`--bind` 默认 `127.0.0.1`，需要局域网访问时显式选择：

```bash
python3 web/serve.py --port 8080 --bind 0.0.0.0
```

直接打开 `index.html` 可看页面和本地资源；跨目录文件链接是否可用取决于浏览器策略，不能保证。

## Docker 发布

[`publish.sh`](publish.sh) 将仓库只读挂到 `/srv`，使用现成镜像中的 Python 运行相同服务：

```bash
bash web/publish.sh 8080
# 浏览器：http://<本机IP>:8080/
```

省略参数时宿主端口为 `80`；可用 `NAME`、`IMAGE` 环境变量覆盖默认容器名 `ros1-slam-web` 和镜像 `ros1-slam:noetic-sim`。脚本会先删除同名容器再新建，执行前确认它是本次可替换的站点容器。它不构建镜像，也不配置防火墙；图片和页面修改后刷新即可生效。

```bash
docker logs -f ros1-slam-web
docker stop ros1-slam-web
docker rm ros1-slam-web
```

站点由 `ros1-slam-web` 容器只读挂仓提供（宿主 80 → 容器 8000），页面改动刷新即生效。`web/` 是 Git 跟踪的文档面（生成物 `assets/data/` 忽略）；任务台不在本服务，见 [`subprojects/console/console/README.md`](../subprojects/console/console/README.md)。

## 维护

**改 `serve.py` 必须重启站点**：容器内进程加载的是启动时的代码，bind mount 只让「页面与静态资源」即时生效；白名单/路由类改动要 `bash web/publish.sh <端口>` 重建容器（或 `docker restart ros1-slam-web`）才生效。

状态更新须同时核对 `note/` 原始记录与 `calibration/calibration.py` 输出；只有在具备相应环境并实际复核后，才更新页面数字、快照日期和 digest。说明文档日期更新不代表网页内容已重新校准。操作命令集中维护在 [Docker 指南](../docker/README.md)；新增图片保持本地资源，不引入追踪脚本。

## 静态服务边界（2026-12-07 加固）

`serve.py` 在原有文档白名单之外，对每个请求先做路径规约再判定：

- `..`、点段、绝对路径与百分号编码穿越一律 404（`/web/../note/...`、`%2e%2e` 等）；
- 路径链上任一符号链接（含指向仓内的链接）拒绝服务，防止链接逃逸白名单；
- 目录仅当含 `index.html` 时提供，否则 404，不列目录；
- `note/`、源码、`.git` 等内容保持 404。

回归：`python3 web/tests/test_serve.py`（7 项：正控、note/源码 404、7 条穿越、`/web/reports/` 移除 404、目录/文件符号链接逃逸、目录列表关闭、HEAD 与 GET 同判）。

## 离线静态构建（2026-12-07）

`build.py` 只依赖 Python 标准库，按 `release_whitelist.json` 收集文档面，产出带 sha256 的 `manifest.json`，并以 `<out>.prev` 保留上一版供回滚；坏输入（越界模式、符号链接、缺必需项、hash 不符）不触碰既有产物。

```bash
python3 web/build.py                 # 构建到 web/dist（生成物，不入库）
python3 web/build.py --verify web/dist
python3 web/serve.py --root web/dist # 只服务构建产物，/note/ 与源码仍 404
```

- 白名单当前覆盖：站点页与 `web/assets/`、根 README、`docs/**/*.md`、`docker/`、`tooling/`、`ws/src/**/*.md`、`subprojects/simulation/ws/src/**/*.md`；`*.py`、测试、`.env`/密钥类与 `.git` 拒绝。
- 白名单与发布环境属 OPN-08；2026-12-07 已签发（A+B+C+D，限本地交付），不对外公网发布。
- 回归：`python3 web/tests/test_build.py`（确定性、manifest 校验、缺必需项保旧、篡改检出、符号链接拒绝、deny 跳过、配置越界拒绝、`--root dist` 离线服务、reports/#docs 移除守卫等；当前 13 项含 12-23 同步守卫，`test_design_gate_failure_blocks` 受既有设计基线正文漂移影响为基线红）。

## 发布门禁（2026-12-07；验收报告页已于 2026-12-24 移除）

- `build.py` 默认先跑 `scripts/ops/verify_design_baseline.py`，设计基线漂移即拒绝构建（`--no-design-check` 仅供离线调试）。
- 2026-12-24 按用户确认：移除官网导航「验收报告」「文档」入口与 `#docs` 版块；删除 `web/reports.json`，移除 `build.py` 报告数据校验/生成与 `serve.py` 的 `/web/reports/` 路由（`/web/reports/` 等旧路径返回 404）；验收材料继续留在仓库 `note/`。
- 回归：`python3 web/tests/test_build.py`（当前 13 项，含 reports/#docs 移除守卫与设计门禁失败）；`python3 web/tests/test_serve.py`（7 项，含 `/web/reports/` 404）。

## 可访问性门禁（2026-12-07）

`build.py` 在构建期对 `web/index.html` 执行静态可访问性校验：`html[lang]`、恰一 `<h1>`、`img[alt]`、`nav[aria-label]`、链接须有文本/`aria-label` 或内部图片 `alt`。任一项不满足即拒绝构建。回归见 `web/tests/test_build.py` 的 `A11yTests`（正控 + 负控）。
