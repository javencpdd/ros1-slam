# navigation/ 公共模块（R1-02/R1-03）

纯 Python、无 ROS 的公共契约/能力/轨迹校验模块；源码树内以集合方式安装：

```bash
pip install ./ws/src/navigation/interfaces \
            ./ws/src/navigation/robots/capability \
            ./ws/src/navigation/algorithms/common/trajectory_validation
```

依赖图：`navigation_interfaces` ← `robots_capability` ← `trajectory_validation`。
三者 `pyproject.toml` 已声明依赖名；pip 在同一命令内用本地目录满足依赖。
`trajectory_validation.check()` 运行时仍需要算法侧 `support_map`（地图表示）；R1-04 打包后彻底独立。构建期镜像安装与 hash 锁由 R1-04 落地。
