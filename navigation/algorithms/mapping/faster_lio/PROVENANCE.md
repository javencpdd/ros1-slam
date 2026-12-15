# PROVENANCE · faster_lio（内迁上游树，落位 algorithms/mapping）

> 最新更新时间：2026-12-15 CST。本件是本目录唯一的可复核性载体：上游元数据、补丁清单、
> 逐件 sha256 表三者缺一不可。除 §2 登记的补丁外，其余文件与迁入前基准同字节。

## 0. 为什么在这个落位

- 2026-12-15 主理人裁定：faster_lio 是**在用的建图算法本体**，与 `super_lio/` 同构，落位
  `navigation/algorithms/mapping/faster_lio/`，不再作为仓外第三方存档（迁出自
  `/home/jack/ros1-slam-archive/third_party/navigation/vendored/10_slam/faster_lio`）。
- 历史：该树 2026-12-07 随 R4-07I-2 自 `ws/src/10_slam/faster_lio` 同字节迁入 vendored；
  2026-12-14 整棵 vendored 外置；2026-12-15 T-20261215-01 内迁回仓内算法层。
- 适配启动面仍在 `../faster_lio_adapter/`（机器参数在 `robots/lite3_bringup/config/mapping/`）。

## 1. 上游元数据

- 上游：Faster-LIO（RA-L 2022）ROS1 工程；package 版本 0.0.0，许可 BSD
  （`package.xml`；与件内 `LICENSE` 的冲突见 R616 G1，未改）。
- 本仓导入提交：`f09a2ccd` 起的初始化快照链。
- 迁移：R4-07I-2 同字节迁入 vendored；T-20261215-01 迁入本目录，迁移前后 81 个文件
  （含本件）逐件 sha256 相等——证据见专题 `00_v9.1_FASTERLIO_MIGRATION_2026-12-15/`。
- 仓内字节保真：主仓 `core.autocrlf=input` 会把 4 个 CRLF 文件在入库时转 LF，故新增目录级
  `.gitattributes`（仅 `* -text`）；仓内 blob 与迁移前逐件 sha256 复核 80/80 相等（本件按 T-01 重写，
  不入该比对）。
- 包内 `thirdparty/livox_ros_driver` 与 `doc/` 随包保留，不单独改字节。

## 2. 补丁清单

- `61cc5fe9`（R4-01C）：C16 curvature 去畸变时间归零（`src/pointcloud_preprocess.cc`），属仿真适配，单独登记。
- `fac341f2` / `d26c7fa1`：PCD 存盘路径可配置（faster-lio 存盘路径为唯一许可的上游改动例外，见 `note/04`）。
- `a9654d58`：C13＝乙 自遮挡盒（随 R4-07I 裁决登记）。
- `4cd26c36`：清理误入库构建缓存/备份。
- 本卡（T-20261215-01）**未新增任何补丁**：迁移仅为位置变更，字节逐件相等。

## 3. 逐件 sha256（相对本目录；不含本件。`find . -type f ! -name PROVENANCE.md | sort | xargs sha256sum` 复算）

