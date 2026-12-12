# 四份 PCD 转支撑面图（pitch 扩展）（T-20261212-05，2026-12-12）

> 最新更新时间：2026-12-12。按交接件《PCD转支撑面图pitch扩展_2026-12-12》：先扩展
> `map_from_pcd.py` 的 `--frame-transform` 支持第 5 项 `pitch_deg`（4 段零回归），再用
> `0,0,0.45,0,15.0` 把四份 collection 的 `scan.pcd` 转成 map 系支撑面图并登记正式 map_id；
> **未使用** `--allow-identity-frame`；`mode_sim_hdl` 的 `map_name` 默认仍未设置。

## 1. 工具扩展（`framework/tools/map_from_pcd.py`，diff 见 `tool_and_test.diff.txt`)

| 位置 | 实现 |
| --- | --- |
| `parse_frame_transform` | 接受 4 段 `x,y,z,yaw_deg`（pitch=0）或 5 段 `x,y,z,yaw_deg,pitch_deg`；其它长度仍 `E_MAP_FRAME_TRANSFORM` |
| `apply_frame_transform` | 5 元组解包；`p_map = Rz(yaw)·Ry(pitch)·p + t`（先 Ry 后 Rz，写入 docstring）；**pitch=0 走旧公式分支，逐位不变** |
| `resolve_pcd_frame` | identity 判零扩为 5 元组；`frame_meta['transform']` 改为 5 元素；`--pcd-frame map` 比较 5 零元组 |
| `--frame-transform` help | `x,y,z,yaw_deg[,pitch_deg]`（pitch 默认 0） |
| `frame_uri_text` | `T=` 依次编码 x,y,z,yaw_rad,pitch_rad（5 个量），不改 source schema |

### 1a. 4 段零回归（双证）

- **逐位基线**：改动前用旧实现记录 5 组 4 段/identity 变换的输出（`legacy_transform_baseline.json`），
  改动后同输入复算（`legacy_transform_after.json`）→ `all_bitwise_equal=True`（含 `2,3,0,90`、
  `0,0,0.45,0`、`-1,0.5,0.2,180`、空串、identity）。
- **测试**：`test_map_frame_and_asset_audit.py` 原有 7 个测试原样通过；新增
  `PitchFrameTransformTests` 9 个（4 段逐位、pitch=15° 解析期望、Rz·Ry 顺序、5 段 pitch=0 与 4 段等价、
  uri 编码 pitch、空串/identity 仍 5 零、6 段拒绝、`--pcd-frame map` 5 零元组合法）。
  实跑：**Ran 16 tests, OK**（`evidence/tests.log`）。

## 2. 四份转换读数（`--frame-transform 0,0,0.45,0,15.0`，`--pcd-frame camera_init` 默认）

| map_id / version | 源 collection | 图文件 | sha256 | 面数 / 障碍 | source.uri 片段 |
| --- | --- | --- | --- | --- | --- |
| `m1_world_v2` v1 | `collections/m1_world_v2_20261211_165645/scan.pcd` | `data/maps/generated/m1_world_v2_v1.json` | `e637490f…` | 1 / 106 | `…;T=0,0,0.45,0,0.261799;src=declared` |
| `m1_world` v1 | `collections/m1_world_20261211_175756/scan.pcd` | `data/maps/generated/m1_world_v1.json` | `92cfecc8…` | 1 / 415 | 同上 |
| `nist_stairs_120_recol` v1 | `collections/nist_stairs_120_20261211_180200/scan.pcd` | `data/maps/generated/nist_stairs_120_recol_v1.json` | `92590cfa…` | 10 / 0 | 同上 |
| `nist_stairs_120_s020x170_recol` v1 | `collections/nist_stairs_120_s020x170_20261211_180449/scan.pcd` | `data/maps/generated/nist_stairs_120_s020x170_recol_v1.json` | `ab764334…` | 6 / 0 | 同上 |

