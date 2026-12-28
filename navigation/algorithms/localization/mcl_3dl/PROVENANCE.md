# PROVENANCE · mcl_3dl

- Upstream: `https://github.com/at-wat/mcl_3dl` tag `0.7.0` (`2b66b5dbdf63b18261b65ccb4e87aef8fd3cc611`)
- Tarball SHA256: `9393a46d6a160f9b0fc22b4598651ea447f53349456eadb46d861572552d883c`
- License: BSD (see `LICENSE` in this directory)
- Import: in-tree copy of the 0.7.0 source tree (CI metadata and codecov config excluded).
- Local adaptation: removed the `tf2_sensor_msgs` dependency and replaced the single
  `tf2::doTransform(PointCloud2)` call with a local tf2-based x/y/z transform
  (`transformPointCloudTF` in `src/mcl_3dl.cpp`), because the pinned builder image
  does not ship `ros-noetic-tf2-sensor-msgs`. No algorithm/parameter semantics changed.
- Boundary: real-robot/ARM not verified; simulation only.

- 2026-12-28 · 提交 54b596ef 调整 `CMakeLists.txt`，Lite3 包不再安装仅含测试和 RViz 演示的 launch 和 config，节点构建不变。
