#include <algorithm>
#include <cmath>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include <boost/thread/locks.hpp>
#include <costmap_2d/cost_values.h>
#include <costmap_2d/costmap_2d_ros.h>
#include <geometry_msgs/PoseStamped.h>
#include <nav_core/base_global_planner.h>
#include <nav_msgs/GetPlan.h>
#include <pluginlib/class_loader.hpp>
#include <ros/ros.h>
#include <ros/service_manager.h>
#include <xmlrpcpp/XmlRpcValue.h>
#include <tf2_ros/transform_listener.h>

namespace {

constexpr double kPlanarEpsilon = 1e-6;

bool validPlanarPose(const geometry_msgs::PoseStamped& pose, const std::string& frame) {
  const auto& point = pose.pose.position;
  const auto& q = pose.pose.orientation;
  const double norm = q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w;
  return pose.header.frame_id == frame && std::isfinite(point.x) && std::isfinite(point.y) &&
         std::abs(point.z) <= kPlanarEpsilon && std::abs(q.x) <= kPlanarEpsilon &&
         std::abs(q.y) <= kPlanarEpsilon && std::abs(norm - 1.0) <= 1e-4;
}

bool freeEndpoint(const costmap_2d::Costmap2D& map, const geometry_msgs::Point& point) {
  unsigned int x, y;
  return map.worldToMap(point.x, point.y, x, y) &&
         map.getCost(x, y) < costmap_2d::INSCRIBED_INFLATED_OBSTACLE;
}

bool withinClearance(const geometry_msgs::Point& a, const geometry_msgs::Point& b,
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

bool clearSegment(const costmap_2d::Costmap2D& map, const geometry_msgs::Point& a,
                  const geometry_msgs::Point& b, double radius) {
  unsigned int start_x, start_y, end_x, end_y;
  if (!map.worldToMap(std::min(a.x, b.x) - radius, std::min(a.y, b.y) - radius,
                     start_x, start_y) ||
      !map.worldToMap(std::max(a.x, b.x) + radius, std::max(a.y, b.y) + radius, end_x, end_y)) {
    return false;  // The complete footprint must fit inside observed map bounds.
  }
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

// Both Noetic plugins modify cells during makePlan. The host holds the map
// lock and restores original occupancy before validating or returning a path.
class CostmapSnapshot {
 public:
  explicit CostmapSnapshot(costmap_2d::Costmap2D& map)
      : cells_(map.getCharMap()),
        baseline_(cells_, cells_ + static_cast<std::size_t>(map.getSizeInCellsX())
                                       * map.getSizeInCellsY()) {}
  ~CostmapSnapshot() { std::copy(baseline_.begin(), baseline_.end(), cells_); }

 private:
  unsigned char* cells_;
  std::vector<unsigned char> baseline_;
};

class PlanarPlanner {
 public:
  PlanarPlanner() : private_nh_("~"), listener_(tf_),
                    loader_("nav_core", "nav_core::BaseGlobalPlanner") {
    const auto name = private_nh_.param<std::string>("plugin", "global_planner/GlobalPlanner");
    if (name != "global_planner/GlobalPlanner" && name != "navfn/NavfnROS") {
      throw std::invalid_argument("E_PLAN_PLUGIN: plugin must be GlobalPlanner or NavfnROS");
    }
    configureUnknownPolicy();
    const double frequency = private_nh_.param("global_costmap/update_frequency", 5.0);
    if (!std::isfinite(frequency) || frequency <= 0.0) {
      throw std::invalid_argument("E_PLAN_COSTMAP: update_frequency must be positive");
    }
    // The host updates on the same ROS queue as map callbacks and GetPlan;
    // disable the wrapper's parallel update thread and its rate reconfigure.
    private_nh_.setParam("global_costmap/update_frequency", 0.0);
    private_nh_.setParam("planner/allow_unknown", false);
    costmap_ = std::make_unique<costmap_2d::Costmap2DROS>("global_costmap", tf_);
    if (!ros::ServiceManager::instance()->unadvertiseService(
            private_nh_.resolveName("global_costmap/set_parameters"))) {
      throw std::runtime_error("E_PLAN_COSTMAP: unable to retain update ownership");
    }
    planner_ = loader_.createInstance(name);
    planner_->initialize("planner", costmap_.get());
    // The plugins advertise their own GetPlan. Keep the host as the sole
    // request ingress, with the shared map lock and explicit path checks.
    const auto bypass = private_nh_.resolveName("planner/make_plan");
    if (!ros::ServiceManager::instance()->unadvertiseService(bypass)) {
      throw std::runtime_error("E_PLAN_PLUGIN_INTERFACE: unable to close unguarded service");
    }
    update_ = private_nh_.createTimer(ros::Duration(1.0 / frequency), &PlanarPlanner::update, this);
    service_ = private_nh_.advertiseService("make_plan", &PlanarPlanner::makePlan, this);
    ROS_INFO_STREAM("Planar planner " << name << " using " << costmap_->getGlobalFrameID());
  }

 private:
  void configureUnknownPolicy() {
    private_nh_.setParam("global_costmap/track_unknown_space", true);
    XmlRpc::XmlRpcValue layers;
    if (!private_nh_.getParam("global_costmap/plugins", layers)
        || layers.getType() != XmlRpc::XmlRpcValue::TypeArray) {
      throw std::invalid_argument("E_PLAN_COSTMAP: explicit layers are required");
    }
    bool has_static = false;
    for (int i = 0; i < layers.size(); ++i) {
      auto& layer = layers[i];
      if (layer.getType() != XmlRpc::XmlRpcValue::TypeStruct
          || !layer.hasMember("type") || !layer.hasMember("name")
          || layer["type"].getType() != XmlRpc::XmlRpcValue::TypeString
          || layer["name"].getType() != XmlRpc::XmlRpcValue::TypeString) {
        throw std::invalid_argument("E_PLAN_COSTMAP: layer name and type are required");
      }
      if (static_cast<std::string>(layer["type"]) == "costmap_2d::StaticLayer") {
        const auto name = static_cast<std::string>(layer["name"]);
        std::string error;
        if (name.empty() || name.find('/') != std::string::npos || !ros::names::validate(name, error)) {
          throw std::invalid_argument("E_PLAN_COSTMAP: invalid static layer name");
        }
        private_nh_.setParam("global_costmap/" + name + "/track_unknown_space", true);
        has_static = true;
      }
    }
    if (!has_static) {
      throw std::invalid_argument("E_PLAN_COSTMAP: an observed static layer is required");
    }
  }

  void update(const ros::TimerEvent&) { costmap_->updateMap(); }

  static bool reject(const char* reason) {
    ROS_WARN_STREAM("Planar plan refused: " << reason);
    return true;  // GetPlan communicates rejection with an empty Path.
  }

  bool makePlan(nav_msgs::GetPlan::Request& request, nav_msgs::GetPlan::Response& response) {
    const auto& frame = costmap_->getGlobalFrameID();
    if (!validPlanarPose(request.start, frame) || !validPlanarPose(request.goal, frame)) {
      return reject("E_PLAN_FRAME_OR_NONPLANAR_POSE");
    }
    if (request.tolerance != 0.0) {
      return reject("E_PLAN_TOLERANCE_UNSUPPORTED");  // No implicit fallback onto a different goal.
    }
    geometry_msgs::PoseStamped robot_pose;
    if (!costmap_->getRobotPose(robot_pose)) {
      return reject("E_PLAN_POSE_NOT_READY");
    }
    auto& map = *costmap_->getCostmap();
    boost::unique_lock<costmap_2d::Costmap2D::mutex_t> lock(*map.getMutex());
    if (!costmap_->getLayeredCostmap()->isInitialized() || !costmap_->isCurrent()) {
      return reject("E_PLAN_COSTMAP_NOT_READY");
    }
    if (!freeEndpoint(map, request.start.pose.position) ||
        !freeEndpoint(map, request.goal.pose.position)) {
      return reject("E_PLAN_ENDPOINT_OCCUPIED_OR_UNKNOWN");
    }
    std::vector<geometry_msgs::PoseStamped> plan;
    {
      const CostmapSnapshot snapshot(map);
      if (!planner_->makePlan(request.start, request.goal, plan) || plan.empty()) {
        return reject("E_PLAN_NO_ROUTE");
      }
    }
    for (const auto& pose : plan) {
      if (!validPlanarPose(pose, frame)) {
        return reject("E_PLAN_PLUGIN_OUTPUT");
      }
    }
    const auto& end = plan.back().pose.position;
    const auto& goal = request.goal.pose.position;
    if (std::hypot(end.x - goal.x, end.y - goal.y) > kPlanarEpsilon) {
      return reject("E_PLAN_PLUGIN_GOAL_MISMATCH");
    }
    const auto& start = request.start.pose.position;
    if (std::hypot(plan.front().pose.position.x - start.x, plan.front().pose.position.y - start.y)
        > kPlanarEpsilon) {
      plan.insert(plan.begin(), request.start);
    } else {
      plan.front() = request.start;
    }
    double radius = 0.0;
    for (const auto& point : costmap_->getRobotFootprint()) {
      radius = std::max(radius, std::hypot(point.x, point.y));
    }
    if (!std::isfinite(radius) || radius <= 0.0) {
      return reject("E_PLAN_INVALID_FOOTPRINT");
    }
    const auto* previous = &start;
    for (const auto& pose : plan) {
      if (!clearSegment(map, *previous, pose.pose.position, radius)) {
        return reject("E_PLAN_FOOTPRINT_BLOCKED");
      }
      previous = &pose.pose.position;
    }
    response.plan.header.frame_id = frame;
    response.plan.header.stamp = ros::Time::now();
    response.plan.poses = std::move(plan);
    return true;
  }

  ros::NodeHandle private_nh_;
  tf2_ros::Buffer tf_;
  tf2_ros::TransformListener listener_;
  pluginlib::ClassLoader<nav_core::BaseGlobalPlanner> loader_;
  std::unique_ptr<costmap_2d::Costmap2DROS> costmap_;
  boost::shared_ptr<nav_core::BaseGlobalPlanner> planner_;
  ros::Timer update_;
  ros::ServiceServer service_;
};

}  // namespace

int main(int argc, char** argv) {
  ros::init(argc, argv, "planar_planner");
  try {
    PlanarPlanner planner;
    ros::spin();
  } catch (const std::exception& error) {
    ROS_FATAL_STREAM(error.what());
    return 1;
  }
  return 0;
}
