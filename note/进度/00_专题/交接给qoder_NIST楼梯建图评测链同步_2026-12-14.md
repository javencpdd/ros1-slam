# 交接给 qoder · NIST 楼梯建图评测链同步与测试流程完善

- 关联任务卡：`T-20261214-01`
- 交接人：`workbuddy`（高级全栈机器人研发视角）
- 日期：2026-12-14
- 前置：`T-20261213-04` 已 done——楼梯 z-scale 由 0.51 恢复为 1.0，重采 v2 图完成；L1 PASS。
- 性质：把昨晚**只改了世界、没同步的评测链**补齐，并加密度与端到端判据。不改生产导航代码、不改判据阈值、不动 DAE 原件。

---

## 1. 系统判断：为什么不能只改真值文件

这条评测链有三层，昨晚的世界改动让三层全部失配。**只改其中一层，评测仍然是错的**：

| 层 | 位置 | 现值（旧几何） | 应为（新几何） |
|---|---|---|---|
| ① 真值面高 | `data/maps/generated/nist_stairs_120_s020x170_support.json` | 6 面 z=0/0.199/0.372/0.545/0.717/0.890；`source.uri` 含 `z_scale=0.51` | 面高按新几何重算；`z_scale=1.0` |
| ② 巡检位姿 | `gazebo3d_mapping.py:45` `STEP_LEVELS` | `[0.117,0.219,0.321,0.423,0.508]`（旧碰撞面高） | 按新碰撞面高重算 |
| ③ 采集裁剪 | `gazebo3d_mapping.py:35-36` `CROP.max_z` | `1.05` | ≥ 新楼梯顶高（约 1.746），或按实测留余量 |

关键点：**②和③不改，①改了也白改**——巡检机器人还按旧踏面高度定位雷达、采样还被裁到 1.05 m，采回来的点云本身就不含新楼梯的上半截，再拿真值比对只会得到"建图缺失"的假故障。这是典型的标定链不同步：改了尺子，没改测量姿态和采样窗口。

---

## 2. 逐层交付要求

### 层① · 真值面高（从几何推导，不许猜数）

- 依据：`data/maps/worlds/nist_stairs_120/meshes/nist_stairs_120.dae` 顶点 z 范围 0.339–1.746，节点 scale 0.59；`s020x170` 模型现 scale 1.70/1.70/1.0。
- 参考交叉源：新采集 `data/maps/collections/nist_stairs_120_s020x170_20261213_222215/` 的 `manifest.json`（pitch/anchor）、新支撑面图 `nist_stairs_120_s020x170_recol_v2.json` 的 6 面 z（0/0.228/0.427/0.600/0.802/1.002）。
- **要求**：真值面高必须说明推导公式（dae 顶点 → scale → world pose → 面高），并与 v2 面高逐面对比；若数值不同要解释口径差异（v2 是从 PCD 提取、真值是声明式几何，允许有小差，但要给出为什么）。**不许直接把 v2 的数字抄进真值当"标准答案"**——那是拿被测结果当真值，循环论证。
- `source.uri` 改 `z_scale=1.0`，并更新 sha256（按仓库既有算法重算）。
- 每级踏面的 `footprint`、`edges`、`traversability` 保持结构不变，只更新 z 与必要的 footprint 范围。

### 层② · 巡检位姿 STEP_LEVELS

- 现状注释自述：Gazebo ray collision 解析出的踏面高度是 0.117/0.219/…（旧 0.51 几何），且提到"visual SDF scale is 0.51/1.70；collision-vs-visual scaling note"。
- **要求**：先查清 collision 高度和 visual 高度的比例关系在新 scale 下怎么变（注释说 collision 与 visual 缩放不一致，这是历史坑）。给出新 `STEP_LEVELS` 的推导，不要拍脑袋按比例乘 1/0.51——要先读证据（采集目录 `readings/spawn_probe.txt`、`mapgen_v2` 日志里的实际踏面读数）确认。
- 同步更新注释，说明新几何下 collision/visual 口径。

### 层③ · 采集裁剪 CROP.max_z

- 现 `max_z=1.05` 砍掉了新楼梯上半截。改为覆盖新楼梯（参考 v2 图最高面 1.002、dae 顶 1.746），给出取值与理由。
- 相关常量 `STAIR_X`、`GROUND_FRONT` 一并核对——新 xy scale 仍是 1.70，这些可能仍有效，但要说明核对结论。

### 同步项 · 引用真值的单测与入口

- `test_gazebo3d_mapping.py`：其自造 truth 是合成数据（不读真值文件），本身不受影响；但要**新增一个用例**验证"真值文件面高与 dae 几何一致"或"score_against_truth 能接受新几何真值"，作为回归护栏。
- `a3d_algorithm_matrix.py`、`a1_3d_combo_matrix.py`、`a5_v8x1_replay.py`：默认真值路径指向根级 support 图，文件更新后它们自动读新值；但 `a3d` 里 `nist_top`/`nist_mid` 的 goal z（原 0.890358）要按新面高改。
- `data/maps/README.md`：真值文件的活件说明若提到旧面高/旧 scale，同步订正。

---

## 3. 端到端验收（必须全绿，缺一不可）

1. **几何自洽**：真值面高由 dae 几何推导的读数落盘（`geometry_derivation.txt` 或类似），与新 v2 面逐项对比表，差异有解释。
2. **单测**：`test_gazebo3d_mapping.py` 全部 OK（含新增用例），并明确记录跑法与用例数。
3. **端到端**：`gazebo3d_mapping.py` 在新几何上跑一次（若环境受限则记 INVALID 并说明卡在哪，不许跳过后宣称通过），生成的图对**新真值** `score_against_truth` 的 `matched_truth` / `level_max_error_m` 满足脚本既有容差（z_tolerance=0.04），读数落盘。
4. **反控**：同一脚本对**旧真值**（保留副本）比对应当匹配失败——证明评测确实能区分新旧几何，不是怎么比都过。这是"阳性对照 + 反控"三连，防止自测瞎。
5. **门禁**：`world_registry.py --check`、`test_world_registry.py` 不因本改动变红。

---

## 4. 边界与硬约束

- **不改** DAE 原件（第三方 NIST 资产，OPN-05 许可未明）、生产导航代码、判据/阈值/score 函数本体、`note/进度/v8/` 历史证据。
- 只改"数据面 + 评测脚本里的几何常量 + 单测"，判据函数 `score_against_truth` 的容差不动。
- 新真值另存或原地更新都可，但**旧真值要留副本**用于反控与追溯。
- 只 commit 不 push；报未提交、未推送数；新增测试要有阳性对照，不许靠放宽断言凑绿。

## 5. 回报格式

新卡 ID 与代次；三层几何推导过程与读数；逐项对表（改了什么/为什么）；端到端 score 读数 + 反控结果；单测用例数与跑法；门禁读数；提交 SHA、未提交/未推送数；一句明确结论——新几何的建图评测链是否已自洽、还有哪些层没同步。
