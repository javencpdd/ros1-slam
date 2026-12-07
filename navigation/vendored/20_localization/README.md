# 20_localization · 定位第三方原件

> R4-07I-2 自 `ws/src/20_localization/` 同字节迁入。

| 包 | 版本 | 许可 | 补丁 |
| --- | --- | --- | --- |
| `hdl_localization` | 0.0.0 | BSD | b08d5995、28a75e26（输入护栏/互斥与空指针修复）；R4-07I-2 launch 增 `globalmap_pcd` 参数 |
| `hdl_global_localization` | 0.0.0 | BSD | 无 |
| `fast_gicp` | 0.0.0 | BSD | 无；`thirdparty/{Sophus,nvbio}` 随包保留 |
| `ndt_omp` | 0.0.0 | BSD | 无 |

地图实物在 `data/maps/hdl_localization_map.pcd`；`hdl_localization/data/map.pcd` 为指向数据面的相对指针。
明细见各包 `PROVENANCE.md`。