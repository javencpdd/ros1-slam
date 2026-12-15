# navigation_semantic · 语义感知

> 2026-12-05 R3-03D 自 `ws/src/80_algorithm/nav_algorithm/representation` 按字节等价迁入。语义资产职责归感知，不进 Maps。

| 文件 | 内容 |
| --- | --- |
| [semantic_map.py](semantic_map.py) | semantic_map/v1 校验与 catalog（point/line/polygon/box） |
| [semantic_obstacle_bridge.py](semantic_obstacle_bridge.py) | 语义 box（role=obstacle）→ 规划障碍 JSON |
| [semantic_support_bridge.py](semantic_support_bridge.py) | 语义 box（role=support_surface）→ support_map/v1 |
| `semantic_*_node.py` | 三个只读 ROS 节点：地图 provider、支撑面桥、障碍桥 |
| [tests/](tests) | 三份离线单测与三份真实 ROS 烟测 |

构建：本目录是 Catkin 包 `navigation_semantic`（节点入口）兼 Python 分发源（`semantic_map` 为分发键，见 `tooling/build/profiles.json`）。安装态模块落 `lib/python3/dist-packages`，节点入口落 `lib/navigation_semantic`。

离线单测：

```bash
cd navigation/algorithms/perception/semantic/tests
python3 -B -m unittest test_semantic_map test_semantic_obstacle_bridge test_semantic_support_bridge
```