- 每份同时生成 `_v1_task.json` 与 `_v1_app.yaml`（app 注入对应 world、`app_world.launch`、
  `sim_backends.yaml`；未注册为 app 资产，仅工具标准输出）。
- 参数选择：平地两图沿用 README 标准（surface band [−0.20,0.15]、`--obstacle-mode full`、
  `--absorb-near-floor 0.08`）；楼梯两图按实测放宽支撑带（`surface-z-max` 1.80 / 0.95）、
  `--obstacle-mode surfaces` 且 `--obstacle-min-z` 抬高，避免把踏面变障碍；踏面 z 序列
  0.23/0.42/0.60/0.80/1.00（120%）与 0.12/0.21/0.32/0.42/0.50（s020x170）见 `evidence/*/map_meta.json`。
- 起点补盲：四图均 `--fill-start 0,0`（新增格 47/47/36/64），保证起点有支撑。

## 3. 登记与默认值

- `data/maps/registry.json`：**5 → 9 条**（新增上述四条 v1，`frame=map`，sha/面数实填；
  `registry.template.json` 未动）。前后快照与 diff：`registry/registry_before.json`、
  `registry/registry_after.json`、`registry/registry.diff.txt`；9/9 路径与 sha 复核
  `registry/registry_resolution.txt` 全 OK。
- `mode_sim_hdl.launch` / `m2_hdl.launch` / `lite3_localization/hdl_localization.launch` 的
  `<arg name="map_name"/>` **仍无默认值**（`evidence/hdl_default_grep.txt`）。

## 4. place 读数（沿用采集 manifest 原值，不重跑、不宣称 PASS）

| map_id | hdl_hz | 中位 / p95 / max dxy (m) | signed dx / dy |
| --- | --- | --- | --- |
| m1_world_v2 | 8.21 | 0.1396 / 0.1759 / 0.1852 | +0.1309±0.0316 / +0.0176±0.0208 |
| m1_world | 9.97 | 0.0521 / 0.1268 / 0.1743 | +0.0516±0.0458 / +0.0053±0.0074 |
| nist_stairs_120_recol | 9.06 | 8.3255 / 10.4416 / 10.6186 | +4.4557±2.1873 / +5.1855±2.5224 |
| nist_stairs_120_s020x170_recol | 9.33 | 7.2225 / 11.8143 / 12.0606 | +6.4587±3.2043 / −1.2542±2.3426 |

说明：支撑面图用于 v8 support/导航面，**不是** HDL 的 `globalmap_pcd`；读数原样取自
`collections/*/manifest.json` 的 `consumers.hdl_place`（逐图副本见 `evidence/<id>/place_reading.json`）。

## 5. 边界

- 未用 `--allow-identity-frame`；未改公共 schema/configs/`m2_mapping.launch`/世界文件/构建 profile；
  未动真机地图；bag 仍外置；未设 HDL 默认；未宣称达标/出口达成；只 commit 不 push。
- 首轮正式生成曾因本卡驱动脚本 `shift` 位错报 rc=2（工具未执行、registry 未写），修正后重跑四份 rc=0；
  这是驱动封装笔误，非工具缺陷（`evidence/generation_rc.txt` 为修正后读数；该次失败输出已被重跑覆盖，未留独立原件——L1 N3 记录）。

## 6. 目录

```
tool_and_test.diff.txt              工具+测试改动面
legacy_transform_baseline.json      改动前 4 段输出基线
legacy_transform_after.json         改动后对照（all_bitwise_equal=true）
try/                                正式落盘前的参数试转（map JSON 与正式件逐字节相同；try 的 app 未传 world 注入，world 为空）
evidence/<map_id>/                  command.txt / stdout.txt / stderr.txt / map_meta.json / place_reading.json
evidence/tests.log                  16 tests OK
evidence/hdl_default_grep.txt       map_name 无默认的证据
evidence/generation_rc.txt          四份正式生成 rc=0
registry/                           before/after/diff/9-9 复核
```
