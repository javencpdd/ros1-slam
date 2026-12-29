# global_pct · 多层断层全局规划

在 x86 任务台选 PCT 或在 Gazebo 用例中指定 `--global pct`，默认运行原生 [PCT_planner](https://github.com/byangw/PCT_planner/tree/35cd73fd82bcd51bc538429294af7646b2a09815)。局部执行由 SCAN 负责。Support 是另一个独立的全局规划器。参见[构建、挂载与测试](../../../../../../tooling/pct_native/README.md)。

## 模块与运行时

| 文件 | 职责 |
|---|---|
| `pct_planner.py` | 校验地图、端点、净空、机身几何和路径，构造跨层连接及 Route，保留 CPU 对照搜索 |
| `pct_node.py` | 绑定任务和地图快照，取消旧请求，同一规划结果发布 Path、路径任务与 Route |
| `pct_native.py` | 通过临时目录交换数据，隔离 CUDA 和 ROS Python，超时或取消时回收子进程 |
| `tooling/pct_native/worker.py` | 部署在外部运行时，将支撑格中心送入上游 CuPy 断层，再调用 C++ A* 和同层 GPMP |
| `tooling/pct_native/support.patch` | 适配上游的支撑面索引、合法换层边、斜向拐角与搜索预算 |

ROS 节点的 `~engine` 默认取 `NAV_PCT_ENGINE`，未配置时为 `native`。Gazebo 执行前预规划使用相同默认值。原生引擎在缺少挂载或 CUDA 不可用时返回 `E_PLAN_NATIVE_UNAVAILABLE` 或 `E_PLAN_NATIVE`，不自动重试其他引擎。单次外部进程最长 60 秒，任务时限、取消和回放预算独立生效。仅支持 x86 仿真。真机未接入或验证。

纯 Python 接口 `plan(mapping, start, goal, engine=...)` 可显式选 `native` 或 `cpu`。离线库调用未指定时先读环境变量，有 `/opt/pct-native` 挂载时默认原生，否则沿用 CPU 对照实现。需要确定后端的测试必须显式选择。两种实现均保留 `backend=pct`。检查 `tomogram.engine` 和原生的 `device`、`cuda_ms`、`path_source` 区分实际计算路径。

## 地图、路径与停止

- 输入是同一版本的 `support_map` v1/v2/v3，v3 保留 `cells` 掩膜。每个支撑格中心按支撑面高度生成一点。此输入不含未写入地图的原始点云细节。障碍盒在适配层按机身尺寸膨胀。
- 同一 XY 可有多个支撑面。仅在允许的有向连接处换层。拒绝穿越未知角、无支撑段、障碍物或净空不足的路径。传入通行视图时复核机身扫掠。原生路径的扫掠失败后，允许一次受限重搜，仍然失败就拒绝。
- 输出 `path` 每点含 `x,y,z,surface_id`，另有 `transitions`、`expansions` 和 `length`。同层平滑提议须经过相同的有序安全格和连续几何检查。跨层保留原生 A* 台阶点。
- `plan_with_reference` 同时返回结果和 `v9.route/1`，`plan_reference` 保留只返回 Route 的接口。ROS 的 BT 目标以 ROS 时钟检验有效期。取消或替换任务时丢弃过时的结果。
- `launch/pct_stack.launch` 默认话题见 `components/manifest_global_pct.json`。双层仿真中查看 `/nav/3d/global/status`、`/nav/3d/global/path` 和 `/nav/local/route`。全局路径生成、局部跟踪、BT 到达和完整轨迹验收分别判定。

## 回归

```bash
NAV_PCT_ENGINE=cpu python3 -B -m unittest discover -s navigation/algorithms/planning/global/3d/pct/tests
python3 -B tooling/pct_native/probe.py
```

第一条包含原生接口的受控反例，第二条要求真实 GPU 和更新过的 x86 安装。
