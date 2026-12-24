// ROS-free 3D arrival criterion shared by WaitArrival and host tests.
// The XY radius and vertical radius are independent so a goal directly below
// or above the robot can never count as reached on matching plan coordinates.
#ifndef NAV_BT_ARRIVAL_GEOMETRY_HPP
#define NAV_BT_ARRIVAL_GEOMETRY_HPP

#include <cmath>

namespace nav_bt
{

inline double arrival_distance_m(double dx, double dy, double dz)
{
  return std::sqrt(dx * dx + dy * dy + dz * dz);
}

inline bool arrival_reached(double dx, double dy, double dz,
                            double xy_tolerance_m, double z_tolerance_m)
{
  if (!std::isfinite(dx) || !std::isfinite(dy) || !std::isfinite(dz) ||
      !std::isfinite(xy_tolerance_m) || !std::isfinite(z_tolerance_m) ||
      xy_tolerance_m < 0.0 || z_tolerance_m < 0.0)
    return false;
  return std::hypot(dx, dy) <= xy_tolerance_m &&
         std::fabs(dz) <= z_tolerance_m;
}

}  // namespace nav_bt

#endif  // NAV_BT_ARRIVAL_GEOMETRY_HPP
