# lite3_drivers · 来源与补丁

- 本包为**项目侧壳包**（非上游第三方原件）：组织传感器起链与仿真消息适配，不实现 SLAM/底盘算法。
- package 版本 0.1.0，许可 Proprietary。
- 关键补丁：`72002831` 补安装规则（安装态建图链首次跑通）；此前各提交为本仓自研演进。
- 迁移：R4-07I-1 按裁决自 `ws/src/00_drivers/lite3_drivers` 同字节迁入
  `navigation/robots/drivers/lite3_drivers`；本文件为唯一新增件。