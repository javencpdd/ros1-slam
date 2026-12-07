# data/third_party_profiles · 第三方雷达扫描表（数据面）

> R4-07I-2 自 `subprojects/simulation/ws/src/Mid360_simulation_plugin/livox_laser_simulation/scan_mode/` 迁入。
> 文件名保持型号名不变；`livox_laser_planar.urdf.xacro` / `model.sdf` 仍写 `<csv_file_name>mid360-real-centr.csv</csv_file_name>`。

| 文件 | 字节 |
| --- | --- |
| `mid360-real-centr.csv` | 25,399,988 |
| `avia.csv` | 33,903,403 |
| `horizon.csv` | 33,902,843 |
| `mid40.csv` | 12,866,992 |
| `mid70.csv` | 12,866,693 |
| `tele.csv` | 33,901,106 |
| 合计 | **152,841,025** |

消费方式：
- 源码/构建期：`.../livox_laser_simulation/scan_mode` 是指向本目录的相对符号链接，插件经 xacro 文件名读取。
- 运行期：插件搜索顺序为 `LIVOX_LASER_SIM_SCAN_DIR` → 已安装包 `share/scan_mode` → 编译期 `__FILE__` 回退；安装时 `scripts/build/target_workspace.py` 会把外部符号链接物化为真实文件（R4-07I-2）。
- 校验：`sha256sum data/third_party_profiles/*.csv` 应与迁移前一致（见专题证据 `evidence_i2/`）。