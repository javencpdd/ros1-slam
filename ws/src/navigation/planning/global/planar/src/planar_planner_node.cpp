#include <algorithm>
#include <cmath>
#include <cstdio>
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
#include <sensor_msgs/PointCloud2.h>
#include <std_msgs/String.h>
#include <nav_msgs/GetPlan.h>
#include <pluginlib/class_loader.hpp>
#include <ros/ros.h>
#include <ros/service_manager.h>
#include <xmlrpcpp/XmlRpcValue.h>

#include "footprint_sweep.h"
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

using navigation_global_planar::clearSegment;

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
    const auto static_layers = configureUnknownPolicy();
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
    for (const auto& layer : static_layers) {
      if (!ros::ServiceManager::instance()->unadvertiseService(
              private_nh_.resolveName("global_costmap/" + layer + "/set_parameters"))) {
        throw std::runtime_error("E_PLAN_COSTMAP: unable to protect the observed static layer");
      }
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
    // ★观测入口守卫★：costmap_2d 的 ObstacleLayer 只用 stamp 查 tf、不校验未来戳，
    // 这里在宿主入口把"未来 / 过期"观测挡掉，再转给 costmap 订阅的 filtered 话题。
    if (private_nh_.param("observation_guard", false)) {
      max_future_s_ = private_nh_.param("observation_max_future_s", 0.5);
      max_age_s_ = private_nh_.param("observation_max_age_s", 2.0);
      const auto raw = private_nh_.param<std::string>(
          "raw_observation_topic", "/raw_observation");
      const auto filtered = private_nh_.param<std::string>(
          "filtered_observation_topic", "/guarded_observation");
      observation_pub_ = private_nh_.advertise<sensor_msgs::PointCloud2>(filtered, 10);
      guard_stats_pub_ = private_nh_.advertise<std_msgs::String>("guard_stats", 5);
      observation_sub_ = private_nh_.subscribe<sensor_msgs::PointCloud2>(
          raw, 10, &PlanarPlanner::guardObservation, this);
      ROS_INFO_STREAM("Observation guard: " << raw << " -> " << filtered
                      << " (future>" << max_future_s_ << "s, age>" << max_age_s_ << "s)");
    }
    service_ = private_nh_.advertiseService("make_plan", &PlanarPlanner::makePlan, this);
    ROS_INFO_STREAM("Planar planner " << name << " using " << costmap_->getGlobalFrameID());
  }

 private:
  std::vector<std::string> configureUnknownPolicy() {
    private_nh_.setParam("global_costmap/track_unknown_space", true);
    XmlRpc::XmlRpcValue layers;
    if (!private_nh_.getParam("global_costmap/plugins", layers)
        || layers.getType() != XmlRpc::XmlRpcValue::TypeArray) {
      throw std::invalid_argument("E_PLAN_COSTMAP: explicit layers are required");
    }
    std::vector<std::string> names;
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
        names.push_back(name);
      }
    }
    if (names.empty()) {
      throw std::invalid_argument("E_PLAN_COSTMAP: an observed static layer is required");
    }
    return names;
  }

  void update(const ros::TimerEvent&) { costmap_->updateMap(); }

  void guardObservation(const sensor_msgs::PointCloud2::ConstPtr& message) {
    const double now = ros::Time::now().toSec();
    const double stamp = message->header.stamp.toSec();
    if (!std::isfinite(stamp)) {
      ++observation_rejected_invalid_;
      publishGuardStats();
      return;
    }
    if (stamp > now + max_future_s_) {
      ++observation_rejected_future_;
      publishGuardStats();
      return;
    }
    if (stamp + max_age_s_ < now) {
      ++observation_rejected_stale_;
      publishGuardStats();
      return;
    }
    ++observation_forwarded_;
    observation_pub_.publish(*message);
    publishGuardStats();
  }

  void publishGuardStats() {
    std_msgs::String message;
    char buffer[256];
    std::snprintf(buffer, sizeof(buffer),
                  "{\"forwarded\":%lu,\"future\":%lu,\"stale\":%lu,\"invalid\":%lu}",
                  static_cast<unsigned long>(observation_forwarded_),
                  static_cast<unsigned long>(observation_rejected_future_),
                  static_cast<unsigned long>(observation_rejected_stale_),
                  static_cast<unsigned long>(observation_rejected_invalid_));
    message.data = buffer;
    guard_stats_pub_.publish(message);
  }

  std::uint64_t observation_forwarded_{0};
  std::uint64_t observation_rejected_future_{0};
  std::uint64_t observation_rejected_stale_{0};
  std::uint64_t observation_rejected_invalid_{0};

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
  ros::Subscriber observation_sub_;
  ros::Publisher observation_pub_;
  ros::Publisher guard_stats_pub_;
  double max_future_s_{0.5};
  double max_age_s_{2.0};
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
