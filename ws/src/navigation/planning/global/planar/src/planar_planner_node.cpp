#include <cmath>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#include <boost/thread/locks.hpp>
#include <costmap_2d/costmap_2d_ros.h>
#include <geometry_msgs/PoseStamped.h>
#include <nav_core/base_global_planner.h>
#include <nav_msgs/GetPlan.h>
#include <pluginlib/class_loader.hpp>
#include <ros/ros.h>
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

class PlanarPlanner {
 public:
  PlanarPlanner() : private_nh_("~"), listener_(tf_),
                    loader_("nav_core", "nav_core::BaseGlobalPlanner") {
    const auto name = private_nh_.param<std::string>("plugin", "global_planner/GlobalPlanner");
    if (name != "global_planner/GlobalPlanner" && name != "navfn/NavfnROS") {
      throw std::invalid_argument("E_PLAN_PLUGIN: plugin must be GlobalPlanner or NavfnROS");
    }
    private_nh_.setParam("planner/allow_unknown", false);
    costmap_ = std::make_unique<costmap_2d::Costmap2DROS>("global_costmap", tf_);
    planner_ = loader_.createInstance(name);
    planner_->initialize("planner", costmap_.get());
    service_ = private_nh_.advertiseService("make_plan", &PlanarPlanner::makePlan, this);
    ROS_INFO_STREAM("Planar planner " << name << " using " << costmap_->getGlobalFrameID());
  }

 private:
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
    if (!planner_->makePlan(request.start, request.goal, plan) || plan.empty()) {
      return reject("E_PLAN_NO_ROUTE");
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
