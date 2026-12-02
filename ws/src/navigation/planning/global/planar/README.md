# 2D 全局规划宿主

这个独立 ROS1 包持有自己的 TF 缓冲与 `global_costmap`，通过 `nav_core` 加载 `global_planner/GlobalPlanner` 或 `navfn/NavfnROS`。它提供私有 `~make_plan`（`nav_msgs/GetPlan`），调用方提供同一全局坐标系中的二维起点和终点。代价地图未就绪、端点未知或占用、非平面请求及规划失败返回空 Path。请求须使用零目标容差。

起节点时在该节点私有命名空间提供 `global_costmap` 配置及实际地图、TF、静态层和动态观测来源。插件参数置于 `planner` 子命名空间。宿主固定禁止规划穿越未知格。节点关闭时释放插件、代价地图及其订阅。

本入口验证独立规划与 Costmap 生命周期。旧 MBF/Move Base 图保留原配置供兼容回归。Path 是 ROS1 兼容路径，公共任务身份与完整 Route 的引用以[规划与执行契约](../../../../../../docs/contracts/planning_contracts.md)为准。
