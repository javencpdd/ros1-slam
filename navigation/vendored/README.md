# navigation/vendored · 第三方原件根

> 2026-12-07 CST（R4-07I-1）。裁决：`note/进度/00_专题/00_v9.1_R4-07I_第三方归宿裁决_2026-12-07/裁决记录.md`。
> 纪律：第三方原件只做**同字节 git mv**；上游源码语义不改；确需的仿真/构建适配作为显式补丁登记在各包 `PROVENANCE.md`。
> 构建发现：本目录挂在 `navigation/` 源根下，按包名进入 `tooling/build/profiles.json` 闭包；`manifest_overrides` 键须以 `navigation/` 起头。

## 1. 布局与归属

| 子目录 | 包 | 上游/来源 | 版本 | 许可 |
| --- | --- | --- | --- | --- |
| `00_drivers/` | `livox_ros_driver2` | Livox 官方 ROS1 驱动（v4.1 导入） | 1.0.0 | MIT |
| `00_drivers/` | `lslidar_driver` | 镭神 C16 ROS1 驱动 | 1.0.0 | BSD |
| `00_drivers/` | `lslidar_msgs` | 镭神消息包 | 1.2.0 | GPL-3.0 |
| `00_drivers/` | `message_transformer` | QNX↔ROS 遥测/底盘桥（厂商件+本仓补丁） | 1.0.0 | package.xml 标 TODO（随原件） |

`lite3_drivers` 为项目侧壳包，按裁决进 [`navigation/robots/drivers/lite3_drivers`](../robots/drivers/lite3_drivers/README.md)，不在本目录。

## 2. 迁移判据（I-1）

- 迁前/迁后逐件 Git blob 相等；证据表见
  `note/进度/00_专题/00_v9.1_R4-07I_第三方归宿裁决_2026-12-07/evidence_i1/`。
- 新增文件仅为各包 `PROVENANCE.md` 与本目录 README（登记用，不改上游源码）。
- `livox_ros_driver2` 的 ROS1 清单选择：`tooling/build/profiles.json` 的
  `manifest_overrides["navigation/vendored/00_drivers/livox_ros_driver2"] = "package_ROS1.xml"`；
  干净检出无本地 `package.xml` 时仍可解析。