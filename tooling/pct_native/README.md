# x86 仿真用原生 PCT

在仿真任务台选择「PCT 断层（原生 CUDA）」或对 `patrol_run.py` 使用 `--global pct`。在线规划节点和 Gazebo 执行前的预规划默认都要求原生运行时。若缺少运行目录、CUDA 设备或原生库，先排查错误。执行中没有自动切换 CPU 的分支。Support 保留独立入口。

## 数据流

1. ROS 侧 [global_pct](../../navigation/algorithms/planning/global/3d/pct/) 读取选定版本的支撑地图，保留实测掩膜、净空、障碍物膨胀、支撑面身份及允许的有向跨面边。
2. 在隔离的 Python 3.8 进程内，`worker.py` 将每个支撑格中心按该面的高度生成一点。调用上游 `Tomogram.point2map` 做 CUDA 断层、通行代价与膨胀。保留完整断层中与原面高度匹配的格，避开简化层丢失薄台阶的问题。此处输入只包含支撑地图表达的几何，未接原始 PCD 或实时雷达。地图中的障碍盒与通行视图由适配层另行约束。
3. 上游 C++ `OfflineElePlanner` 在 CPU 上执行 A*。补丁用原图合法连接取代自动推断的电梯边，保留每层身份、起点、斜向相邻格检查和展开预算。跨层路径保留台阶。相距至少三格的同层起终点调用上游五次 GPMP，只有经过相同有序格序列且线段复核通过时才采用平滑结果。否则保留原生 A* 路径。上游求解异常直接失败。
4. ROS 侧复核每条边、端点、障碍、净空和已启用的机身扫掠。失败的扫掠可以触发受限重搜。取消、超时、地图或任务切换后不下发旧规划。生成的 Path、任务路径和 Route 使用同次结果，局部执行继续交给 SCAN。

## 离线构建

需要带 CMake、Eigen、Boost、Python 开发包及 patch 的 x86 Noetic 仿真镜像。把[上游代码](https://github.com/byangw/PCT_planner/tree/35cd73fd82bcd51bc538429294af7646b2a09815)的发布快照和 Python wheel 放在仓库外。此工作站原始归档是 `/home/jack/external-analysis/pct_direct.tar.gz`，SHA-256 为 `bc662bf661ff6b7c6609d1fe2a8c6cc07f0d3862930a6c3bd6543d7ae8ef0af4`。构建脚本校验归档和全部 wheel。若归档打包方式改变，先复核版本和补丁。

以下命令从仓库根执行。已有缓存可省略下载。构建目录必须为空，构建和运行均将该目录挂载到 `/opt/pct-native`，以匹配 CMake 生成的库路径。

```bash
base="$HOME/pct-x86"
mkdir -p "$base/whl" "$base/native"
python3 -m pip download --require-hashes --only-binary=:all: --no-deps \
  --implementation cp --python-version 38 --abi cp38 \
  --platform manylinux2014_x86_64 --platform manylinux1_x86_64 \
  --platform manylinux2010_x86_64 --platform manylinux_2_17_x86_64 \
  -r tooling/pct_native/requirements.txt -d "$base/whl"
docker run --rm --pull=never --network none --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -v "$PWD/tooling/pct_native:/tool:ro" \
  -v "$HOME/external-analysis/pct_direct.tar.gz:/pct.tar.gz:ro" \
  -v "$base/whl:/wheels:ro" -v "$base/native:/opt/pct-native" \
  --entrypoint bash ros1-slam:noetic-sim-t32-final /tool/build.sh /pct.tar.gz /wheels
```

`build.sh` 在输出目录解包、打补丁并构建上游自带的 GTSAM、OSQP、规划器和 Python 扩展。保留 LICENSE、NOTICE 及第三方声明。原生运行时和 CUDA 库不进入 ROS 安装树、Git 或真机包。补丁对应的上游版本、文件和改动原因见包内 PROVENANCE.md。

## 挂载与验证

用项目常规 x86 安装流程更新 `global_pct`。可将 [Compose 覆盖文件](../../docker/docker-compose.pct.yml)叠加到现有 sim 或 sim-viz 服务。先用下列命令核对配置。

```bash
export PCT_NATIVE_DIR="$base/native"
docker compose -f docker/docker-compose.yml -f docker/docker-compose.pct.yml \
  --profile sim --profile viz config
```

独立容器使用 `--gpus all -v "$PCT_NATIVE_DIR:/opt/pct-native:ro"`。保留 compute 能力，渲染配置单独处理。容器内加载已更新的工作区后执行下列命令。为后续相同 GPU、地图栅格和用户保留可写的 CuPy 缓存目录。首次编译可能超过 5 秒，预热不计入限时回放成绩。

```bash
export NAV_PCT_ENGINE=native
python3 -B tooling/pct_native/probe.py
python3 -B tests/replay/components/run.py "$NAV_INSTALL_PREFIX" \
  --role global_planner --output logs/pct-replay
```

巡航需要在原有隔离 Gazebo 窗口中单独启动。下列两条命令应串行执行，重复运行时换新任务键。

```bash
python3 -Bu tests/acceptance/gazebo/patrol_run.py laps run-g1-pctlaps001 --global pct
python3 -Bu tests/acceptance/gazebo/patrol_run.py cross run-g1-pctcross001 --global pct
```

`result.json` 的 `offline_plan.tomograms` 和 `result.trace.json` 中每次 `global_status` 成功事件的 `payload.tomogram` 应给出 `engine=native`、上游版本、设备、点数、断层数、`cuda_ms` 和 `path_source`。分段 CUDA 时间不含进程启动、CPU 搜索、几何验证等开销。任务还要满足在线轨迹验收和 BT 终态要求。建议保留 `released.json` 检查资源释放。
