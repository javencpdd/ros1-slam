#pragma once

#include <algorithm>
#include <cmath>

#include <costmap_2d/cost_values.h>
#include <costmap_2d/costmap_2d.h>
#include <geometry_msgs/Point.h>

namespace navigation_global_planar {

inline bool withinClearance(const geometry_msgs::Point& a, const geometry_msgs::Point& b,
                     double left, double bottom, double size, double radius) {
  const double right = left + size, top = bottom + size;
  const double dx = b.x - a.x, dy = b.y - a.y;
  double lower = 0.0, upper = 1.0;
  const auto clip = [&lower, &upper](double p, double delta, double lo, double hi) {
    if (delta == 0.0) {
      return lo <= p && p <= hi;
    }
    const double first = (lo - p) / delta;
    const double second = (hi - p) / delta;
    lower = std::max(lower, std::min(first, second));
    upper = std::min(upper, std::max(first, second));
    return lower <= upper;
  };
  if (clip(a.x, dx, left, right) && clip(a.y, dy, bottom, top)) {
    return true;
  }
  for (const auto& end : {a, b}) {
    if (std::hypot(end.x - std::min(right, std::max(left, end.x)),
                   end.y - std::min(top, std::max(bottom, end.y))) <= radius) {
      return true;
    }
  }
  const double length_squared = dx * dx + dy * dy;
  if (length_squared == 0.0) {
    return false;
  }
  for (double x : {left, right}) {
    for (double y : {bottom, top}) {
      const double projection = ((x - a.x) * dx + (y - a.y) * dy) / length_squared;
      if (0.0 <= projection && projection <= 1.0 &&
          std::hypot(x - a.x - projection * dx, y - a.y - projection * dy) <= radius) {
        return true;
      }
    }
  }
  return false;
}

inline bool clearSegment(const costmap_2d::Costmap2D& map, const geometry_msgs::Point& a,
                  const geometry_msgs::Point& b, double radius) {
  unsigned int start_x, start_y, end_x, end_y;
  if (!map.worldToMap(std::min(a.x, b.x) - radius, std::min(a.y, b.y) - radius,
                     start_x, start_y) ||
      !map.worldToMap(std::max(a.x, b.x) + radius, std::max(a.y, b.y) + radius, end_x, end_y)) {
    return false;  // The complete footprint must fit inside observed map bounds.
  }
  // An exact lower grid boundary indexes the cell after it. Retain the
  // adjacent cell for the precise contact check, including tangency.
  start_x = start_x > 0 ? start_x - 1 : 0;
  start_y = start_y > 0 ? start_y - 1 : 0;
  end_x = std::min(end_x + 1, map.getSizeInCellsX() - 1);
  end_y = std::min(end_y + 1, map.getSizeInCellsY() - 1);
  const double size = map.getResolution();
  for (unsigned int y = start_y; y <= end_y; ++y) {
    for (unsigned int x = start_x; x <= end_x; ++x) {
      if (map.getCost(x, y) >= costmap_2d::LETHAL_OBSTACLE &&
          withinClearance(a, b, map.getOriginX() + x * size, map.getOriginY() + y * size,
                          size, radius)) {
        return false;
      }
    }
  }
  return true;
}

}  // namespace navigation_global_planar
