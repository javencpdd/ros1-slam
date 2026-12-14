# PROVENANCE · super_lio（同字节第三方原件，落位 algorithms/mapping）

> 最新更新时间：2026-12-14 CST。本件是本目录唯一的可复核性载体：上游元数据、逐件 sha256 表、
> 补丁清单三者缺一不可。**除 §2 标注「已改」的两件外**，其余文件均与上游同字节
> （`diff -r` 仅这两件有差异）。

## 0. 为什么在 algorithms/mapping 而不在 vendored

- 主理人 2026-12-14 裁定：Super-LIO 是**在用的建图算法**，不作第三方存档，落位
  `navigation/algorithms/mapping/super_lio/`（与 `faster_lio_adapter`、`pcd2grid` 同层）。
- 合规依据：`navigation/maps/navigation_maps_service/README.md` 明写「建图算法归
  `navigation/algorithms/mapping`」；`navigation/vendored/` 的「第三方原件只做同字节 git mv」
  条款对本落位不字面适用，故可复核性由本 PROVENANCE 单独承担（见 §2）。

## 1. 上游元数据

| 项 | 值 |
| --- | --- |
| 上游 URL | https://github.com/Liansheng-Wang/Super-LIO.git |
| 分支 | `ros1` |
| commit | `60b57aaac8dc397f80c56364e7ccb008c300cc29`（2026-06-12 "fix: avoid NaN in RightJacobianSO3. Fixes #28"） |
| 许可 | **GPLv3**（`LICENSE` 原文随包；`src/basic/package.xml:9`、`src/super_lio/package.xml:7` 均 `<license>GPLv3</license>`） |
| 导入日期 | 2026-12-14 |
| 导入方式 | `rsync -a --exclude='.git'`；保留上游 `src/` 折叠层；导入后 `diff -r --exclude=.git` **0 差异** |
| 文件数 | 67 个上游文件（不含 `.git`；含 docs 三图、`.gitignore` 三处与空目录占位）＋本件＋`.gitattributes`＝69 |
| 包 | `src/basic`（`project(basic)`，只出库）、`src/super_lio`（`project(super_lio)`，出 `super_lio_node`/`relocation_node` 与消息） |

**同层硬约束**：`src/super_lio/CMakeLists.txt:17-28` 以 `find_package(catkin REQUIRED
COMPONENTS … basic …)` 按包名解析 ⇒ `basic` 与 `super_lio` 必须同层可见且保持原名；只导入
`super_lio` 会在配置阶段失败。`basic` 名字过于通用，改名属另一次裁定，本卡未动。

## 2. 补丁清单

**2 条（T-20261214-07）**：上游 commit `60b57aa` 之外的项目补丁如下；除这两件外其余文件同字节。

- `1ba452dd`（T-20261214-07）：`src/super_lio/package.xml` —— 增
  `<build_depend>basic</build_depend>` / `<run_depend>basic</run_depend>`。原因：
  `CMakeLists.txt` 的 `find_package(catkin COMPONENTS … basic …)` 按包名解析，未声明包级依赖时
  catkin 不保证 basic 先就绪（多包并行 -j4 下暴露）。
- `1ba452dd`（T-20261214-07）：`src/super_lio/CMakeLists.txt` —— 在 `add_library(lio …)` 后增
  `add_dependencies(lio ${PROJECT_NAME}_generate_messages_cpp ${catkin_EXPORTED_TARGETS})`。
  原因：上游按单包串行编写，`lio` 会早于 `super_lio_generate_messages_cpp` 编译，
  `src/ros/ROSWrapper.cpp:3` 找不到生成的 `super_lio/CloudPose.h`（lite3 全量 -j4 实测 fatal）。

非上游新增件（登记）：
- `PROVENANCE.md`（本件）；
- `.gitattributes`：仅一条 `src/basic/include/basic/alias.h -text` —— 上游该件为 CRLF，
  本仓 git `core.autocrlf=input` 会在入库时转 LF；用目录级属性禁止转换以保住"仓内 blob＝上游字节"。
  除换行属性外不含任何改动，不触及上游语义。

