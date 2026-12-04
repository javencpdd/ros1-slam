# install_sim_profile_b099dbd1 · 外参 schema v2 仿真 Profile 安装态实测

- 任务卡：`T-20261205-03`（R3-03 外参 v2 单源多 Profile 与职责归位）
- 时间：2026-12-05 CST；运行容器 `4999c7bb25e2`（python 3.8.10，noetic）；复算主机 `jack`（python 3.10.12）
- 判据载体：`docs/contracts/localization_pose.md` §2.1.1、`note/架构/定位语义契约_2026-12-04.md` §七、`note/05_复验作业单.md` F 段 2026-12-05 条
- 标定源文件：`navigation/robots/lite3_calibration/calibration/robot_extrinsics.json`（sha256 `95272928b42c3a9fce1900a7f0eaa81343d84c5d7e4007973f81798d647340e6`）

## 1. 安装代际

| 项 | 值 |
|---|---|
| build_key | `b099dbd16742fba2fa5af94cc02ec6b9a6cce43263d28d3d383c2bbb9b64f53f` |
| package_sources_sha256 | `bb376a499ec2633a620686c03509f3f3ea3ce2b2919c9f86c084fc4bc82bb8d9` |
| environment_sha256 | `3ea6015f45e4d526053bc7e83f118e12f33eddd3e42edba1a5f476a080393a86` |
| builder_sha256 | `8ecdf7ba6cf0b811e960dd4f4a799baa26651ad6a5fc3add2bbb0de017f07985` |
| install_prefix | `/opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/b099dbd1…/install` |

- `generation_install_ready.json`：容器内生成的就绪记录（identity_sha256 `1864e422…`、setup_sha256 `42e35f97…`、python_inventory_sha256 `6ce8b538…`）。
- 标定文件字节一致：repo 源与安装空间 `install/share/lite3_calibration/calibration/robot_extrinsics.json` 同为 `95272928…`（见 `verify_bundle.txt`）。
- `verify_bundle.txt` 中 `verify_rc=2` 是**宿主侧**留档：`verify_install` 的判据按容器路径 `/opt/ros1-slam` 设计，在宿主上必然不符；安装就绪以上述 install-ready 记录与安装空间实物为准，rc=2 不代表安装缺陷。
- 代际键说明：更早会话里出现的 `8043a2d2…` 是源码指纹变化前的旧键，不得引用；本次实测代际只有 `b099dbd1…`。

## 2. 运行方式

- 仿真侧从安装空间启动：`lite3_gazebo_sim/m2_mapping.launch`（本片对该文件只改了注释里的外参文件路径，无 T2 数值）。
- 定位节点启动即自检并打印（`localization.log` 首两行）：

  ```
  [loc] static TF body->base_link xyz=[0.087998, -0.0, -0.328415] rpy=[0.0, -0.261799, 0.0] (calib=lite3-m2-mid360-sim-zero-20261205)
  localization source=faster_lio label=faster_lio navigation_allowed=True t2=[0.087998, -0.0, -0.328415] calib=lite3-m2-mid360-sim-zero-20261205
  ```

- `gate_relay.log`：`[lio_gate] /Odometry -> /Odometry_gated enabled=True`。
- 探针 argv（`m2_est_chain_probe.json` identity 原样）：

  ```
  /opt/ros1-slam/scripts/verify/m2_est_chain_probe.py --seconds 120 --skip 5 --pair-tol 0.02 \
    --out  …/run_sim_profile/m2_est_chain_probe.json \
    --raw-out …/run_sim_profile/m2_est_chain_probe.raw.jsonl --git-root /opt/ros1-slam
  ```

- ROS master `http://127.0.0.1:11441`；Gazebo master `http://127.0.0.1:11451`。
- 原始逐帧：`run_sim_profile/m2_est_chain_probe.raw.jsonl`，4375 行，sha256 `cfcbb374165c7b038e181733edadc8f9f20482a37af256b820fd56e246d9dd88`；探针 JSON sha256 `202f1af3…`（A/B 记录内）。