```text
e2f2556c1b84fe9577715aa66bfc4f2e1f998ba192b38c9a42e3d0a52706e7c6  ./app/CMakeLists.txt
10f1fc23ce03e52941fa1efba3d893261d0e48b12dcf69579a942bc19ab3d047  ./app/run_mapping_offline.cc
bc3ffbca565610c8e179c6938bff0efdb4f6187b2393aaf7782222912e840533  ./app/run_mapping_online.cc
5a137042510d6d0ce1c877544dfb0e8957e2665439b81f379b8a0e804a04a281  ./.clang-format
594d22759c83aae0b919288a17ae70ef0a08008705f01696ec3766b5539d9615  ./cmake/FindGlog.cmake
41586773da64f19fd4fba96bd30cb7f3b08b6e1d526c3c90f797ab9634973881  ./CMakeLists.txt
19ed41fb9602f52c46384798c55c3402d5c1881221b31b1e14812415f74b16f4  ./cmake/packages.cmake
8e3cf4677918c959f7a613dce86149681d2ecda22f9aebcf17fc8c785cf11ccf  ./config/avia.yaml
b4e25ddd0b2e412155713e2ff4582121fa7e9ff16d56c080cc023af2079e428a  ./config/c16.yaml
7b2b05f1655e52977682a56a5151eb4c6b6b50b04b7f68f7e6f9d58023a7053f  ./config/horizon.yaml
9c4378ee0edafad703545b8331f667d2780a142915c9b1b85f3cacd050f84eed  ./config/ouster64.yaml
23564b41d9d599f684f08dedf75d8f2fade3f489f8e4f8e7ee7d486bb46a8c34  ./config/velodyne_liosam.yaml
99943afa7521066777a3ec675bc7e456158d6a2ebfb09e9edb314e83208fef0b  ./config/velodyne_ulhk.yaml
a3b74d4be541d8cd52a8a1fc00bbe19ff2b6b693b6948c2761e05466d30b710c  ./config/velodyne_utbm.yaml
adc41b46e7c97ddc4a8527453ca6a8bafc81276da95195d6bd179e8beb534857  ./config/velodyne.yaml
2ca832bd4ffae37693b6a3928d85b8e923f7b518c95a2d069ac1ca7095a90ab3  ./doc/.DS_Store
bce8cefd7545f5889265f6c90cf4fbad7088a0bb2acf2ca9349b38824f7ee7d3  ./doc/faster-lio-nclt.png
1796f6983d8e6f19165ab02f28a13e6e345a34c630b94609e3aed22bf7aac9a6  ./doc/faster-lio.pdf
549185091d3fc21bdf307540b16e13d2f295aeda55b6178a073ebea9a5788699  ./doc/fps-fasterlio.png
1322f7c1074ef85e4cce084e282d69057f5244c0b7734e879a4dea88e503b1b8  ./docker/condarc
91109f5946a2deab2201a33805695946abbf24593bed9ae3fa7f1f5adc3ab430  ./docker/docker-compose.yml
9b8797d3a0324a888121a54186023bb1bb958597045090c15b74f03a401236f7  ./docker/Dockerfile
713e68a75af0759b17ba48105ba9878c3a76ab35fb193725a2339839dbfff960  ./docker/.env
fa99e1a43858275f675c58033d086befde64fd729c11f501fb70deb8ebf7d4d5  ./docker/ros_entrypoint.sh
0db3a8471717c69a3085d3d03c80f3d99fa8a9c3d51acd45635b219c5d54e79f  ./.gitignore
b49af5f9cf0ae0f0f2f251d212bfba8d0f2e08add6401a48e40eee2eab98b18a  ./include/common_lib.h
8ebf00cbf77f24409a24a55a011b624fe639fb4f236ae279f533eae9ff435385  ./include/IKFoM_toolkit/esekfom/esekfom.hpp
c215df8831a7b7cd7a8f15d681b22a6ceac11ea4c0e08b6c4df1052905a803bb  ./include/IKFoM_toolkit/esekfom/util.hpp
f3cf979731c598c7c49d14ff2a6fa6970d10576ff91143faf3ed4fabfdd99262  ./include/IKFoM_toolkit/mtk/build_manifold.hpp
c09cc529b13b8550e243450b1069046add1e290ff960eb3cdfcc12345952506a  ./include/IKFoM_toolkit/mtk/src/mtkmath.hpp
a9d8c5a1d655a76720a461521a36b99b2f8409f39c18bfad4123b2dabb1e4a75  ./include/IKFoM_toolkit/mtk/src/SubManifold.hpp
d55b33337366a2e95d078ac76c6688dc0c651c9283f1c78cf3d5fbe8de101d74  ./include/IKFoM_toolkit/mtk/src/vectview.hpp
52f6af4c88191e229a6fb1f59c2e57653a7c03d7ac8bffc408a870c39459fea3  ./include/IKFoM_toolkit/mtk/startIdx.hpp
50b26912c62f8342ccce6888082aee4d3f0765222c1c009a63353ae71f1b4100  ./include/IKFoM_toolkit/mtk/types/S2.hpp
c252449164ce2283597a76727f9e79a799b0924f2757d1ca5a9905a91734b6bd  ./include/IKFoM_toolkit/mtk/types/SOn.hpp
ec36861c5c1ad55bc1d7abf56799bae5ce96e12f5730871d681673b76da67630  ./include/IKFoM_toolkit/mtk/types/vect.hpp
9bdf5cbf7e9bb3265a60531abdf602d7aab7d9a68012e21ad29ed66136524d9a  ./include/IKFoM_toolkit/mtk/types/wrapped_cv_mat.hpp
37a95efc279919a8d6c60843aba52fb7eac31a417a7988e9a6d176ffe63e350d  ./include/imu_processing.hpp
df81afadbc4badf23ca65da4c9c4541fd3b9e2d74fb87731e930b81da105c4b0  ./include/ivox3d/eigen_types.h
643414e5cd59a735f26485e3a75678f15d8f0f46f755b6346ecca8d1681b733a  ./include/ivox3d/hilbert.hpp
2bb52db120af8a7ecdcafaec98e42600d1d1e3b1a20d8abe43a9420f034e0eb7  ./include/ivox3d/ivox3d.h
1d2686b168e271f547f58913b6192a6183b7053cab38a7f474c4fa05a48c7ee9  ./include/ivox3d/ivox3d_node.hpp
1ba6f6cff943cdd037168a9a81f5f7a02ddb175cb615308497c427b6cdddf478  ./include/laser_mapping.h
0c7114abfd1f335c5fc309a01e35da6987d3706049781fa91a60fe69030c8165  ./include/options.h
c1eeb350b3a0a65a49eeb5a9a46da1d01cf261c8b3134480752311aebe2bf428  ./include/pointcloud_preprocess.h
554b13b7b00e198e86b0c091864ff98b44b775514f5e1aeb30437a3be24f74a5  ./include/so3_math.h
f2ee07fd4e5bdf60ae30382e02c2d526a0b8029c542f65eb4862c499900fa10d  ./include/use-ikfom.hpp
9c2176c9b1165b566abbd6865e494bea4b798062d90d3a1862df31ed0022a65e  ./include/utils.h
6fc1fd0213af15b8707c93f5b481770d1e979adb3c5c738569fbf3b31b68effb  ./launch/gdb_debug_example.launch
aad9bc45dfa3159e5ace573359d643a268536136a173a24753680485101f041f  ./launch/mapping_avia.launch
dddab4ec94f017357c7460e715474107ef3251ab34efa06abe639ec0019543e2  ./launch/mapping_c16.launch
6ca0f9580bdc9650889befb30e4ca6d7d967cf4fcb99cd9ba6ac0de789094d32  ./launch/mapping_horizon.launch
b6d9196781b5d87faf6fb8576ad34ee006596e9612e26b4498dad3b2bb221952  ./launch/mapping_ouster64.launch
a68290014f88457d425841f4b87e848458ab0640ebf6fec73451ff37984ea1b8  ./launch/mapping_velodyne.launch
6ff8680aa31101eff3892bcb834fe1751af94036dbc2664d5786b15134014011  ./launch/mapping_velodyne_liosam.launch
e920779377a670f64c847775ae191b1fa36afb92e70e432a00ebe971202988da  ./launch/mapping_velodyne_ulhk.launch
b765c7afcacdd1230b9eadb3fd29e2c9d3e7230a3bf4d5689b2480f338d97607  ./launch/mapping_velodyne_utbm.launch
8177f97513213526df2cf6184d8ff986c675afb514d4e68a404010521b880643  ./LICENSE
91b5397207076295c2b20273552b80267e258a749ae1a932dc00f48cfc31334f  ./msg/Pose6D.msg
fdd7850a9f53b2781df16d52b82c653ecf051acd8f8cb7b19283ec24d82e341f  ./package.xml
287dee999d7d5702d176bb0a0e5a37e712fde2d6f930ea70f1be8e1780923268  ./README.MD
bbca3028837eb36570af9345791991f2d59266a8f088cc89665fff7b489f7863  ./result/kdtree.ivox.xlsx
5d2935fd7624671078e48431648a20ca87f72a1d74113103064bca31c8132088  ./result/plot_bar_time_by_step.py
11263869a8e9c63bf0b13290d38f051346d7c2d55c5b88037f65f3c821bd5181  ./result/plot_nn.py
d964122f9085636715ba7ad365b203a567cc60a0add7c46eafaca6a6e947b138  ./result/plot_process_recall.py
9fa689e00e0eb766ff6d9fb9ab5b2ebc2ae5bb346b9aadaedad18752cdade827  ./result/plot_time.py
da8f4115c669388ef64be831b53b8d6054380e769a38a49258be5bb4efb18f17  ./result/plot_time_usage.py
c0f180f9b9d00f78f54583b9acac57e9d982b36fb2ae2c65f6173f35be14d606  ./result/rpe_odom.py
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  ./rviz_cfg/.gitignore
48227799d467a644b4130c6db2460a5cd624906220a27829fe5cfa096b09a01b  ./rviz_cfg/loam_livox.rviz
085466538ebdbe232385d66a87d18bee40f1024a4757aad945cc1b86e07df01f  ./src/CMakeLists.txt
2082ab74807a9c857fc2d8250e7732d5810a897b023a3c30211a83a10ff5ce22  ./src/laser_mapping.cc
e1d6db300385e5ad257b2dab6d147c332e84164b5ac2d443883c1de7580c8042  ./src/options.cc
e1b7279baca671352702f607803af6e5fe2f4aaf422890ad3ef27d900297bd50  ./src/pointcloud_preprocess.cc
f7197f50cd23df653ec905a0f28ebbae01643b06351e39b8bb5ca1e062a5c733  ./src/utils.cc
379ed0e16898a60929db4ed916a02305118366493dec4dfe8d1013299572d610  ./thirdparty/livox_ros_driver/CMakeLists.txt
4616a88cf3f8b2d545ec1cfa223c6054d59dbdbd267c53fe9cef4f44c58ef2e1  ./thirdparty/livox_ros_driver/msg/CustomMsg.msg
b64b31a8edc8c8b3765d82b5d3ccd2d2e1f217b9525ef7007ab918674c619c59  ./thirdparty/livox_ros_driver/msg/CustomPoint.msg
a8fe15069933d7ea0d107c955443ee05dc2f1cda5104a394e06e9ce52e635a72  ./thirdparty/livox_ros_driver/package.xml
94f643f1edfaccb57d64b503c7c96f00dec64e8635c054bbaa33855d72c5822d  ./thirdparty/tbb-2018-source.tar.gz
```

共 80 件（上游树＋历史补丁）。本件 `PROVENANCE.md` 与 `.gitattributes`（换行保真）为登记文件，不在表内。
