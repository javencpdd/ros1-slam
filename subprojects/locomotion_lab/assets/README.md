# 仿真资产目录（按机型分层）

本目录是 `subprojects/locomotion_lab/dynamics/` 离线 MuJoCo 测试的**外部只读资产落位**。所有内容来自云深处资料区与 deep_robotics_model 上游，来源与哈希见 [`PROVENANCE.md`](PROVENANCE.md)。本目录不改既有 Lite3 runner、不参与 catkin 构建。

## 目录结构

```
assets/
├── lite3/                              Lite3 机器人资产
│   ├── models/
│   │   ├── mjcf/Lite3.xml + meshes/*.STL   MuJoCo 模型（4 网格）
│   │   ├── urdf/Lite3.urdf + meshes/*.STL  描述模型（4 网格）
│   │   └── usd/                            Isaac USD 描述符与基础网格
│   └── policies/
│       └── lite3_policy.onnx           Lite3 策略 obs[1,45]→actions[1,12]
├── m20/                                M20 / M20 Pro 机器人资产（机械规格相同）
│   ├── models/
│   │   ├── mjcf/M20.xml + meshes/*.STL   MuJoCo 模型（17 网格）
│   │   └── urdf/M20.urdf + meshes/*.STL  RViz/Nav2 描述（17 网格）
│   ├── policies/
│   │   ├── policy_NEW_20260729.onnx      M20 新版策略  obs[1,57]→actions[1,16]
│   │   ├── policy_OLD_20260225_AOS.onnx  M20 真机 AOS 在跑版（复现真机用）
│   │   └── README.md                     策略台账（原样复制）
│   ├── sdk_reference/                    M20 SDK 适配真源（C++/ROS2，仅参考）
│   ├── rl_training_reference/            训练侧 obs/reward/地形配置（仅参考）
│   └── docs/                             M20 部署路线调研结论
└── verification/                       落盘验收读数
    └── asset_check_2026-12-17.txt
```

## 使用注意

- **机型隔离**：Lite3（12 关节 / 45 维 obs）与 M20（12 关节 + 4 轮 / 57 维 obs）分目录存放，不得串用权重或模型。M20 动作 16 维，轮关节是速度目标不是位置目标；关节顺序 `policy_order` 与 MJCF 的 `robot_order` 不同，需按 `m20/sdk_reference/m20_policy_runner.hpp` 的映射置换。M20 默认增益 kp 80/80/80/0、kd 2/2/2/0.6、轮 action_scale 5、decimation 4。
- **必须显式声明型号**：M20 资产只支持离线物理测试，不得据此声称 M20 真机能力；项目构建 profile 中 `m20.supported=false` 保持不变（`tooling/build/profiles.json`）。
- **网格来源**：`m20/models/{mjcf,urdf}/meshes/` 与 `lite3/models/{mjcf,urdf}/meshes/` 均从本机 upstream 副本归档，文件集合已逐项核对与各自 MJCF/URDF 引用一致。
- **Lite3 活件与归档并存**：仓内 `subprojects/simulation/ws/src/description/` 的 `Lite3.urdf` + 4 STL 是 Gazebo/RViz 活件（被 `gazebo_dog_visual.py`、`stairstudy_visual.launch` 按 `package://description/meshes/` 引用），此处 `lite3/models/` 是同源只读归档副本（内容哈希相同），供 MuJoCo/离线测试按路径加载，两者用途不同、不要合并。
- **Lite3 归档为权威副本，MuJoCo 直接调用**：原上游工作副本 `/home/jack/temp/Lite3_rl_deploy-main/third_party/deep_robotics_model/Lite3/` 已于 2026-12-17 清除（15 件全部逐字节归档到 `lite3/models/`，含 USD）。后续需要 Lite3 模型/网格直接读本目录，不必再复制：`dynamics/mj_step_baseline.py` 与 `dynamics/crawl_gait.py` 的默认模型路径已指向 `lite3/models/mjcf/Lite3.xml`（相对本文件定位）。
- **策略加载**：`m20/policies/README.md` 里 `policy.onnx` 等路径是云深处 SDK 原始语境；本目录按实际文件名引用。

## 可验证入口

哈希与网格命中的落盘证据见 `verification/asset_check_2026-12-17.txt`。该读数记录的是分层前的路径快照（`models/`、`policies/` 等），重组后路径以本文件目录结构为准，资产内容与哈希未变。
