# 事项 B · z_min/z_max 去硬编码方案（只出方案，不改判据）

> 2026-12-14，T-20261214-04 B 项。**本件不落地代码**：不改 `classify_surfaces`、不改
> `score_against_truth`、不动 `map_from_pcd.py`。独立执行卡按本方案施工并走 L1。

## 1. 现状与问题

- `navigation/platform/nav_platform/regression/gazebo3d_mapping.py`：
  - `build_map_from_points(..., surface_z_min=-0.06, surface_z_max=1.05)` 默认值写死；
  - `classify_surfaces(..., z_min, z_max)` 对 `z_reference` 越界判 `z_out_of_band` 丢弃；
  - 同两值还用于 `refined_surface_obstacles` 与 `full_cloud_obstacles` 的默认带
    （`band = (surface_z_min+0.10, surface_z_max+1.45)`）。
- 语义：这是**面分类（合法地面高度范围）**，不是噪声滤波；`elevation.mapping_pipeline`
  的体素/z_tol/min_cells 去噪在它之前已完成。
- 风险（2026-12-13/14 实证）：新几何最高踏面 1.03（e2e 1.022）距 `surface_z_max=1.05`
  余量仅 0.028 m；换世界/换缩放即失效，且失败表现是"顶面被丢弃"而非报错。
- `w3_elevation_node` 的 -2.0/2.0 是直方图分箱范围（跨帧固定语义），与本问题无关，不动。

## 2. 派生方案（推荐：地面相对带 + 声明几何高度）

把绝对带 `[z_min, z_max]` 换成**相对地面、上界由世界几何声明推导**的带：

```
floor_z = min({surface.z_reference})            # 观察值，去噪/合并后的最低面
band    = [floor_z - under_margin,              # under_margin 默认 0.06（与旧 -0.06 对齐）
           floor_z + height_ref + over_margin]  # over_margin 默认 0.10
height_ref = DAE 踏面顶 max × node_scale_z × sdf_z_scale   # 世界声明的最高可通行面
```

- **为什么不用评测真值**：`*_support.json` 是评分真值，拿来分类等于循环论证；`height_ref`
  从**世界资产**推导（DAE 顶点 × DAE 节点 scale × `model.sdf` 的 mesh scale），与
  T-20261214-02 的几何推导同源。NIST s020x170 实测：`1.745762 × 0.59 × 1.0 = 1.03`。
- **无楼梯世界**：`height_ref` 退化为机器配置值（默认 `sensor_mount_z + 0.85` 或直接给
  `max_surface_height_m`），由 world/machine 配置声明，不在代码里写常量。
- **下界为何保留相对小余量**：地下异常点仍要挡；`floor_z` 由观察得到，`-0.06` 语义从
  "世界原点下 6 cm" 变为"地面下 6 cm"，跨原点平移/重建图不变。
- **可配置面**（建议 CLI/参数，默认保持旧行为以零回归）：
  `--z-band {absolute,floor_relative}`（默认 `absolute`）、`--z-band-height-m`、
  `--z-band-under-m`（0.06）、`--z-band-over-m`（0.10）。`floor_relative` 模式把实际
  `band` 与 `floor_z` 写进 `info`，便于证据追溯。

## 3. 与 `z_align` / `absorb_near_floor_m` 的配合

- 现顺序：`classify_surfaces` → 近地吸收 → 连通分量 → `z_align`（把最低面平移为 0）。
- 相对带在**分类时**使用观察地面 `floor_z`，与是否 `z_align` 无关；`z_align` 之后各面
  相对高度不变，故分类结果不受平移影响。
- 近地吸收阈值（默认 0 关闭；调用方传 0.08）保持"相对地面"语义不变；相对带的下界
  （-0.06）小于吸收阈值，二者不冲突：地面下 0.06~0 的面先被带内接受，再由吸收并入地面。
- **不允许**把下界一起取消（=只留上界的"去掉地面基准"）；`floor_z` 必须来自观察或声明，
  不得改为常数 0。

## 4. 判据不变下的验证法（独立卡执行清单）

1. **单测零回归**：`test_gazebo3d_mapping` 9 例全过；其中 `z_align_absorb_cells...`
   在 `floor_relative` 模式下断言 supported levels 不变（0/0.20）、近地碎片仍被吸收。
2. **新增 3 例护栏（只在新模式）**：
   - 正例：地面 -0.01、踏面 0.20/0.40，`height_ref=0.45` → 全部 supported；
   - 反例（旧几何错声明）：`height_ref=0.30` → 0.40 面被 `z_out_of_band`，证明高度声明
     不是装饰；
   - 相对性：整图 z 平移 +2 m → 分类结果逐面相同（旧绝对带会全灭）。
3. **e2e 复算**：用 T-20261214-05 证据里的 `e2e_newgeom/generated_support.json` 与
   新真值 `nist_stairs_120_s020x170_support.json`：`matched_truth=6`、
   `level_max_error_m=0.015272 ≤0.04` 不变；`info.rejected_surfaces` 为空。
4. **A/B 反控**：同一生成物用 `height_ref=0.89`（旧几何）→ 顶面被拒（`z_out_of_band`），
   证明派生带确实在区分几何；恢复正确 `height_ref=1.03` → 6/6。
5. **obstacle 带**：`refined_surface_obstacles`/`full_cloud_obstacles` 改为消费同一
   `band`（当前 `surface_z_min+0.10 / surface_z_max+1.45` 口径）；在 e2e 上对比障碍盒数量
   与 A④ 飞点读数，差异需解释（预期不变或仅贴地盒边界平移）。
6. **不改评分**：`score_against_truth` 的 `xy_tolerance=0.25 / z_tolerance=0.04` 一字不动；
   验证只看匹配读数，不放宽容差。

## 5. 边界

- 独立卡施工范围：`gazebo3d_mapping.py` 的 z 带参数化与 `info` 读数、对应单测；
  `map_from_pcd.py`（生产 mapgen CLI）是否采用同一 helper 由该卡再报，不在本方案内。
- 不动 `elevation.py`（第三方）、不动 `w3_elevation_node`、不动真值/评分函数。
- 默认值保持 `absolute`，直到新卡给出 e2e＋反控读数并经 L1 后才可切默认。
