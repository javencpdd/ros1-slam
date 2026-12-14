# 反控原始读数（C 项）

| 文件 | 组 | 移出包 | 闭包差异 | smoke | 恢复 |
| --- | --- | --- | --- | --- | --- |
| `control_lslidar.txt` | 1 | lslidar_driver, lslidar_msgs | 无 | PASS 10/0 | sha=备份 041ecff7… |
| `control_elevation.txt` | 2 | elevation_mapping | x86 45→41（连带 kindr/kindr_ros/message_logger） | PASS 10/0 | 同上 |
| `control_kindr_rviz_round1.txt` | 3 首跑 | kindr_rviz_plugins | 无 | FAIL A④ 0.2579 | 同上 |
| `control_kindr_rviz.txt` | 3 复跑 | kindr_rviz_plugins | 无 | FAIL A④ 0.2591 | 同上 |

说明：`profiles.json` 只作用于 plan/build，不改已安装代际的运行；smoke 在此是运行态敏感度检查，
闭包差异才是判据。组 3 两次红均为 `/cloud_registered` 飞点（drift 正常），与移出变量无因果，
按诊断纪律单列，不据此给"在用/可删"结论。判读详见 `../D_vendored_disposition.md`。
