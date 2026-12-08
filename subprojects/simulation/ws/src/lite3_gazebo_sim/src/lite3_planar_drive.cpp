// lite3_planar_drive.cpp —— M2-1 修法 B：planar 伪狗驱动替身插件（小张，2026-10-06）
// 隔离合规：新源码入自研壳 lite3_gazebo_sim/src/（双目录制：系统包 libgazebo_ros_planar_move.so 零改动，
// xacro 切 filename 即切换，可随时回退——manifest §回退）。
// 修复点（对照 noetic gazebo_ros_planar_move 头文件成员 x_/y_/rot_ 开环积分语义 + M1 实证）：
//   ① /Odometry 位姿与 odom→base_link TF 一律取 model->WorldPose()【闭环】，废除 cmd 积分开环 yaw；
//   ② 线速度按模型实际朝向 RotateVector 变换（体速度语义，修 M1 "back 段仍 +x 穿墙"）；
//   ③ drive_mode 双模式：dynamic（SetLinearVel/SetAngularVel，保留物理碰撞）/
//      kinematic（SetWorldPose 运动学直推，免疫接触求解器——探针 P1 判 H2 时用）；
//   ④ cmd_vel 超时零速（本版 planar_move 无 commandTimeout 键，此处补齐，M1 manifest F.1）。
// SDF 键：commandTopic/odometryTopic/odometryFrame/robotBaseFrame/driveMode(dynamic|kinematic)/cmdTimeout/odometryRate
#include <gazebo/common/common.hh>
#include <gazebo/physics/physics.hh>
#include <ignition/math/Pose3.hh>
#include <tf/transform_broadcaster.h>
#include <geometry_msgs/Twist.h>
#include <nav_msgs/Odometry.h>
#include <ros/ros.h>
#include <ros/callback_queue.h>  // D-M2-P9：CallbackQueue 完整类型
#include <boost/thread.hpp>
#include <algorithm>

namespace gazebo {
class Lite3PlanarDrive : public ModelPlugin {
 public:
  void Load(physics::ModelPtr parent, sdf::ElementPtr sdf) override {
    parent_ = parent;
    ns_ = sdf->Get<std::string>("robotNamespace", "/").first;
    cmd_topic_ = sdf->Get<std::string>("commandTopic", "cmd_vel").first;
    odom_topic_ = sdf->Get<std::string>("odometryTopic", "odom").first;
    odom_frame_ = sdf->Get<std::string>("odometryFrame", "odom").first;
    base_frame_ = sdf->Get<std::string>("robotBaseFrame", "base_link").first;
    drive_mode_ = sdf->Get<std::string>("driveMode", "dynamic").first;
    cmd_timeout_ = sdf->Get<double>("cmdTimeout", 0.5).first;
    odom_rate_ = sdf->Get<double>("odometryRate", 50.0).first;

    rosnode_ = boost::make_shared<ros::NodeHandle>(ns_);
    // 实验开关（默认 0＝关闭）：常规运动命令的线/角加速度限幅（m/s^2、rad/s^2）。
    // 只在 B 组实验 launch 里设 rosparam 启用；生产/默认路径与旧行为逐字节等价。
    rosnode_->param("lite3_planar_drive/lin_accel_limit", lin_accel_limit_, 0.0);
    rosnode_->param("lite3_planar_drive/ang_accel_limit", ang_accel_limit_, 0.0);
    odom_pub_ = rosnode_->advertise<nav_msgs::Odometry>(odom_topic_, 10);
    ros::SubscribeOptions so =
        ros::SubscribeOptions::create<geometry_msgs::Twist>(cmd_topic_, 5,
            boost::bind(&Lite3PlanarDrive::OnCmd, this, _1), ros::VoidPtr(), &queue_);
    vel_sub_ = rosnode_->subscribe(so);
    queue_thread_ = boost::thread(boost::bind(&Lite3PlanarDrive::QueueThread, this));
    tf_broadcaster_ = boost::make_shared<tf::TransformBroadcaster>();
    last_cmd_time_ = ros::Time(0);
    last_odom_time_ = parent->GetWorld()->SimTime();
    update_conn_ = event::Events::ConnectWorldUpdateBegin(
        boost::bind(&Lite3PlanarDrive::OnUpdate, this, _1));
    ROS_INFO("[lite3_planar_drive] loaded: mode=%s cmd=%s odom=%s base=%s lin_accel_limit=%.3f ang_accel_limit=%.3f",
             drive_mode_.c_str(), cmd_topic_.c_str(), odom_topic_.c_str(), base_frame_.c_str(),
             lin_accel_limit_, ang_accel_limit_);
  }