## 3. 安装态读数（120 s，skip 5 s）

- TF 链：`body->base_link` xyz `[0.088, 0.0, -0.32841]`，rpy_deg `[0, -15, 0]`——与 sim Profile 由 `base_from_sensor` 逆派生出的 T2 一致（pitch −15°），且与该链上 `base_link->rslidar` 的 rpy_deg `[0, 15, 0]` 相反相消；`tf_chain` 中 T1/T2 均找到。
- `status_last`（定位状态面，`extrinsics` 快照）：
  - `calibration_id = lite3-m2-mid360-sim-zero-20261205`，`digest = ab84fc6f75b47f485c6aef315c9a7e144ebd8770ccff74b759540fbdbf0584d9`
  - `body_is_identity = true`，`nominal_body_from_sensor` 全 0，但 `effective_t2_body_to_base` xyz `[0.08799847533485705, -0.0, -0.32841478093828325]`、rpy `[0.0, -0.2617993877991494, 0.0]`，`is_identity=false` ⇒ 只是 body 段名义为零，T2 整体非恒等
  - `t2_status = exact`；`estimator = faster_lio / extrinsic_est_en=false`；`applies_to = simulation / robot_ids=null`
  - `source` 指向 `b099dbd1` 安装空间的 share 路径
- EST 既有判据：steady n=497，`dxy` mean 0.0514 / max 0.0786，`dz` mean 0.0426 / max 0.069，`dz_slope_mps` ≈ 0；`pair_quality=0.996`；`est_gap_max_s=0.121`；频次 cloud/est/odom 10 Hz、gt 50 Hz、imu 200 Hz。
- 计数：cloud 546 / est 547 / gt 2735 / imu 10942 / odom 547；`status_parse_errors=0`。
- invariant 对实测 EST：n=497，`resid_norm_max=0.0`（逐帧复算与实测零残差）。
- EST 与 GT 隔离：est 话题 `/v8/local/pose`，GT `/sim/odom_gt` 独立记录；GT z 恒 0.11，不参与 EST 修正。

## 4. 同一 raw JSONL 的离线 A/B

两臂使用同一探针 JSON 与同一 raw（`raw_sha256` 一致），只换复算所依据的 Profile；宿主用仓库内 `navigation/robots/lite3_calibration/calibration/robot_extrinsics.json`（sha `95272928…`，与安装副本一致）。

| Profile | verdict | invariant resid_norm（对实测 EST） | dxy mean | dz mean | norm mean |
|---|---|---|---|---|---|
| `sim_zero_body` | PASS | 0.0 | 0.0514 | 0.0426 | 0.0676 |
| `production` | FAIL（"recomputed production profile disagrees with measured EST"） | 0.051088 | 0.0498 | 0.0880 | 0.1016 |

- 配对差（production − sim_zero_body，n=497）：dx +0.0008、dy −0.0233、dz +0.0454、norm 0.0511，std ≈ 0.0001–0.0003。
- 解释：两种外参在同一 raw 上的复算差是**确定性系统平移**（std 近零），不是 LIO 随机漂移；实测 EST 与 sim Profile 复算逐帧一致（残差 0），与 production Profile 存在 0.0511 m 的一致偏差 ⇒ 本仿真场景必须使用 sim Profile；production 臂 FAIL 是"该 raw 与生产 Profile 不一致"的预期负控，不是生产标定错误。
- 复算命令（两臂，argv 原样）：

  ```
  python3 scripts/verify/m2_extrinsic_ab.py --probe …/run_sim_profile/m2_est_chain_probe.json \
    --raw …/run_sim_profile/m2_est_chain_probe.raw.jsonl \
    --extrinsics navigation/robots/lite3_calibration/calibration/robot_extrinsics.json \
    --out …/run_sim_profile/m2_extrinsic_ab_sim_profile.json --est-profile sim_zero_body
  # 另一臂：--est-profile production --out …/m2_extrinsic_ab_production_check.json
  ```

