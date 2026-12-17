# M20 / Lite3 仿真资产来源登记

> 建账：2026-12-17。本目录只放**第三方来源的只读资产**（模型、权重、参考源码），按机型分 `lite3/`、`m20/` 两层，供 `subprojects/locomotion_lab/dynamics/` 的离线 MuJoCo 测试按路径加载。
> 按协作契约 `note/09_跨工具协作契约.md` §2 红线 4：第三方包允许为适配项目直接修改，改动留最小痕迹于本文件。

## 来源提交

| 来源 | 路径 | HEAD / 标识 |
|---|---|---|
| 云深处资料工作区（git 仓） | `/home/jack/云深处` | `796c19ffbc07e2bb2a27bd5e6a8898168d9ea8b9` |
| deep_robotics_model 上游镜像（非 git，按文件抄） | `/home/jack/temp/Lite3_rl_deploy-main/third_party/deep_robotics_model` | 无 HEAD；上游 `DeepRoboticsLab/deep_robotics_model`，BSD-3-Clause（见 `m20/models/LICENSE.txt`） |

## 逐项来源与复制原因

| 落位（分层后） | 来源 | 原因 |
|---|---|---|
| `m20/models/mjcf/M20.xml`、`m20/models/urdf/M20.urdf`、`m20/models/LICENSE.txt`、`m20/models/Contributors.md`、`m20/models/README.md` | 云深处 `m20Pro/models/` | 仓库内此前无 M20 建模；M20 与 M20 Pro 机械规格相同，以 M20 模型作为 M20 Pro 仿真底座 |
| `m20/models/{mjcf,urdf}/meshes/*.STL`（各 17 件） | `/home/jack/temp/.../deep_robotics_model/M20/{mjcf,urdf}/meshes/` | 云深处检出里 meshes/ 被 `.gitignore` 排除且磁盘缺失（README 声称已补齐但与实况不符）；本机 temp 副本文件名与两版 MJCF/URDF 的引用集合逐项一致，取此副本补齐。逐件内容哈希（去掉路径列）汇总 `17d03592de06d5b057772c4f6c11b47022139645fb9318e8c306c3fdf37ea78b`，源与落位全等（见 `verification/asset_check_2026-12-17.txt`） |
| `m20/policies/policy_NEW_20260729.onnx`、`m20/policies/policy_OLD_20260225_AOS.onnx`、`m20/policies/README.md` | 云深处 `m20Pro/sdk-deploy/src/M20_sdk_deploy/policy/` | 57→16 维 M20 策略；新版做分析/部署，旧版复现真机 AOS 行为 |
| `lite3/policies/lite3_policy.onnx` | 云深处 `lite3/sdk-deploy/src/Lite3_sdk_deploy/policy/policy.onnx` | 项目现有 Lite3 runner 此前靠外部绝对路径找权重，落一份使离线测试可自足 |
| `lite3/models/mjcf/Lite3.xml`、`lite3/models/urdf/Lite3.urdf`、两目录各 `meshes/*.STL`（各 4 件） | `/home/jack/temp/.../deep_robotics_model/Lite3/{mjcf,urdf}/`（实际路径 `deep_robotics_model`） | 与 `m20` 结构对齐补齐 Lite3 建模；MJCF 供 MuJoCo runner、URDF 供描述参考。4 网格与仓内活件 `subprojects/simulation/ws/src/description/meshes/` 逐一同源（内容哈希相同），但与活件用途不同：活件被 `gazebo_dog_visual.py` / `stairstudy_visual.launch` 按 `package://description/meshes/` 引用，此处为只读归档，**不改动活件**。上游 BSD-3 许可证与 `m20/models/LICENSE.txt` 同源 |
| `m20/sdk_reference/m20_policy_runner.hpp`、`rl_control_state.hpp`、`mujoco_simulation_ros2.py`、`pt_to_onnx.py` | 云深处 `m20Pro/sdk-deploy/src/M20_sdk_deploy/` | M20 obs 57 维布局、关节顺序置换、轮速度下发、控制增益的权威真源；作实现参考，**不直接参与构建** |
| `m20/rl_training_reference/{observations,rewards,commands}.py`、`{flat,rough}_env_cfg.py` | 云深处 `m20Pro/rl-training/source/rl_training/rl_training/tasks/manager_based/locomotion/velocity/` | 训练侧观测/奖励/地形定义，交叉验证 obs 布局；纯参考 |
| `m20/docs/08-ROS2导航与强化学习部署路线.md` | 云深处 `m20Pro/docs/` | 官方/调研路线结论：高层导航与 RL 底层链路必须隔离；M20 接口含横向速度需 Omni 模型 |

## 关键权重 SHA256

```
031e24ddd85c6383483391c97e00f88323445272f4a3a4a276f0457dc3b65d33  m20/policies/policy_NEW_20260729.onnx
338cc3083af356119b76113ab0e6ad720ae98d4e2059aba5133303e806c88ad1  m20/policies/policy_OLD_20260225_AOS.onnx
d2365801b05d0bee208eb2699d4553bf58a66d5cba92f5922eac231e5f9f9bb1  lite3/policies/lite3_policy.onnx
```

## 修改记录

- 2026-12-17：首次复制，全部为原样复制，未改任何上游文件内容。
- 2026-12-17：按机型分层重组为 `lite3/`、`m20/` 两目录，仅改目录层级与本文档路径引用，资产文件内容与 SHA256 未变。
- 2026-12-17：补齐 `lite3/models/`（上游 MJCF/URDF + 各 4 网格，10 件），与 m20 结构对齐；仓内 `description` 活件未动。
- 2026-12-17：补归档 `lite3/models/usd/`（USD 描述符与基础网格，5 件）；上游工作副本 `/home/jack/temp/Lite3_rl_deploy-main/third_party/deep_robotics_model/Lite3/` 15 件全部逐字节归档后清除，M20 等其他型号目录未动。`dynamics/mj_step_baseline.py`、`dynamics/crawl_gait.py` 的默认模型路径改指向仓内归档。