  ~Lite3PlanarDrive() override {
    // gzserver tears the plugin down while the callback thread may still be
    // inside queue_.callAvailable(); stop the queue, shut the node down and join
    // before the members are destroyed, otherwise shutdown aborts with
    // "boost: mutex lock failed in pthread_mutex_lock".
    update_conn_.reset();
    queue_.disable();
    if (rosnode_) rosnode_->shutdown();
    if (queue_thread_.joinable()) queue_thread_.join();
  }

 private:
  void OnCmd(const geometry_msgs::Twist::ConstPtr& msg) {
    boost::mutex::scoped_lock l(lock_);
    cmd_ = *msg; last_cmd_time_ = ros::Time::now();
  }
  void QueueThread() {
    while (rosnode_->ok()) { queue_.callAvailable(ros::WallDuration(0.01)); }
  }

  void OnUpdate(const common::UpdateInfo&) {  // D-M2-P9：Gazebo11 无 common::TimeInfo
    const common::Time now = parent_->GetWorld()->SimTime();
    const double dt = (now - last_update_).Double();
    last_update_ = now;
    if (dt <= 0.0) return;

    double vx, vy, wz;
    bool stale_now = false;
    { boost::mutex::scoped_lock l(lock_);
      const bool stale = !last_cmd_time_.isZero() &&
                         (ros::Time::now() - last_cmd_time_).toSec() > cmd_timeout_;
      if (stale) { cmd_ = geometry_msgs::Twist(); last_cmd_time_ = ros::Time::now(); ++stale_resets_; }
      stale_now = stale;
      vx = cmd_.linear.x; vy = cmd_.linear.y; wz = cmd_.angular.z; }

    // 实验开关：仅在启用限幅且非超时零速时，把目标速度按 max Δv=a·dt / Δw=α·dt 斜坡逼近。
    // 超时（stale）仍走原停止路径＝立即零速；默认参数 0 时逐字节等价旧行为。
    if (lin_accel_limit_ > 0.0 || ang_accel_limit_ > 0.0) {
      if (stale_now) {
        vx_app_ = vy_app_ = wz_app_ = 0.0;
      } else {
        const double ml = std::max(0.0, lin_accel_limit_) * dt;
        const double ma = std::max(0.0, ang_accel_limit_) * dt;
        auto ramp = [](double cur, double tgt, double max_step) {
          double d = tgt - cur;
          if (d > max_step) d = max_step;
          if (d < -max_step) d = -max_step;
          return cur + d;
        };
        vx_app_ = ramp(vx_app_, vx, ml);
        vy_app_ = ramp(vy_app_, vy, ml);
        wz_app_ = ramp(wz_app_, wz, ma);
      }
      vx = vx_app_; vy = vy_app_; wz = wz_app_;
    }

    const ignition::math::Pose3d pose = parent_->WorldPose();
    // F2（M2-R1）前置：步骤起点物理真实速度（上一步积分结果，含重力/接触法向响应）
    const ignition::math::Vector3d cur_lin = parent_->WorldLinearVel();
    const ignition::math::Vector3d cur_ang = parent_->WorldAngularVel();
    if (drive_mode_ == "kinematic") {
      // 运动学直推：体速度 → 世界位移 + 偏航积分，SetWorldPose 落位（免疫接触求解器）
      const double cy = cos(pose.Rot().Yaw()), sy = sin(pose.Rot().Yaw());
      const double nx = pose.Pos().X() + (cy * vx - sy * vy) * dt;
      const double ny = pose.Pos().Y() + (sy * vx + cy * vy) * dt;
      const double nyaw = pose.Rot().Yaw() + wz * dt;
      ignition::math::Pose3d np(nx, ny, pose.Pos().Z(), 0, 0, nyaw);
      parent_->SetWorldPose(np, true);
    } else {
      // F2（M2-R1 修法表）：yaw-only 体→世界变换（修 M1 错位核心）；
      //   SetLinearVel 回填当前 Z 线速、SetAngularVel 回填当前 X/Y 角速——
      //   不再每步抹杀重力/接触法向（旧版全量覆盖 SetLinearVel(x,y,0)+SetAngularVel(0,0,wz)，
      //   见留底 lite3_planar_drive.cpp.before_M2R1.bak）。
      const ignition::math::Quaterniond yaw_q(0, 0, pose.Rot().Yaw());
      const ignition::math::Vector3d v_world = yaw_q.RotateVector(ignition::math::Vector3d(vx, vy, 0));
      parent_->SetLinearVel(ignition::math::Vector3d(v_world.X(), v_world.Y(), cur_lin.Z()));
      parent_->SetAngularVel(ignition::math::Vector3d(cur_ang.X(), cur_ang.Y(), wz));
    }

    // F3（M2-R1）：1Hz 节拍取证日志——stale 清零累计 + cmd vs 步起物理速度
    //   （置于 odom 门控之前，避免门控早退吞日志；回退=删本块与 stale_resets_ 自增，零副作用）
    ROS_INFO_THROTTLE(1.0, "[lite3_planar_drive] beat: stale=%llu cmd=(%.2f,%.2f,%.2f) "
                            "v_phy=(%.3f,%.3f,%.3f) w_phy=(%.3f,%.3f,%.3f) mode=%s",
                      stale_resets_, vx, vy, wz,
                      cur_lin.X(), cur_lin.Y(), cur_lin.Z(),
                      cur_ang.X(), cur_ang.Y(), cur_ang.Z(), drive_mode_.c_str());

    // 闭环里程计：一律 WorldPose（修复点①）
    const double period = 1.0 / odom_rate_;
    if ((now - last_odom_time_).Double() < period) return;
    const double step = (now - last_odom_time_).Double();
    last_odom_time_ = now;
    const ignition::math::Pose3d p = parent_->WorldPose();
    nav_msgs::Odometry o;
    // 坑25：打戳必须与本函数的节流源（L61 的 SimTime）同基，否则一个 tick 内出现同戳重复发布（TF_REPEATED_DATA）
    o.header.stamp = ros::Time(now.Double());
    o.header.frame_id = odom_frame_;
    o.child_frame_id = base_frame_;
    o.pose.pose.position.x = p.Pos().X();
    o.pose.pose.position.y = p.Pos().Y();
    o.pose.pose.position.z = p.Pos().Z();
    o.pose.pose.orientation.x = p.Rot().X();
    o.pose.pose.orientation.y = p.Rot().Y();
    o.pose.pose.orientation.z = p.Rot().Z();
    o.pose.pose.orientation.w = p.Rot().W();
    o.twist.twist.linear.x = vx; o.twist.twist.linear.y = vy; o.twist.twist.angular.z = wz;
    for (int i = 0; i < 6; ++i) o.pose.covariance[i * 7] = 0.01;  // 对角占位
    odom_pub_.publish(o);
    tf::Transform tf;
    tf.setOrigin(tf::Vector3(p.Pos().X(), p.Pos().Y(), p.Pos().Z()));
    tf.setRotation(tf::Quaternion(p.Rot().X(), p.Rot().Y(), p.Rot().Z(), p.Rot().W()));
    tf_broadcaster_->sendTransform(tf::StampedTransform(tf, ros::Time(now.Double()),
                                                        odom_frame_, base_frame_));
  }

  physics::ModelPtr parent_;
  event::ConnectionPtr update_conn_;
  boost::shared_ptr<ros::NodeHandle> rosnode_;
  ros::Publisher odom_pub_; ros::Subscriber vel_sub_;
  ros::CallbackQueue queue_; boost::thread queue_thread_;
  boost::shared_ptr<tf::TransformBroadcaster> tf_broadcaster_;
  boost::mutex lock_;
  geometry_msgs::Twist cmd_; ros::Time last_cmd_time_;
  std::string ns_, cmd_topic_, odom_topic_, odom_frame_, base_frame_, drive_mode_;
  double cmd_timeout_ = 0.5, odom_rate_ = 50.0;
  double lin_accel_limit_ = 0.0, ang_accel_limit_ = 0.0;  // 实验开关：0＝关闭（默认）
  double vx_app_ = 0.0, vy_app_ = 0.0, wz_app_ = 0.0;
  unsigned long long stale_resets_ = 0;  // F3：stale 清零累计（取证探针）
  common::Time last_update_, last_odom_time_;
};
GZ_REGISTER_MODEL_PLUGIN(Lite3PlanarDrive)
}  // namespace gazebo