## 5. 负控（只拒绝，不接入运动链）

| 组合 | 退出码 | 判据 |
|---|---|---|
| sim calibration_id + `execution_mode=real_robot` | 1 | `E_EXTRINSIC_PROFILE_MISMATCH`（跨域） |
| sim calibration_id + `extrinsic_est_en=True` | 1 | `E_EXTRINSIC_PROFILE_MISMATCH`（估计模式不符） |

日志：`run_sim_profile/negative_cross_domain.log`、`negative_est_en.log`；退出码：`negative_rc.txt`（`NEG_CROSS_DOMAIN_RC=1`、`NEG_EST_EN_RC=1`）。

## 6. 能下的结论 / 不能下的结论

能下：

1. v2 单源多 Profile 在安装态按 `execution_mode+robot_model+sensor_set+estimator_mode+extrinsic_est_en(+robot_id)` 唯一选出 sim Profile，并由节点复核 id/digest/t2_status 后执行（状态面与日志均留痕）。
2. 仿真 Profile 的零外参只落在 **body 段**（`body_is_identity=true`），T2 仍由 `base_from_sensor` 逆派生、非恒等；安装态 TF 与状态面 `effective_t2_body_to_base` 一致。
3. 同一 raw 上 A/B 复算 PASS：EST 与 sim Profile 复算零残差；production Profile 的偏差是确定性的 0.0511 m 系统平移，说明仿真与生产外参不可混用。
4. 跨域与估计模式不符的组合在启动前被拒绝（rc=1），没有进入运动链。

不能下：

1. 不能宣称生产标定已现场固化——`t2_status=nominal_pending_field_freeze` 只表示名义值，未做现场冻结。
2. production 臂 FAIL 不是生产标定错误的证据；它只说明该仿真 raw 不含生产外参对应的几何。
3. 不能把本代际读数与历史 baseline（如 dxy 0.2666）直接比较——运行、LIO 随机漂移与外参都不同，只在本代际内做 A/B。
4. 不能把 `b099dbd1` 当作含最新装配幂等修复的代际——该修复发生在构建之后（见 §7）；若按当前源码重建，build_key 将变化，必须以新代际复验。

## 7. 实现变更与证据时序

装配侧 `navigation/platform/nav_platform/src/nav_platform/assembly/calibration.py` 的幂等修复（`graph.check` 注入后 `render` 的 `check_plan` 会二次 apply，现在按文件重算并逐项比对，不一致即拒）发生在 `b099dbd1` 构建之后。它只影响图渲染路径的第二次 apply；首次选择/注入与节点运行路径未变，且本次安装态实测不经图渲染（探针直接起定位节点），故上述结论不受影响。框架回归已复跑覆盖该修复。

## 8. 文件清单

- `generation_identity.json` / `generation_install_ready.json`：代际身份与安装就绪记录
- `robot_extrinsics.installed.json`：安装空间标定文件副本（sha `95272928…`）
- `verify_bundle.txt`：安装包清点与宿主侧 verify_install 留档（rc=2，路径语义预期）；对应脚本按 L1-N1 已自本目录迁至 `scripts/verify/install_sim_profile_bundle.sh`（内容字节一致，sha `60b895bb…`）
- `run_sim_profile/m2_est_chain_probe.json`：探针汇总（TF、invariant、steady、status_last、identity）
- `run_sim_profile/m2_est_chain_probe.raw.jsonl`：4375 行逐帧原始数据
- `run_sim_profile/m2_extrinsic_ab_sim_profile.json`：A/B sim 臂（PASS）
- `run_sim_profile/m2_extrinsic_ab_production_check.json`：A/B production 臂（FAIL，预期负控）
- `run_sim_profile/negative_cross_domain.log` / `negative_est_en.log` / `negative_rc.txt`：负控日志与退出码
- `run_sim_profile/gate_relay.log` / `localization.log`：运行日志
