# 交接给 qoder：四份 PCD 转支撑面图（先扩展工具支持 pitch）

> 2026-12-12。发文方：workbuddy。用户裁定：**用 manifest 里的 `map_anchor` 显式声明、四份全转**。
> 现场核实发现工具能力缺口：`map_from_pcd.py` 的 `--frame-transform` 只吃 `x,y,z,yaw_deg`，
> 而四份采集的锚点都带 `pitch=0.2618 rad(15°)`（仿真本体天生倾斜，非配置噪声）。
> 用户已授权扩展工具（原话「如果真需要可以选择 B. 扩展工具支持 pitch」）。

## 1. 为什么必须扩展（已核实，不要重新论证）

`subprojects/simulation/ws/src/lite3_gazebo_sim/launch/m2_mapping.launch:51-52`：

```xml
<node pkg="tf2_ros" type="static_transform_publisher" name="map_to_lio_world"
      args="0 0 0.45 0 0.2617993877991494 0 map camera_init"/>
```

注释原文（T1）：`camera_init` 是第一帧本体姿态，本 URDF 里 body 就是 rslidar 系、
**pitched +15°**，所以 map 锚点必须带这个姿态。

工具现状（`navigation/platform/nav_platform/framework/tools/map_from_pcd.py`）：

- `parse_frame_transform`（:41-53）只接受 4 段 `x,y,z,yaw_deg` → 返回 `(x,y,z,yaw_rad)`
- `apply_frame_transform`（:56-67）只做 `p_map = Rz(yaw)·p + t`，**无 pitch**
- `--allow-identity-frame` 是跳过声明的后门，**本轮禁止使用**（会 silent 丢 15°，偏差会伪装成 NDT 配准问题）

不扩展就转，等于把倾斜 15° 的点云当水平图生成——能出图、能过测试，但图是错的。

## 2. 进场与建卡

```bash
cd /home/jack/ysc-code/ros1-slam
python3 .ai/bridge.py status
python3 .ai/bridge.py resume --as qoder --session <你的会话ID>
python3 .ai/bridge.py check
python3 .ai/bridge.py new "PCD转支撑面图：扩展frame-transform支持pitch并转四份" --as qoder \
  --scope navigation/platform/nav_platform/framework/tools/map_from_pcd.py \
          navigation/platform/nav_platform/framework/tests/test_map_frame_and_asset_audit.py \
          data/maps/ note/进度/00_专题/ \
  --goal "给map_from_pcd的frame-transform加pitch_deg（向后兼容4段），用manifest的map_anchor把四份PCD转成map系支撑面图" \
  --accept "4段旧调用零回归；5段带pitch正反例测试通过" \
  --accept "四份支撑面图均按map_anchor显式变换生成，frame=map，证据/独立L1齐备" \
  --plan-id PCD-SUPPORT-01 --baseline <现读 HEAD>
python3 .ai/bridge.py claim <新卡ID> --as qoder --session <你的会话ID>
```

## 3. 第一步：扩展工具（改动约束要守死）

| 位置 | 改法 |
|---|---|
| `parse_frame_transform` | 接受 **4 段或 5 段**：4 段 `(x,y,z,yaw_deg)` → `(x,y,z,yaw_rad,0.0)`；5 段 `(x,y,z,yaw_deg,pitch_deg)` → `(x,y,z,yaw_rad,pitch_rad)`。其它长度仍 `E_MAP_FRAME_TRANSFORM` |
| `apply_frame_transform` | 5 元组解包；`p_map = Rz(yaw)·Ry(pitch)·p + t`（旋转顺序写进 docstring）。4 段旧调用 pitch=0 → **结果逐位不变** |
| `resolve_pcd_frame` | `pcd_frame=='map'` 的空变换比较要扩成 5 元组零值；`frame_meta['transform']` 变成 5 元素数组 |
| `--frame-transform` help | 改为 `x,y,z,yaw_deg[,pitch_deg]`，说明 pitch 默认 0 |
| `frame_uri_text` | 编码 5 个量（`T=x,y,z,yaw,pitch`），保持写进 `source.uri` 不新增 schema 字段 |

**硬约束**：
- 向后兼容：现有 4 段调用与 `identity` 空串语义一字不改；`test_map_frame_and_asset_audit.py` 现有 3 个 `resolve_pcd_frame` 断言必须原样通过
- 不改公共 schema（`map.v1/v2/v3`）、不改 `configs/`、不改 `m2_mapping.launch`
- 加 pitch 的正反例测试：① 4 段回归逐位一致 ② 5 段 pitch=15° 的点变换有解析期望值 ③ 5 段 pitch=0 与 4 段等价 ④ 空串仍拒绝登记

## 4. 第二步：转四份 PCD

对每份采集目录，从 `manifest.json` 的 `world.map_anchor` 取实参：

```
map_spawn_xyz=(0,0,0.45), yaw=0, pitch=0.2617993877991494 rad → 15.0 deg
```

统一变换串：`--frame-transform 0,0,0.45,0,15.0`

| 世界 | PCD | 建议 map_id / version |
|---|---|---|
| `m1_world_v2` | `data/maps/collections/m1_world_v2_20261211_165645/scan.pcd` | `m1_world_v2` v1 |
| `m1_world` | `.../m1_world_20261211_175756/scan.pcd` | `m1_world` v1 |
| `nist_stairs_120` | `.../nist_stairs_120_20261211_180200/scan.pcd` | `nist_stairs_120_recol` v1 |
| `nist_stairs_120_s020x170` | `.../nist_stairs_120_s020x170_20261211_180449/scan.pcd` | `nist_stairs_120_s020x170_recol` v1 |

输出：`data/maps/generated/<map_id>_v1.json`（与其它图同目录）；**不覆盖**历史图。

**参数选择依据**：先用 `configs/lite3/README.md:60` 的标准参数起步
（`--resolution 0.10 --voxel 0.03 --z-min -0.30 --z-max 2.50 --obstacle-mode full ...`），
再按各图实际点分布调整；**任何判据/阈值改动必须在新版本里登记**，不得偷偷改默认值。
楼梯世界若出现面数异常，按实测调 `--max-z-step`/`--surface-z-max`，把理由写进证据。

## 5. 登记与边界（延续用户此前口径）

- **登记为正式 map_id、不设 HDL 默认**：支撑面图生成后前置阻塞解除，可登记；
  `mode_sim_hdl.launch` 的 `<arg name="map_name"/>` **仍无默认值**，不得填。
- **不宣称达标**：四份 place 读数原样写进证据（含楼梯世界 7~8 m 滑动）；不宣称「HDL 已修复」或「R5-01 出口已达」。
- 不动真机地图、不动 `.world` 与构建 profile、bag 仍外置；只 commit 不 push。
- 每张图独立证据目录；独立 L1 绑定被审 SHA（工具扩展与四份转换可同一 L1 或分两次，写清范围）。

## 6. 回报

新卡 ID 与代次；工具 diff（证明 4 段兼容）；四份图的 map_id/version/path/sha/面数/变换串；
`frame_uri_text` 实例（确认 pitch 进了 source.uri）；registry 变更前后；HDL 默认未改的 grep 回读；
独立 L1 结论与被审 SHA；`status`/`check`/未提交未推送数。
