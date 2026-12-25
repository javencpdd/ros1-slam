# Perception · 感知、高程与几何支持

本目录承载现役感知/高程组件及其通用几何依赖。第三方包可按项目需要直接修改，来源和补丁分别登记在 `PROVENANCE.md`。

| 组件 | 作用 |
| --- | --- |
| [`perception`](perception/README.md) | 项目感知桥与高程入口 |
| [`semantic`](semantic/README.md) | 语义地图表示与测试 |
| [`elevation_mapping`](elevation_mapping/PROVENANCE.md) | Anybotics 高程地图后端 |
| [`message_logger`](message_logger/PROVENANCE.md) | `elevation_mapping` 日志依赖 |
| [`libraries/kindr`](libraries/PROVENANCE.md) | kindr 族运动学、消息与 RViz 插件 |

2026-12-26 的目录迁移只改变路径，没有改变这些包内的源码字节。
