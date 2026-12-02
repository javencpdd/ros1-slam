#include <gtest/gtest.h>

#include "../src/footprint_sweep.h"

namespace {

geometry_msgs::Point point(double x, double y) {
  geometry_msgs::Point result;
  result.x = x;
  result.y = y;
  return result;
}

TEST(PlanarFootprintSweep, RejectsExactCellBoundaryContact) {
  costmap_2d::Costmap2D map(9, 9, 0.25, 0.0, 0.0, costmap_2d::FREE_SPACE);
  map.setCost(4, 4, costmap_2d::LETHAL_OBSTACLE);
  using navigation_global_planar::clearSegment;
  EXPECT_FALSE(clearSegment(map, point(0.875, 1.375), point(1.625, 1.375), 0.125));
  EXPECT_FALSE(clearSegment(map, point(1.375, 0.875), point(1.375, 1.625), 0.125));
  EXPECT_TRUE(clearSegment(map, point(0.875, 1.376), point(1.625, 1.376), 0.125));
  EXPECT_FALSE(clearSegment(map, point(0.875, 1.376), point(1.625, 1.376), 0.126));
}

TEST(PlanarFootprintSweep, RejectsUnknownCellsAndOutOfMapFootprint) {
  costmap_2d::Costmap2D map(9, 9, 0.25, 0.0, 0.0, costmap_2d::FREE_SPACE);
  map.setCost(4, 4, costmap_2d::NO_INFORMATION);
  using navigation_global_planar::clearSegment;
  EXPECT_FALSE(clearSegment(map, point(0.875, 1.375), point(1.625, 1.375), 0.125));
  EXPECT_FALSE(clearSegment(map, point(0.1, 1.5), point(1.625, 1.5), 0.125));
}

}  // namespace

int main(int argc, char** argv) {
  testing::InitGoogleTest(&argc, argv);
  return RUN_ALL_TESTS();
}