已知但**未在本卡实施**的适配点（后续执行卡按「能 yaml 不补丁」处理，改原件前必须回填本节）：
- `src/super_lio/src/lio/params.cpp:35` 的 `g_gravity_norm = 9.7946` 是源码常量，
  仿真需 9.81；要么参数化、要么打补丁，二者都须在本节登记。
- `/rslidar_points` → velodyne 点布局的 `relay_*.py` 属接缝，放算法适配包（如
  `faster_lio_adapter` 的接缝目录）或后续 `super_lio_adapter`，不入本树。
- 仿真运行所需的 `lidar_type`/`blind`/`maxrange`/`save_map` 等有参数口
  （`src/super_lio/src/ros/ROSWrapper.cpp:13-37`），走壳包 yaml，不改上游。

## 3. 逐件 sha256（相对本目录；`find . -type f | sort | xargs sha256sum` 可复算）

```text
722fbf1cd77bd239cbb227fe8f6ce35dfcb5c093315775cc875ccb8a36a24203  ./docs/datasets_compressed.png
a4c017e98fa409f6b06977a2b18a68fd7e0f239e78cb86b1f4e1561f47d23366  ./docs/device.png
7b793c89214c76c52ee79f4b55ef82c05520fb03190a6db90880b2279e5b88a8  ./docs/system_overview.png
3fdada0300c1863bc5b853dc3aa10662813f99d8094183ddba5f8320875b8dc4  ./.gitignore
3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986  ./LICENSE
cb8687f8b161157f49ef72870e32336b937c674f65a4b3d36fa4a9d380cffda3  ./README.md
28573e1e8ace87efb63970a0359801eb0000170699d1deea622eceb62cd544c1  ./src/basic/CMakeLists.txt
c903a56b36b1b1fd0eb6761491566394cb461d5c8a466a1e68bee9c7667e75c2  ./src/basic/include/basic/alias.h
5b7a4f5cf2d16f25274070580da5145ab89da08dee2784ed1b00fa356faf2a1d  ./src/basic/include/basic/buffer/LatestOnlyBuffer.hpp
3789bfe5d656fb363a636c202828dfabc41be00a5af1ca81edd2234ff4bf550e  ./src/basic/include/basic/buffer/MultiSourceLatestBuffer.hpp
c805765ead99844d54b83713cd8117fea1a7914a8c9caaedfaf3ea55d37c525a  ./src/basic/include/basic/buffer/RingBuffer.hpp
55dff9951b454fa2c429effba14759ec6dee41948f4c3c16647dd0fb5b994ef5  ./src/basic/include/basic/ds.h
6a5009392743a3f7f5ab7a5b54a47a536bc40160c8ac2cc69682a817c090bbbf  ./src/basic/include/basic/logs.h
4f8dee6c0215bde6826806568e0e469ed267a8c7de70d7f2875fc8fcf58dbedc  ./src/basic/include/basic/Manifold.h
dfd0e2d900281bbd43c45f4ffcc23a53631400b90f99990353d9d21cb1a4b387  ./src/basic/include/basic/math.h
b9fa5706b673fa55bd24fe0d124724a62ea63607f801ba69b16e6985499b1ffe  ./src/basic/package.xml
1fc154f5ead855bb2ea29c324a3f75db002bec3c20e9e7a9b85f08fa38539890  ./src/basic/src/logs.cpp
b411e2ffaf37cdd7d475fb72c0d9349b6616bf19ca5452fee4f7edf8e2d04deb  ./src/basic/src/Manifold.cpp
47ae77c64f4d05f7f471d0c2032f52f985926b2eb1c8c2a71f8e78b08c33157d  ./src/super_lio/3rdparty/livox_ros_driver/CustomMsg.h
36b6f7f0a2545dd425779124429a17703b7f73a237f3f59777fcda68175aae78  ./src/super_lio/3rdparty/livox_ros_driver/CustomPoint.h
ec8051f9630096331350ab8685f809a70e68e59f8725997759fd3695bed83c36  ./src/super_lio/CMakeLists.txt
6f1b49bd94be73d81b02853ee19c41e12ba47384730633c278e555ac927f53c0  ./src/super_lio/config/hesai_XT16.yaml
a6d3f7e0b42c39025835762e2d85397d210b35d034d787d755b4d88f2387e07a  ./src/super_lio/config/livox_360.yaml
797c2b783715b63645429530e175160264b1451537fb862ed10385c8e0e69d7e  ./src/super_lio/config/M2DGR.yaml
ccafd53ef5ec1e3caa9e224e73a12ff20ab8f7638e60ac1bb62bf02b22174d23  ./src/super_lio/config/MCD_ATH.yaml
bf6900becbce22f5de0306ed100ddd8e77b286caaaefb2bf62e7dfb06c8735ea  ./src/super_lio/config/NCLT.yaml
e28ba0f4849689be60a7e3d979df87cd3dfa2e139fc90333068283d266566d3d  ./src/super_lio/config/NTU.yaml
6fc0dfa0e862ae164690be64a84ebc11ffcc93431cff59562c30046ae7425361  ./src/super_lio/config/r3live.yaml
61190c133fa54bc341ff5c2838c75b24ae78c9f5285925a41788f79e141405c6  ./src/super_lio/config/relocation.yaml
d7278662c763c7e87eaf4e7d90aa5489d06c9a8a82bfa334a9cea81f5f3960a4  ./src/super_lio/include/common/ds.h
5aa82b42495588f89d061e8fab43931c2de007309a2e1ad0cb5fa7557aa1b4ff  ./src/super_lio/include/common/timer.h
a6dd015dd219bd179bd87a81cbde45e277bf90a3baa1f06f10cce32528c2ca66  ./src/super_lio/include/lio/ESKF.h
1ba09590f5d277b12843ef139cbe216565fc0e9771b319e8f24c7d2bfedac082  ./src/super_lio/include/lio/params.h
c6235be1155afc53ffa110a6d26cf7c49eee4efe6bd8af4f18745e672a1c35aa  ./src/super_lio/include/lio/super_lio.h
4af49111ee77ca3c7c110e85c070fcac4a2c8c541a9b1de3b47b1c71ad0b3999  ./src/super_lio/include/lio/super_lio_reloc.h
0ad75b1da97a79b9420f79976df286fddd5bdc509aaa66e15f2a53f81e58c86f  ./src/super_lio/include/OctVoxMap/HKNN_list60_gem.h
e597422f5465c6b6071f845e1729d5561d2ccf0ea5c50db9d9baa18fccbc6d3e  ./src/super_lio/include/OctVoxMap/OctVoxMap.hpp
973f8ca8e448fc0d6ddea65cd9bcaa53c8beb712307aca4c422454efe2856e24  ./src/super_lio/include/OctVoxMap/output/.gitignore
db8e3a693a220f227207a8616c5dd68b7e6e3002025b4a31418d9bdf6df9f6b8  ./src/super_lio/include/OctVoxMap/tsl/robin_growth_policy.h
c68eb9cac91221246a2bc6edc63cee7bae382ae5b2d345f0af3216ae28dd397c  ./src/super_lio/include/OctVoxMap/tsl/robin_hash.h
ac6260e8070d1252fc993f3c95aefd0a52674cb5a1bad67539ead15b4614696b  ./src/super_lio/include/OctVoxMap/tsl/robin_hood.h
23bf96fe93dc5aea9b1e002d0df1cb91fa24cccbfa74ce0573f44bba865d20ab  ./src/super_lio/include/OctVoxMap/tsl/robin_map.h
1cfb73344b604c60cec68e21c67796945985f0924d79b145f151d717704c7f54  ./src/super_lio/include/OctVoxMap/tsl/robin_set.h
542f5437e1da0ea67de6615810bc53dc9cd636524dd348d0c82c15615491708e  ./src/super_lio/include/OctVoxMap/VoxelGridFilter.h
e7e686692c5a37f891b3f5e1df0bee1a7401492b1e3c1205e8c4dfd9e8cc77db  ./src/super_lio/include/ros/ROSWrapper.h
b0d8f7f4811d03e3d1de4ed53af452c84bc1607c53428f1f187fd7f71689cf31  ./src/super_lio/launch/hesai_XT16.launch
b4f2ff722c5904740616f5bf24781a87b994a75e1b201350b578284e1a5cecc7  ./src/super_lio/launch/Livox_mid360.launch
19608df5e9ced1610593c9c7f8753dd829dac6947300a34acd7f44d478b014c4  ./src/super_lio/launch/M2DGR.launch
b28213a5903745aea92e86b6f42a3dfc6a4e34e9c6bb1a4670658e978ffe2056  ./src/super_lio/launch/MCD_ATH.launch
407b0c409365b481afeec4b2f9400e3562a584bf06c79b8bf067c00fe808dd91  ./src/super_lio/launch/NCLT.launch
9b6bb60d3711614f63ed7d3066bd9460794118b39a1f6e0ca2d1a2f0a6542340  ./src/super_lio/launch/NTU.launch
318dcc346dccba8be3d61c83771d06b4d8a82cc86b1fe1467a8778d0e4958add  ./src/super_lio/launch/r3live.launch
2656c002a94bf92672b81a9cdabb2dad7cbc760e20f5f401f067e69e2670c9fe  ./src/super_lio/launch/relocation.launch
79e81fa3bb6452612511b469702f4078dbe849c35297b08933d3fca8eeacde64  ./src/super_lio/logs/.gitignore
0750030cefb7ddaf2d812edd741eb1f34490594b13390f4258a4b40988739f69  ./src/super_lio/map/.gitignore
832c006fb96af0e1aee159be995452c85bb18b12958cdaaac5e7dbea8f6b3216  ./src/super_lio/msg/CloudPose2.msg
9ce98afb8b7549817512011000e28eb5fc77133c721266ed69070a9efa57564d  ./src/super_lio/msg/CloudPose.msg
8e00845223be6f2ecefdee0c80516e91f6673ac5ec5c69e5f581bc516841346b  ./src/super_lio/package.xml
416404129fede3b054b388241cd44cddf8c2857ee2d330470b95960919504746  ./src/super_lio/rviz/lio.rviz
3c7fdfd1985fc317c70373eb0c6b737c8ea24a13eb3978690ead230d4df39611  ./src/super_lio/rviz/relocation.rviz
0075ff2003c81b56baf9029beb5de9c0cc33624d075a3fcd54d8eb5a66a80cd5  ./src/super_lio/src/apps/relocation_node.cpp
5633612e3df3d34744509d6b02dd4c0db396ee5dbcc57c10c0a042ef3f4238e6  ./src/super_lio/src/apps/super_lio_node.cpp
0687eeb508d1ecb791f16a9efce80338311ec70507bbb67d38982d8764bd1438  ./src/super_lio/src/lio/ESKF.cpp
afad0bb2126e7cc081cafec645d7f475281cef7ec9e2d97c5c420b248117b56f  ./src/super_lio/src/lio/params.cpp
2aab241ef0686c185e266b51486f90713acde369c4cf664da8595c9988236cb3  ./src/super_lio/src/lio/super_lio.cpp
ef1cea375df3749011717820af2164101c8f2bef1e0272f6262f8ba05f69c5ed  ./src/super_lio/src/lio/super_lio_reloc.cpp
c538a916c35431f2a49ee123e136ee627fe256e3d56db50432dd6216a23e3948  ./src/super_lio/src/ros/ROSWrapper.cpp
```

**「已改」标注**（T-20261214-07，见 §2）：本表两行为改后 sha —
`src/super_lio/CMakeLists.txt`（新 `ec8051f9…`，旧 `a52b1eae…`）、
`src/super_lio/package.xml`（新 `8e008452…`，旧 `aafeb9f2…`）；其余 65 件仍与上游同字节。

## 4. 重新核验命令

```bash
cd navigation/algorithms/mapping/super_lio
find . -type f -print0 | sort -z | xargs -0 sha256sum | diff - /tmp/superlio_sha.txt  # 若保留原件
diff -r --exclude=.git /home/jack/ros1-slam-archive/super_lio_minimal_2026-12-09/src/Super-LIO .
```
