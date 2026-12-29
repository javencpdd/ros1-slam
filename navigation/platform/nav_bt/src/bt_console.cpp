#include <behaviortree_cpp_v3/action_node.h>
#include <behaviortree_cpp_v3/bt_factory.h>
#include <behaviortree_cpp_v3/condition_node.h>
#include <behaviortree_cpp_v3/loggers/bt_zmq_publisher.h>
#include <geometry_msgs/PoseStamped.h>
#include <nav_msgs/Path.h>
#include <ros/ros.h>
#include <std_msgs/Bool.h>
#include <std_msgs/String.h>

#include <nav_bt/arrival_budget.hpp>
#include <nav_bt/arrival_geometry.hpp>
#include <nav_bt/arrival_progress.hpp>
#include <nav_bt/cancel_origin.hpp>
#include <nav_bt/goal_queue.hpp>
#include <nav_bt/bt_policy.hpp>
#include <nav_bt/task_identity.hpp>
#include <nav_bt/terminal_failure.hpp>

#include <boost/property_tree/json_parser.hpp>
#include <boost/property_tree/ptree.hpp>
#include <sstream>
#include <vector>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <mutex>
#include <map>
#include <set>
#include <string>

// Nav2-style orchestration tree for the host-only demo plane.
//
// The tree decides WHEN to ask for a global path, WHEN to hand the goal to the
// downstream executor, WHEN to dwell and WHEN to recover.  It never computes a
// path, never writes a velocity command other than the zero stop, and never
// decides the planner's replanning cadence.  Those remain downstream concerns.
namespace
{
std::string jsonString(const std::string& value)
{
  static const char hex[] = "0123456789abcdef";
  std::string out = "\"";
  for (unsigned char c : value)
  {
    if (c < 0x20)
    {
      out += "\\u00";
      out += hex[c >> 4];
      out += hex[c & 0xf];
    }
    else
    {
      if (c == '\\' || c == '"') out += '\\';
      out += static_cast<char>(c);
    }
  }
  return out + '"';
}

struct GoalItem
{
  geometry_msgs::PoseStamped goal;
  nav_bt::GoalPolicy policy;
  nav_bt::TaskIdentity identity;   // 任务身份随条目一起排队，出队时不再"猜"属于谁
};

struct SharedState
{
  std::mutex mutex;
  // FIFO goals: a fast multi-goal submission must not collapse into one goal.
  nav_bt::GoalQueue<GoalItem> pending;
  geometry_msgs::PoseStamped current_goal;
  nav_bt::TaskIdentity current_identity;
  nav_bt::GoalPolicy current_policy;
  nav_bt::GoalPolicy next_policy;
  geometry_msgs::PoseStamped pose;
  bool has_current = false;
  bool has_pose = false;
  std::uint64_t goal_seq = 0;
  std::uint64_t current_seq = 0;
  // ★任务身份（独立于 header.seq 与 timestamp）★：header.seq 会被 roscpp/rospy 的 publisher
  // 覆盖成消息计数（实测 rospy 发 seq=100/101/102，订阅端收到 1/2/3），绝不能承载任务身份。
  // 这里用 companion topic 传 mission_id / execution_generation。
  std::uint64_t exec_generation = 0;
  int attempts = 0;
  int goal_index = 0;
  int goals_total = 0;
  bool retry_queued = false;
  bool execution_blocked = false;
  bool execution_fault = false;
  std::string execution_session;
  std::map<std::uint64_t, std::string> cancel_results;

  // Operator cancel: latched until a new goal or CancelStop completion.
  bool cancel_requested = false;
  std::string cancel_scope = "current";
  std::string cancel_reason;
  std::uint64_t cancel_seq = 0;
  bool cancel_ack_seen = false;
  bool cancel_ack_ok = false;
  std::uint64_t cancel_ack_seq = 0;
  std::string cancel_ack_outcome;
  double cancel_ack_timeout = 2.0;

  // Cancel provenance.  `/nav/local/cancel` has two writers (this BT and the
  // global adapter's own fault stop) and the ack carries no origin, so every
  // seq this node published is remembered here: an ack for a seq we do not
  // recognise stopped a leg we did not ask to stop.  Bounded and ordered by
  // value; the oldest entry falls out first, which only affects far-past seqs.
  std::set<std::uint64_t> self_issued;
  // Where the latched cancel came from: operator / terminal / external.
  std::string cancel_origin;
  // The foreign seq that stopped the executor, kept for post-mortems.
  std::uint64_t external_cancel_seq = 0;
  // Queued goals discarded by a fault stop.  A fault ends the mission; the
  // goals it still had queued must not start on their own afterwards.
  std::uint64_t pending_dropped = 0;
  // Foreign cancel frames seen on the wire (`/nav/local/cancel`), i.e. frames
  // whose seq this node did not publish.  They are the corroborating evidence
  // that lets a stranger's ack stop a leg: an ack on its own cannot tell a real
  // foreign cancel from a stray one.  Bounded like `self_issued`.
  std::set<std::uint64_t> foreign_seqs;
  // Counters for the three evidence channels, so a post-mortem can tell which
  // one actually fired instead of guessing from one log line.
  std::uint64_t wire_foreign_seen = 0;
  std::uint64_t backend_cancel_seen = 0;
  std::string backend_cancel_reason;   // 原诊断：执行器给出的 reason 原样保留
  std::uint64_t stray_ack_seen = 0;
  // Queued goals thrown away because a foreign frame arrived with no live leg.
  // Separate from `pending_dropped` so a post-mortem can tell "the leg died and
  // took its queue with it" from "the queue belonged to a mission somebody else
  // had already killed".
  std::uint64_t stale_queue_dropped = 0;

  // Localization readiness (disabled when the topic is empty).
  // ★任务准入台账（R2-04 S1）★：幂等/单调/版本/有效窗/跨 mission 隔离都在这里判，
  // 判据是纯函数（task_identity.hpp），本节点只负责喂入与记录拒绝码。
  nav_bt::TaskLedger ledger;
  std::string robot_id = "robot";
  // ★公共 PlanRequest 身份（R3-01 L2-02）★：BT 只搬运公共字段，不猜算法名。
  // 空串＝该权威未提供，原样置空，不伪造成"已绑定"。
  std::string session_id;
  std::string map_id;
  std::uint64_t map_version = 0;
  std::string capability_version;
  std::string reference_type;   // path | waypoint_stream；空＝未声明
  // 规划"未终态"码由装配声明；BT 不再硬编码任何算法私有码。
  std::set<std::string> transient_reasons{"E_PLAN_RUNNING", "E_PLAN_NOT_READY",
                                          "E_PLAN_CANCELLED_REQUESTED"};
  bool task_enforce = true;          // 关掉只用于对照实验，生产恒为 true
  std::uint64_t operator_request_seq = 0;
  std::uint64_t task_accepted = 0;
  std::uint64_t task_duplicates = 0;
  std::uint64_t task_rejected = 0;
  std::string task_last_code;
  std::string task_last_request;
  std::string task_last_mission;
  std::string task_last_session;
  std::uint64_t task_last_revision = 0;
  std::uint64_t task_last_sequence = 0;

  bool localization_check = false;
  bool localization_ok = true;

  // Recovery policy (launch defaults; per-goal retry_max overrides).
  std::string recovery_mode = "skip";
  int retry_max = 1;
  double retry_delay = 0.0;

  // Global planner result (/global_path/status).
  bool path_status_seen = false;
  bool path_ok = false;
  int path_points = 0;
  std::string path_reason;

  // Latest /global_path geometry.  Point count cannot tell a 0.5 m goal from a
  // 7.5 m ramp; the polyline length is what sizes the arrival budget.
  bool path_length_seen = false;
  double path_length = 0.0;

  // Wall-clock progress floor for arrival budget scaling (pnh param).
  double arrival_speed_floor = 0.02;

  // Optional downstream executor result ("<seq>:ok" / "<seq>:fail").
  bool planner_ack_enabled = false;
  bool planner_ack_seen = false;
  bool planner_ack_ok = false;
  std::uint64_t planner_ack_seq = 0;

  // Optional external arrival signal (std_msgs/Bool), e.g. SCAN's
  // /robot/scan/arrived.  Reset when a new goal is dequeued so a stale true
  // cannot short-circuit the next leg.
  bool arrival_signal_enabled = false;
  bool arrival_signal = false;

  std::string last_event = "idle";
  // Persistent outcome of the current goal.  last_event is overwritten by
  // dwell/stop within a single tick, so a 2 Hz status subscriber can never
  // observe "reached".  This survives until WaitForGoal dequeues a new goal.
  std::string goal_outcome;
  std::uint64_t outcome_seq = 0;
  std::string failure_reason;
  nav_bt::TerminalFailureTracker terminal_failure;
  // Preserve historical recovery_mode=skip semantics by default.  Missions
  // that require a terminal failure to stop the whole queue opt in explicitly.
  bool stop_on_terminal_failure = false;
  bool terminal_stop_latch = false;
  bool terminal_stop_recoverable = false;
  std::uint64_t terminal_stop_confirmation_seq = 0;
  std::map<std::string, std::string> recovery_rules;
  ros::Publisher execution_request_pub;
  ros::Publisher goal_pub;
  ros::Publisher planner_goal_pub;
  ros::Publisher planner_start_pub;
  ros::Publisher goal_meta_pub;
  ros::Publisher goal_task_pub;   // ★原子任务：身份+位姿同一条消息（跨话题无保序）
  ros::Publisher cancel_pub;
  // ★停止请求（R2-04 S2）★：BT 不再向速度流写任何速度，只发公共 stop_request，
  // 由 Safety 撤权、mux 输出零速。发布者与限流状态：
  ros::Publisher stop_request_pub;
  std::uint64_t stop_seq = 0;
  std::string stop_last_reason;
  std::string stop_last_scope;
  ros::WallTime stop_last_at;
};

SharedState g_state;

// Caller must hold g_state.mutex.  Records the terminal result once so the
// status publisher can report it on every subsequent 0.5 s tick.
void recordOutcomeLocked(bool ok)
{
  g_state.goal_outcome = ok ? "reached" : "failed";
  g_state.outcome_seq = g_state.current_seq;
}

void recordCancelOutcomeLocked(const std::string& outcome)
{
  g_state.goal_outcome = outcome;
  g_state.outcome_seq = g_state.current_seq;
}

void dropPendingLocked(bool announce);

bool recordTerminalFailureForLocked(const std::string& event, std::uint64_t seq,
                                    int goal_index, const nav_bt::MissionScope& scope)
{
  // Never let a later, ordinary rejection erase an unconfirmed-stop safety
  // latch. Only a fresh process or an explicit stopping confirmation may clear it.
  if (g_state.terminal_stop_latch && !g_state.terminal_stop_recoverable)
    return false;
  g_state.terminal_failure.record(event, seq, goal_index, scope);
  if (g_state.stop_on_terminal_failure)
  {
    dropPendingLocked(false);
    g_state.ledger.release_mission();
    g_state.execution_blocked = true;
    g_state.terminal_stop_latch = true;
    g_state.terminal_stop_recoverable = nav_bt::terminal_event_is_recoverable(event);
  }
  return true;
}

void clearConfirmedStopLockLocked(std::uint64_t confirmed_seq)
{
  const bool matches_confirmation =
      confirmed_seq > 0 && confirmed_seq == g_state.terminal_stop_confirmation_seq
      && nav_bt::terminal_event_cleared_by_stop_confirmation(
             g_state.terminal_failure.event());
  if (!matches_confirmation || g_state.terminal_stop_recoverable)
    return;
  g_state.terminal_failure.clear();
  g_state.terminal_stop_latch = false;
  g_state.terminal_stop_recoverable = false;
  g_state.terminal_stop_confirmation_seq = 0;
  g_state.execution_blocked = g_state.execution_fault;
}

void recordCurrentTerminalFailureLocked(const std::string& event,
                                        std::uint64_t confirmation_seq = 0)
{
  nav_bt::MissionScope scope;
  scope.mission_id = g_state.current_identity.mission_id;
  scope.session_id = g_state.current_identity.session;
  const bool safety_event =
      !nav_bt::terminal_event_is_recoverable(event)
      && nav_bt::terminal_event_cleared_by_stop_confirmation(event);
  if (recordTerminalFailureForLocked(event, g_state.current_seq,
                                     g_state.goal_index, scope))
    g_state.terminal_stop_confirmation_seq = safety_event ? confirmation_seq : 0;
}

// Caller must hold g_state.mutex.  Bound the self-issued memory so a long
// session cannot grow it without limit; dropping the oldest seq can only turn
// an ancient ack into a false positive, and an ancient ack means the executor
// re-sent an outcome for a cancel already resolved minutes ago.
void rememberSelfIssuedLocked(std::uint64_t seq)
{
  g_state.self_issued.insert(seq);
  while (g_state.self_issued.size() > 128)
    g_state.self_issued.erase(g_state.self_issued.begin());
}

// Caller must hold g_state.mutex.  A fault stop ends the whole mission: the
// goals still queued belong to the mission that just died, so they are dropped
// instead of being picked up by the next WaitForGoal tick.  Clearing without
// counting would make "the queue was emptied" indistinguishable from "the queue
// was always empty" in the status line and in post-run forensics.
void dropPendingLocked(bool announce = true)
{
  const std::size_t dropped = g_state.pending.depth();
  if (dropped == 0) return;
  g_state.pending.clear();
  g_state.pending_dropped += dropped;
  if (!announce) return;  // 调用方自己有一条更准确的话要说
  ROS_WARN("[bt] dropped %zu queued goal(s) after fault stop",
           static_cast<std::size_t>(dropped));
}

// Caller must hold g_state.mutex.  Remember that some other writer put this seq
// on `/nav/local/cancel`.  Memory is bounded for the same reason as
// `self_issued`: a long session must not grow without limit.
void noteForeignSeqLocked(std::uint64_t seq)
{
  if (g_state.foreign_seqs.insert(seq).second) ++g_state.wire_foreign_seen;
  while (g_state.foreign_seqs.size() > 128)
    g_state.foreign_seqs.erase(g_state.foreign_seqs.begin());
}

// Caller must hold g_state.mutex.  Turn "somebody else cancelled the executor"
// into this node's own cancel: latch the cancel so the mission leaves at its
// next tick, drop the goals queued behind the dead leg, and remember which
// channel supplied the evidence.  Re-publishing under our own seq (rather than
// reusing the foreign one) keeps "who stopped what" answerable from the log.
void latchExternalStopLocked(const char* origin, std::uint64_t seq)
{
  const std::size_t dropped = g_state.pending.depth();
  g_state.cancel_requested = true;
  g_state.cancel_scope = "all";
  g_state.cancel_reason = "external_cancel";
  g_state.cancel_seq += 1;
  g_state.cancel_origin = origin;
  g_state.external_cancel_seq = seq;
  g_state.ledger.release_mission();   // 任务被外来取消杀掉，允许下一条 mission
  g_state.last_event = "external_cancel";
  dropPendingLocked();
  ROS_WARN("[bt] cancel this node did not issue (%s, seq=%lu, current goal %lu): "
           "mission cancelled, %zu goal(s) dropped",
           origin, static_cast<unsigned long>(seq),
           static_cast<unsigned long>(g_state.current_seq),
           static_cast<std::size_t>(dropped));
}

// Caller must hold g_state.mutex.  A foreign frame with no live leg cannot be
// turned into a cancel (there is nothing to stop), but the goals still queued
// belong to a mission an outside writer has just killed.  Leaving them there
// means the next `takeGoal` re-dispatches them -- motion starting right after
// a fault stop, which is the one outcome the whole rule exists to prevent.
// Only a wire frame drops them: an ack with no wire evidence is unrelated
// traffic and must not touch the queue.
void dropStaleQueueLocked(const char* origin, std::uint64_t seq)
{
  if (g_state.pending.depth() == 0) return;
  const std::size_t dropped = g_state.pending.depth();
  g_state.last_event = "external_cancel";
  g_state.stale_queue_dropped += dropped;
  // 不借用「after fault stop」那句话：这一刻并没有故障停，是外来取消先到了。
  dropPendingLocked(false);
  ROS_WARN("[bt] cancel this node did not issue (%s, seq=%lu, no live leg): "
           "%zu queued goal(s) dropped, no new motion without an operator goal",
           origin, static_cast<unsigned long>(seq),
           static_cast<std::size_t>(dropped));
}

std_msgs::String cancelRequest(std::uint64_t seq, const std::string& scope,
                               const std::string& reason)
{
  std_msgs::String message;
  if (g_state.execution_request_pub)
  {
    boost::property_tree::ptree request;
    request.put("seq", seq);
    request.put("goal_seq", g_state.current_seq);
    request.put("session", g_state.execution_session);
    request.put("scope", scope);
    request.put("reason", reason);
    std::ostringstream stream;
    boost::property_tree::write_json(stream, request, false);
    message.data = stream.str();
  }
  else
    message.data = std::to_string(seq) + ":" + scope + ":" + reason;
  return message;
}

// ★公共停止请求★：BT 只声明"要停 + 为什么"，不写速度、不假称已停。
// 幂等与限流：同 (reason, scope) 在 0.5 s 内只发一条，避免 20 Hz tick 把话题刷爆；
// force 用于状态迁移的边沿（取消开始、任务结束、进程退出），必须立刻可见。
// 调用方**必须已持有** g_state.mutex。
//
// ★两个坑都在这里踩过（2026-12-01 一轮 L1 实测）★：
//   1) 旧版在本函数里再加锁 ⇒ Recovery::applyLocked 持锁调用时自锁，进程挂死；
//   2) 用 property_tree 写 JSON 会把数字写成字符串（"stop_seq":"1"），Safety 的
//      schema 直接判 E_VERSION/E_SAFETY_FIELD 拒收，撤权根本没发生。
void publishStopRequestLocked(const std::string& reason, const std::string& scope, bool force)
{
  if (!g_state.stop_request_pub) return;
  const ros::WallTime now = ros::WallTime::now();
  if (!force && g_state.stop_last_reason == reason && g_state.stop_last_scope == scope &&
      (now - g_state.stop_last_at).toSec() < 0.5)
    return;

  g_state.stop_seq += 1;
  g_state.stop_last_reason = reason;
  g_state.stop_last_scope = scope;
  g_state.stop_last_at = now;
  const std::uint64_t generation =
      g_state.ledger.has_live() ? g_state.ledger.live_generation() : g_state.exec_generation;
  std::ostringstream stream;
  stream << "{\"type_id\":\"v9.stop_request/1\",\"schema_version\":1"
         << ",\"stop_seq\":" << g_state.stop_seq
         << ",\"scope\":\"" << scope << "\""
         << ",\"reason\":\"" << reason << "\""
         << ",\"origin\":\"bt\""
         << ",\"execution_generation\":" << generation << "}";
  std_msgs::String message;
  message.data = stream.str();
  g_state.stop_request_pub.publish(message);
}

// 未持锁入口（回调/树外的普通调用点用）。
void publishStopRequest(const std::string& reason, const std::string& scope, bool force)
{
  std::lock_guard<std::mutex> lock(g_state.mutex);
  publishStopRequestLocked(reason, scope, force);
}

bool transient_plan_reason(const std::string& reason)
{
  // ★不把算法私有码写死在 BT 里★（R3-01 2.3）：未终态的码由装配声明
  // （~transient_plan_reasons），默认值仅为兼容旧装配。
  if (reason.empty()) return true;
  return g_state.transient_reasons.count(reason) > 0;
}

std::string pathState()
{
  if (!g_state.path_status_seen) return "idle";
  if (g_state.path_ok && g_state.path_points > 0) return "ready";
  if (!g_state.path_ok && !transient_plan_reason(g_state.path_reason)) return "failed";
  return "running";
}

class WaitForGoal : public BT::StatefulActionNode
{
public:
  WaitForGoal(const std::string& name, const BT::NodeConfiguration& config)
    : BT::StatefulActionNode(name, config) {}

  static BT::PortsList providedPorts() { return {}; }
  BT::NodeStatus onStart() override { return takeGoal(); }
  BT::NodeStatus onRunning() override { return takeGoal(); }
  void onHalted() override {}

private:
  BT::NodeStatus takeGoal()
  {
    std::lock_guard<std::mutex> lock(g_state.mutex);
    if (g_state.cancel_requested)
    {
      g_state.last_event = "cancel_requested";
      return BT::NodeStatus::FAILURE;
    }
    if (g_state.execution_blocked
        || g_state.terminal_failure.blocks_execution(g_state.stop_on_terminal_failure))
      return BT::NodeStatus::RUNNING;
    GoalItem next;
    if (!g_state.pending.pop(next)) return BT::NodeStatus::RUNNING;
    g_state.current_goal = next.goal;
    g_state.current_identity = next.identity;
    g_state.current_policy = next.policy;
    g_state.has_current = true;
    g_state.current_seq = ++g_state.goal_seq;
    if (!g_state.retry_queued)
    {
      g_state.attempts = 0;
      g_state.goal_index = next.policy.goal_index > 0 ? next.policy.goal_index
                                                      : g_state.goal_index + 1;
      g_state.goals_total = next.policy.goals_total;
    }
    g_state.retry_queued = false;
    g_state.cancel_requested = false;
    g_state.cancel_ack_seen = false;
    // Cancel evidence belongs to the leg it killed.  A seq that was accounted
    // for in an earlier mission must not corroborate an ack during this one --
    // otherwise a duplicate ack from a past cancel stops a freshly started leg.
    g_state.external_cancel_seq = 0;
    g_state.foreign_seqs.clear();
    g_state.path_status_seen = false;
    g_state.path_ok = false;
    g_state.path_points = 0;
    g_state.path_reason.clear();
    g_state.planner_ack_seen = false;
    g_state.planner_ack_ok = false;
    g_state.planner_ack_seq = 0;
    g_state.arrival_signal = false;
    g_state.goal_outcome.clear();
    g_state.failure_reason.clear();
    g_state.outcome_seq = 0;
    g_state.last_event = "goal";
    ROS_INFO("[bt] goal %lu dequeued (%zu waiting)",
             static_cast<unsigned long>(g_state.current_seq), g_state.pending.depth());
    return BT::NodeStatus::SUCCESS;
  }
};

// ComputePath equivalent: publish the goal to the planner's INPUT topic and
// invalidate any previously observed path.  The planner runs asynchronously.
class RequestPath : public BT::SyncActionNode
{
public:
  RequestPath(const std::string& name, const BT::NodeConfiguration& config)
    : BT::SyncActionNode(name, config) {}

  static BT::PortsList providedPorts() { return {}; }

  BT::NodeStatus tick() override
  {
    geometry_msgs::PoseStamped goal;
    geometry_msgs::PoseStamped start;
    nav_bt::TaskIdentity admitted;
    bool refresh_start = false;
    bool include_start = false;
    std::uint64_t goal_seq = 0;
    std::uint64_t generation = 0;
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      if (g_state.cancel_requested)
      {
        g_state.last_event = "cancel_requested";
        return BT::NodeStatus::FAILURE;
      }
      if (!g_state.has_current) return BT::NodeStatus::FAILURE;
      goal = g_state.current_goal;
      refresh_start = g_state.current_policy.goals_total > 1;
      if (refresh_start && !g_state.has_pose)
      {
        g_state.failure_reason = "mission_start_pose_missing";
        g_state.last_event = "planner_fail";
        recordOutcomeLocked(false);
        return BT::NodeStatus::FAILURE;
      }
      include_start = g_state.has_pose;
      if (include_start) start = g_state.pose;
      admitted = g_state.current_identity;
      goal_seq = g_state.current_seq;
      generation = g_state.exec_generation;
      g_state.path_status_seen = false;
      g_state.path_ok = false;
      g_state.path_points = 0;
      g_state.path_reason.clear();
      g_state.last_event = "request_path";
    }
    goal.header.stamp = ros::Time::now();
    if (refresh_start)
    {
      // Backward-compatible start-topic publisher.  The atomic goal_task below
      // is authoritative; sequencing the two callbacks is no longer required.
      start.header.stamp = goal.header.stamp;
      g_state.planner_start_pub.publish(start);
    }
    const double created_at = goal.header.stamp.toSec();
    const bool route_bound = g_state.reference_type == "path" &&
        !admitted.request_id.empty() && !admitted.mission_id.empty() &&
        !admitted.session.empty() && admitted.robot_id == g_state.robot_id &&
        !g_state.map_id.empty() && !g_state.capability_version.empty() &&
        admitted.generation == generation &&
        (admitted.valid_until == 0.0 || admitted.valid_until > created_at);
    // ★任务代次盖章（真人裁决 2026-11-26）★：把本任务代次写进 goal.header.seq，
    // 规划器原样带到 path 的 header.seq，path_goal 再带到 local 的 goal。
    // 下游据此区分"同一任务的滚动重发"与"新任务"——**只靠时间戳区分不了**（旧任务刷新时间戳照样会来）。
    // ★先发 meta、再发 goal★：任务身份走独立通道（JSON），不依赖 header.seq
    {
      std_msgs::String meta;
      char buf[192];
      std::snprintf(buf, sizeof(buf),
                    "{\"mission_id\":%lu,\"path_revision\":0,\"waypoint_index\":0,"
                    "\"execution_generation\":%lu}",
                    static_cast<unsigned long>(goal_seq),
                    static_cast<unsigned long>(generation));
      meta.data = buf;
      g_state.goal_meta_pub.publish(meta);
    }
    // ★原子任务消息★：身份与位姿一起发（不依赖跨话题顺序，缺失/错配即无效）
    if (g_state.goal_task_pub) {
      std_msgs::String task;
      std::ostringstream json;
      json << std::setprecision(17)
           << "{\"mission_id\":" << goal_seq << ",\"task_id\":" << goal_seq
           << ",\"request_id\":" << goal_seq << ",\"path_revision\":0,\"waypoint_index\":0"
           << ",\"execution_generation\":" << generation
           << ",\"session_id\":" << jsonString(g_state.session_id)
           << ",\"robot_id\":" << jsonString(g_state.robot_id)
           << ",\"map_id\":" << jsonString(g_state.map_id)
           << ",\"map_version\":" << g_state.map_version
           << ",\"capability_version\":" << jsonString(g_state.capability_version)
           << ",\"reference_type\":" << jsonString(g_state.reference_type)
           << ",\"x\":" << goal.pose.position.x << ",\"y\":" << goal.pose.position.y
           << ",\"z\":" << goal.pose.position.z << ",\"frame\":" << jsonString(goal.header.frame_id);
      if (include_start)
      {
        json << ",\"start\":{\"x\":" << start.pose.position.x
             << ",\"y\":" << start.pose.position.y
             << ",\"z\":" << start.pose.position.z
             << ",\"frame\":" << jsonString(start.header.frame_id.empty() ? "map" : start.header.frame_id)
             << ",\"seq\":" << goal_seq << "}";
      }
      if (route_bound)
      {
        // Each admitted request creates one goal item. Retain its identity
        // instead of using the numeric compatibility sequence as an ID.
        json << ",\"reference_identity\":{\"request_id\":" << jsonString(admitted.request_id)
             << ",\"task_id\":" << jsonString(admitted.request_id)
             << ",\"mission_id\":" << jsonString(admitted.mission_id)
             << ",\"session_id\":" << jsonString(admitted.session)
             << ",\"sender\":" << jsonString(ros::this_node::getName())
             << ",\"goal_seq\":" << goal_seq << ",\"execution_generation\":" << admitted.generation
             << ",\"robot_id\":" << jsonString(admitted.robot_id)
             << ",\"capability_version\":" << jsonString(g_state.capability_version)
             << ",\"map_id\":" << jsonString(g_state.map_id)
             << ",\"map_version\":" << g_state.map_version
             << ",\"created_at\":" << created_at << ",\"reference_type\":\"path\"";
        if (admitted.valid_until > 0.0)
          json << ",\"deadline_s\":" << admitted.valid_until - created_at;
        json << "}";
      }
      json << "}";
      task.data = json.str();
      g_state.goal_task_pub.publish(task);
    }
    goal.header.seq = static_cast<std::uint32_t>(goal_seq);
    g_state.planner_goal_pub.publish(goal);
    // ★goal 之后再发一次 meta★：规划器的 replan 由 goal 回调同步触发，可能先于首条 meta 到达；
    // 随后 10 Hz 的 map/pose 更新会再次 replan，那时必须能读到本任务的身份。
    if (g_state.goal_meta_pub) {
      std_msgs::String meta2;
      char buf2[192];
      std::snprintf(buf2, sizeof(buf2),
                    "{\"mission_id\":%lu,\"path_revision\":0,\"waypoint_index\":0,"
                    "\"execution_generation\":%lu}",
                    static_cast<unsigned long>(g_state.current_seq),
                    static_cast<unsigned long>(g_state.exec_generation));
      meta2.data = buf2;
      g_state.goal_meta_pub.publish(meta2);
    }
    ROS_INFO("[bt] global path requested for goal %lu (seq stamped)",
             static_cast<unsigned long>(g_state.current_seq));
    return BT::NodeStatus::SUCCESS;
  }
};

// Wait for the planner to report a usable path.  E_PLAN_RUNNING and friends
// are transient states, not failures; a terminal refusal ends this goal.
class WaitForPath : public BT::StatefulActionNode
{
public:
  WaitForPath(const std::string& name, const BT::NodeConfiguration& config)
    : BT::StatefulActionNode(name, config), timeout_(30.0) {}

  static BT::PortsList providedPorts()
  {
    return {BT::InputPort<double>("timeout", 30.0, "path wait timeout (s)")};
  }

  BT::NodeStatus onStart() override
  {
    getInput("timeout", timeout_);
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      if (g_state.current_policy.path_timeout_s > 0.0)
        timeout_ = g_state.current_policy.path_timeout_s;
    }
    start_ = std::chrono::steady_clock::now();
    return check();
  }

  BT::NodeStatus onRunning() override { return check(); }
  void onHalted() override {}

private:
  BT::NodeStatus check()
  {
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      if (g_state.cancel_requested)
      {
        g_state.last_event = "cancel_requested";
        return BT::NodeStatus::FAILURE;
      }
    }
    bool seen = false, ok = false;
    int points = 0;
    std::string reason;
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      seen = g_state.path_status_seen;
      ok = g_state.path_ok;
      points = g_state.path_points;
      reason = g_state.path_reason;
    }
    if (seen && ok && points > 0)
    {
      {
        std::lock_guard<std::mutex> lock(g_state.mutex);
        g_state.last_event = "path_ready";
      }
      ROS_INFO("[bt] global path ready (%d points)", points);
      return BT::NodeStatus::SUCCESS;
    }
    if (seen && !ok && !transient_plan_reason(reason))
    {
      ROS_WARN("[bt] global path refused: %s", reason.c_str());
      {
        std::lock_guard<std::mutex> lock(g_state.mutex);
        g_state.last_event = "path_failed";
        recordOutcomeLocked(false);
      }
      return BT::NodeStatus::FAILURE;
    }
    const auto elapsed = std::chrono::duration<double>(
        std::chrono::steady_clock::now() - start_).count();
    if (elapsed > timeout_)
    {
      ROS_WARN("[bt] global path timeout after %.1f s", elapsed);
      {
        std::lock_guard<std::mutex> lock(g_state.mutex);
        g_state.last_event = "path_timeout";
        recordOutcomeLocked(false);
      }
      return BT::NodeStatus::FAILURE;
    }
    return BT::NodeStatus::RUNNING;
  }

  double timeout_;
  std::chrono::steady_clock::time_point start_;
};

// FollowPath equivalent for this demo: hand the goal to the downstream
// executor through the goal gate.  Local trajectory / velocity stay downstream.
class FollowPath : public BT::SyncActionNode
{
public:
  FollowPath(const std::string& name, const BT::NodeConfiguration& config)
    : BT::SyncActionNode(name, config) {}

  static BT::PortsList providedPorts() { return {}; }

  BT::NodeStatus tick() override
  {
    geometry_msgs::PoseStamped goal;
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      if (g_state.cancel_requested)
      {
        g_state.last_event = "cancel_requested";
        return BT::NodeStatus::FAILURE;
      }
      if (!g_state.has_current) return BT::NodeStatus::FAILURE;
      goal = g_state.current_goal;
    }
    goal.header.stamp = ros::Time::now();
    if (g_state.execution_request_pub)
    {
      if (g_state.execution_request_pub.getNumSubscribers() == 0)
      {
        std::lock_guard<std::mutex> lock(g_state.mutex);
        g_state.failure_reason = "backend_unavailable";
        recordOutcomeLocked(false);
        return BT::NodeStatus::FAILURE;
      }
      // ROS publishers own Header.seq; the action identity needs its own wire field.
      boost::property_tree::ptree request;
      request.put("seq", g_state.current_seq);
      request.put("session", g_state.execution_session);
      request.put("frame", goal.header.frame_id);
      request.put("x", goal.pose.position.x);
      request.put("y", goal.pose.position.y);
      request.put("z", goal.pose.position.z);
      request.put("qx", goal.pose.orientation.x);
      request.put("qy", goal.pose.orientation.y);
      request.put("qz", goal.pose.orientation.z);
      request.put("qw", goal.pose.orientation.w);
      std::ostringstream wire;
      boost::property_tree::write_json(wire, request, false);
      std_msgs::String message;
      message.data = wire.str();
      g_state.execution_request_pub.publish(message);
    }
    else
      g_state.goal_pub.publish(goal);
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      g_state.last_event = "follow_path";
    }
    ROS_INFO_STREAM("[bt] follow path -> dispatch goal " << goal.pose.position.x << ", "
                                                        << goal.pose.position.y << ", "
                                                        << goal.pose.position.z);
    return BT::NodeStatus::SUCCESS;
  }
};

class WaitArrival : public BT::StatefulActionNode
{
public:
  WaitArrival(const std::string& name, const BT::NodeConfiguration& config)
    : BT::StatefulActionNode(name, config), distance_(0.25), z_distance_(0.02),
      timeout_(60.0), budget_(60.0), progress_timeout_(0.0), progress_epsilon_(0.05) {}

  static BT::PortsList providedPorts()
  {
    return {BT::InputPort<double>("distance", 0.25, "horizontal arrival radius (m)"),
            BT::InputPort<double>("z_distance", 0.02, "vertical arrival radius (m)"),
            BT::InputPort<double>("timeout", 60.0, "timeout (s)"),
            // MBF controller "patience" analogue: fail the leg when the
            // remaining distance stops improving.  0 keeps the old behavior.
            BT::InputPort<double>("progress_timeout", 0.0, "stall patience (s; 0=off)"),
            BT::InputPort<double>("progress_epsilon", 0.05, "progress step (m)")};
  }

  BT::NodeStatus onStart() override
  {
    getInput("distance", distance_);
    getInput("z_distance", z_distance_);
    getInput("timeout", timeout_);
    getInput("progress_timeout", progress_timeout_);
    getInput("progress_epsilon", progress_epsilon_);
    progress_.patience_s = progress_timeout_;
    progress_.epsilon_m = progress_epsilon_;
    progress_.reset(std::chrono::duration<double>(
        std::chrono::steady_clock::now().time_since_epoch()).count());
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      if (g_state.current_policy.arrival_timeout_s > 0.0)
        timeout_ = g_state.current_policy.arrival_timeout_s;
    }
    double length = 0.0;
    bool seen = false;
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      length = g_state.path_length;
      seen = g_state.path_length_seen;
      // Backends that publish no /global_path; size the frozen
      // budget from the start-goal distance instead of collapsing to the tree
      // timeout.  The same speed floor still bounds the result.
      if (!seen && g_state.has_pose && g_state.has_current)
      {
        const double dx = g_state.current_goal.pose.position.x - g_state.pose.pose.position.x;
        const double dy = g_state.current_goal.pose.position.y - g_state.pose.pose.position.y;
        length = std::hypot(dx, dy);
        seen = length > 0.0;
      }
      g_state.last_event = "arrival_start";
    }
    // Freeze the budget once per arrival: the planner replans from the moving
    // start, so the remaining path shrinks while we drive and a per-tick
    // recompute would shrink the budget below the elapsed time mid-leg.
    budget_ = nav_bt::arrival_budget_s(timeout_, seen ? length : 0.0,
                                         g_state.arrival_speed_floor);
    if (budget_ > timeout_)
    {
      ROS_INFO("[bt] arrival budget %.1f s (path %.2f m, floor %.3f m/s, tree %.1f s)",
               budget_, length, g_state.arrival_speed_floor, timeout_);
    }
    start_ = std::chrono::steady_clock::now();
    return check();
  }

  BT::NodeStatus onRunning() override { return check(); }
  void onHalted() override {}

private:
  BT::NodeStatus check()
  {
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      if (g_state.cancel_requested)
      {
        g_state.last_event = "cancel_requested";
        return BT::NodeStatus::FAILURE;
      }
    }
    geometry_msgs::PoseStamped goal, pose;
    bool has_pose = false, ack_enabled = false, ack_seen = false, ack_ok = false;
    bool signal_enabled = false, signal_arrived = false;
    std::uint64_t ack_seq = 0, current_seq = 0;
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      goal = g_state.current_goal;
      pose = g_state.pose;
      has_pose = g_state.has_pose;
      ack_enabled = g_state.planner_ack_enabled;
      ack_seen = g_state.planner_ack_seen;
      ack_ok = g_state.planner_ack_ok;
      ack_seq = g_state.planner_ack_seq;
      signal_enabled = g_state.arrival_signal_enabled;
      signal_arrived = g_state.arrival_signal;
      current_seq = g_state.current_seq;
    }

    // Ack mode: the downstream executor owns the outcome; the BT does not
    // second-guess it with its own pose-distance guess.
    if (ack_enabled)
    {
      if (ack_seen && ack_seq == current_seq && !ack_ok)
      {
        {
          std::lock_guard<std::mutex> lock(g_state.mutex);
          g_state.last_event = "planner_fail";
          recordOutcomeLocked(false);
        }
        return BT::NodeStatus::FAILURE;
      }
      if (nav_bt::ack_advances(ack_seq, ack_ok, current_seq))
      {
        {
          std::lock_guard<std::mutex> lock(g_state.mutex);
          g_state.last_event = "reached";
          recordOutcomeLocked(true);
        }
        return BT::NodeStatus::SUCCESS;
      }
    }
    else if (signal_enabled)
    {
      // External arrival owner (e.g. SCAN's /robot/scan/arrived).  The signal
      // only asserts true, so it can never fail the goal on its own; the
      // budget below stays the silent-executor guard.
      if (signal_arrived)
      {
        {
          std::lock_guard<std::mutex> lock(g_state.mutex);
          g_state.last_event = "reached";
          recordOutcomeLocked(true);
        }
        return BT::NodeStatus::SUCCESS;
      }
    }
    else if (has_pose)
    {
      const double dx = pose.pose.position.x - goal.pose.position.x;
      const double dy = pose.pose.position.y - goal.pose.position.y;
      const double dz = pose.pose.position.z - goal.pose.position.z;
      const double remaining = nav_bt::arrival_distance_m(dx, dy, dz);
      if (nav_bt::arrival_reached(dx, dy, dz, distance_, z_distance_))
      {
        {
          std::lock_guard<std::mutex> lock(g_state.mutex);
          g_state.last_event = "reached";
          recordOutcomeLocked(true);
        }
        return BT::NodeStatus::SUCCESS;
      }
      // Pose mode only: ack/signal modes delegate arrival to another owner and
      // keep the budget guard below.  Patience 0 (tree default) keeps the old
      // behavior byte-for-byte.
      const double now_s = std::chrono::duration<double>(
          std::chrono::steady_clock::now().time_since_epoch()).count();
      if (progress_.stalled(remaining, now_s))
      {
        ROS_WARN("[bt] arrival stalled: remaining %.2f m in 3D, no progress for >%.1f s",
                 remaining, progress_timeout_);
        {
          std::lock_guard<std::mutex> lock(g_state.mutex);
          g_state.last_event = "arrival_stalled";
          recordOutcomeLocked(false);
        }
        return BT::NodeStatus::FAILURE;
      }
    }
    const auto elapsed = std::chrono::duration<double>(
        std::chrono::steady_clock::now() - start_).count();
    if (elapsed > budget_)
    {
      ROS_WARN("[bt] arrival timeout after %.1f s (budget %.1f s)", elapsed, budget_);
      {
        std::lock_guard<std::mutex> lock(g_state.mutex);
        g_state.last_event = "timeout";
        recordOutcomeLocked(false);
      }
      return BT::NodeStatus::FAILURE;
    }
    return BT::NodeStatus::RUNNING;
  }

  double distance_;
  double z_distance_;
  double timeout_;
  double budget_;
  double progress_timeout_;
  double progress_epsilon_;
  nav_bt::ProgressTracker progress_;
  std::chrono::steady_clock::time_point start_;
};

// Nav2 "Wait" equivalent: a deliberate dwell between goals.
class Dwell : public BT::StatefulActionNode
{
public:
  Dwell(const std::string& name, const BT::NodeConfiguration& config)
    : BT::StatefulActionNode(name, config), seconds_(1.0) {}

  static BT::PortsList providedPorts()
  {
    return {BT::InputPort<double>("seconds", 1.0, "dwell after arrival (s)")};
  }

  BT::NodeStatus onStart() override
  {
    getInput("seconds", seconds_);
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      if (g_state.current_policy.dwell_s > 0.0) seconds_ = g_state.current_policy.dwell_s;
    }
    start_ = std::chrono::steady_clock::now();
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      g_state.last_event = "dwell";
    }
    return check();
  }

  BT::NodeStatus onRunning() override { return check(); }
  void onHalted() override {}

private:
  BT::NodeStatus check()
  {
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      if (g_state.cancel_requested)
      {
        g_state.last_event = "cancel_requested";
        return BT::NodeStatus::FAILURE;
      }
    }
    const auto elapsed = std::chrono::duration<double>(
        std::chrono::steady_clock::now() - start_).count();
    return elapsed >= seconds_ ? BT::NodeStatus::SUCCESS : BT::NodeStatus::RUNNING;
  }

  double seconds_;
  std::chrono::steady_clock::time_point start_;
};

class Stop : public BT::SyncActionNode
{
public:
  Stop(const std::string& name, const BT::NodeConfiguration& config)
    : BT::SyncActionNode(name, config) {}

  static BT::PortsList providedPorts() { return {}; }

  BT::NodeStatus tick() override
  {
    publishStopRequest("bt_terminal", "task", true);
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      // The leg is over: `Stop` is the last node of the mission sequence, so
      // this is where "a goal is being executed right now" stops being true.
      // Without this the flag stayed latched after a completed mission, and
      // every later idle moment looked like a live leg -- which is exactly the
      // hole the 2026-11-22 probe found on the origin rule's fourth fact.
      g_state.has_current = false;
      g_state.ledger.release_mission();   // 任务结束才允许换 mission/session/代次
      g_state.last_event = "stop";
    }
    return BT::NodeStatus::SUCCESS;
  }
};

// Cancel is an operator request, not a velocity hint.  CancelStop publishes the
// goal-cancel to the executor, publishes a zero command as a last resort, and
// waits for the executor ack.  An unacked cancel is reported, never silently
// treated as success; the safety mux still stops independently.
class CancelStop : public BT::StatefulActionNode
{
public:
  CancelStop(const std::string& name, const BT::NodeConfiguration& config)
    : BT::StatefulActionNode(name, config) {}

  static BT::PortsList providedPorts() { return {}; }

  BT::NodeStatus onStart() override
  {
    std::uint64_t seq = 0;
    std::string scope, reason;
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      if (!g_state.cancel_requested) return BT::NodeStatus::FAILURE;
      seq = g_state.cancel_seq;
      scope = g_state.cancel_scope;
      reason = g_state.cancel_reason;
      g_state.has_current = false;
      g_state.last_event = "cancelling";
      // A fault stop drops the queue whatever scope the operator asked for: the
      // leg is dead, and the goals queued behind it belong to the mission that
      // just died.  A plain "current" cancel keeps them (multi-goal missions
      // still expect the rest of the list to run).
      if (scope == "all" || g_state.execution_fault) dropPendingLocked();
      rememberSelfIssuedLocked(seq);
    }
    // ★先撤权再取消★：Safety 先拿到停止请求进入撤权，再让执行器收取消；
    // 顺序反了就会出现"执行器已取消但授权仍热"的窗口。
    publishStopRequest("bt_cancel", scope == "all" ? "all" : "task", true);
    g_state.cancel_pub.publish(cancelRequest(seq, scope, reason));
    start_ = std::chrono::steady_clock::now();
    return check(seq);
  }

  BT::NodeStatus onRunning() override { return check(seq_); }
  void onHalted() override {}

private:
  BT::NodeStatus check(std::uint64_t seq)
  {
    seq_ = seq;
    std::string outcome;
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      const auto found = g_state.cancel_results.find(seq);
      if (found != g_state.cancel_results.end())
        outcome = found->second;
      else if (std::chrono::duration<double>(
                   std::chrono::steady_clock::now() - start_).count()
               > g_state.cancel_ack_timeout)
        outcome = "unacked";
    }
    // 取消等待期间每 0.5 s 重申一次停止请求（限流由 helper 负责）。
    publishStopRequest("bt_cancel", "task", false);
    if (outcome.empty()) return BT::NodeStatus::RUNNING;
    if (outcome != "cancelled")
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      g_state.execution_blocked = true;
      g_state.last_event = outcome == "ack_fail" ? "cancel_ack_fail" : "cancel_unacked";
      recordCancelOutcomeLocked(g_state.last_event);
      recordCurrentTerminalFailureLocked(g_state.last_event, seq_);
      return BT::NodeStatus::RUNNING;
    }
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      g_state.execution_blocked = g_state.execution_fault;
      clearConfirmedStopLockLocked(seq_);
      g_state.cancel_requested = false;
      g_state.cancel_ack_seen = false;
      g_state.last_event = outcome == "cancelled" ? "cancelled"
                           : outcome == "ack_fail" ? "cancel_ack_fail"
                                                   : "cancel_unacked";
      recordCancelOutcomeLocked(outcome == "cancelled" ? "cancelled" : g_state.last_event);
    }
    return outcome == "cancelled" ? BT::NodeStatus::SUCCESS : BT::NodeStatus::FAILURE;
  }

  std::uint64_t seq_ = 0;
  std::chrono::steady_clock::time_point start_;
};

class StopExecutor : public BT::StatefulActionNode
{
public:
  StopExecutor(const std::string& name, const BT::NodeConfiguration& config)
    : BT::StatefulActionNode(name, config) {}

  static BT::PortsList providedPorts() { return {}; }

  BT::NodeStatus onStart() override
  {
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      seq_ = ++g_state.cancel_seq;
      g_state.cancel_ack_seen = false;
      g_state.cancel_ack_outcome.clear();
      g_state.cancel_origin = "terminal";
      g_state.last_event = "stopping_executor";
      rememberSelfIssuedLocked(seq_);
    }
    // 与其他取消路径同上：先撤权，再让执行器收取消。
    publishStopRequest("bt_terminal", "task", true);
    g_state.cancel_pub.publish(cancelRequest(seq_, "current", "bt_terminal"));
    start_ = std::chrono::steady_clock::now();
    return check();
  }

  BT::NodeStatus onRunning() override { return check(); }
  void onHalted() override { publishStopRequest("bt_halted", "task", true); }

private:
  BT::NodeStatus check()
  {
    publishStopRequest("bt_cancel", "task", false);
    std::lock_guard<std::mutex> lock(g_state.mutex);
    const auto found = g_state.cancel_results.find(seq_);
    if (found != g_state.cancel_results.end() && found->second == "cancelled")
    {
      g_state.execution_blocked = g_state.execution_fault;
      clearConfirmedStopLockLocked(seq_);
      g_state.ledger.release_mission();
      return BT::NodeStatus::SUCCESS;
    }
    const auto elapsed = std::chrono::duration<double>(
        std::chrono::steady_clock::now() - start_).count();
    if (elapsed > g_state.cancel_ack_timeout)
    {
      g_state.execution_blocked = true;
      g_state.last_event = "executor_stop_unconfirmed";
      recordOutcomeLocked(false);
      recordCurrentTerminalFailureLocked(g_state.last_event, seq_);
    }
    return BT::NodeStatus::RUNNING;
  }

  std::uint64_t seq_ = 0;
  std::chrono::steady_clock::time_point start_;
};

class IsCancelled : public BT::ConditionNode
{
public:
  IsCancelled(const std::string& name, const BT::NodeConfiguration& config)
    : BT::ConditionNode(name, config) {}
  static BT::PortsList providedPorts() { return {}; }
  BT::NodeStatus tick() override
  {
    std::lock_guard<std::mutex> lock(g_state.mutex);
    return g_state.cancel_requested ? BT::NodeStatus::SUCCESS : BT::NodeStatus::FAILURE;
  }
};

class IsNotCancelled : public BT::ConditionNode
{
public:
  IsNotCancelled(const std::string& name, const BT::NodeConfiguration& config)
    : BT::ConditionNode(name, config) {}
  static BT::PortsList providedPorts() { return {}; }
  BT::NodeStatus tick() override
  {
    std::lock_guard<std::mutex> lock(g_state.mutex);
    return g_state.cancel_requested ? BT::NodeStatus::FAILURE : BT::NodeStatus::SUCCESS;
  }
};

class CheckLocalization : public BT::SyncActionNode
{
public:
  CheckLocalization(const std::string& name, const BT::NodeConfiguration& config)
    : BT::SyncActionNode(name, config) {}
  static BT::PortsList providedPorts() { return {}; }
  BT::NodeStatus tick() override
  {
    std::lock_guard<std::mutex> lock(g_state.mutex);
    if (!g_state.localization_check || g_state.localization_ok)
      return BT::NodeStatus::SUCCESS;
    g_state.last_event = "localization_lost";
    recordOutcomeLocked(false);
    return BT::NodeStatus::FAILURE;
  }
};

// Configurable recovery: retry/replan re-queue the failed goal at the head,
// skip moves on, abort clears the queue.  Retry budget is per goal.
class Recovery : public BT::StatefulActionNode
{
public:
  Recovery(const std::string& name, const BT::NodeConfiguration& config)
    : BT::StatefulActionNode(name, config) {}

  static BT::PortsList providedPorts() { return {}; }

  BT::NodeStatus onStart() override
  {
    {
      std::lock_guard<std::mutex> lock(g_state.mutex);
      if (!g_state.has_current) return BT::NodeStatus::SUCCESS;
      const int budget = g_state.current_policy.retry_max >= 0
          ? g_state.current_policy.retry_max : g_state.retry_max;
      std::string mode = g_state.recovery_mode;
      if (!g_state.recovery_rules.empty())
      {
        const auto rule = g_state.recovery_rules.find(g_state.failure_reason);
        mode = rule == g_state.recovery_rules.end() ? "abort" : rule->second;
      }
      decision_ = nav_bt::decide_recovery(mode, g_state.attempts, budget, "abort");
      goal_ = g_state.current_goal;
      policy_ = g_state.current_policy;
      delay_ = g_state.retry_delay;
      start_ = std::chrono::steady_clock::now();
      if (decision_.action != nav_bt::RecoveryAction::RETRY || delay_ <= 0.0)
        return applyLocked();
    }
    return BT::NodeStatus::RUNNING;
  }

  BT::NodeStatus onRunning() override
  {
    const double elapsed = std::chrono::duration<double>(
        std::chrono::steady_clock::now() - start_).count();
    if (elapsed < delay_) return BT::NodeStatus::RUNNING;
    std::lock_guard<std::mutex> lock(g_state.mutex);
    return applyLocked();
  }

  void onHalted() override {}

private:
  BT::NodeStatus applyLocked()
  {
    if (g_state.cancel_requested) return BT::NodeStatus::FAILURE;
    if (g_state.execution_blocked) return BT::NodeStatus::RUNNING;
    if (decision_.action == nav_bt::RecoveryAction::RETRY)
    {
      GoalItem item;
      item.goal = goal_;
      item.policy = policy_;
      item.identity = g_state.current_identity;
      if (g_state.pending.push_front(item))
      {
        g_state.attempts += 1;
        g_state.retry_queued = true;
        g_state.has_current = false;
        g_state.last_event = g_state.recovery_mode == "replan" ? "replan" : "retry";
        g_state.path_status_seen = false;
        g_state.path_ok = false;
        g_state.path_points = 0;
        g_state.path_reason.clear();
        return BT::NodeStatus::SUCCESS;
      }
    }
    publishStopRequestLocked("bt_recovery", "task", true);   // 本函数已被调用方持锁
    if (decision_.action == nav_bt::RecoveryAction::ABORT)
    {
      g_state.pending.clear();
      g_state.ledger.release_mission();
      g_state.last_event = "recovered_abort";
    }
    else
    {
      g_state.last_event = decision_.exhausted ? "retry_exhausted" : "recovered_skip";
    }
    if (g_state.goal_outcome.empty() || decision_.exhausted)
      recordOutcomeLocked(false);
    recordCurrentTerminalFailureLocked(g_state.last_event);
    g_state.has_current = false;
    g_state.path_status_seen = false;
    g_state.path_ok = false;
    g_state.path_points = 0;
    g_state.path_reason.clear();
    return BT::NodeStatus::SUCCESS;
  }

  nav_bt::RecoveryDecision decision_{nav_bt::RecoveryAction::SKIP, false};
  geometry_msgs::PoseStamped goal_;
  nav_bt::GoalPolicy policy_;
  double delay_ = 0.0;
  std::chrono::steady_clock::time_point start_;
};

std::string statusName(BT::NodeStatus status)
{
  switch (status)
  {
    case BT::NodeStatus::IDLE: return "IDLE";
    case BT::NodeStatus::RUNNING: return "RUNNING";
    case BT::NodeStatus::SUCCESS: return "SUCCESS";
    case BT::NodeStatus::FAILURE: return "FAILURE";
  }
  return "UNKNOWN";
}

void goalCallback(const geometry_msgs::PoseStamped::ConstPtr& msg)
{
  GoalItem item;
  item.goal = *msg;
  item.goal.header.frame_id = msg->header.frame_id.empty() ? "map" : msg->header.frame_id;
  std::lock_guard<std::mutex> lock(g_state.mutex);
  const bool recoverable_terminal_stop =
      g_state.terminal_stop_latch && g_state.terminal_stop_recoverable;
  if (g_state.terminal_failure.blocks_new_mission(g_state.stop_on_terminal_failure)
      || (g_state.execution_blocked && !recoverable_terminal_stop)
      || g_state.execution_fault)
  {
    g_state.last_event = "task_reject";
    g_state.task_last_code = g_state.terminal_failure.blocks_new_mission(
        g_state.stop_on_terminal_failure) ? "E_TASK_STOP_UNCONFIRMED"
                                         : "E_TASK_EXECUTION_BLOCKED";
    g_state.task_rejected += 1;
    ROS_WARN("[bt] operator goal refused while execution is blocked");
    return;
  }
  item.policy = g_state.next_policy;
  // ★操作者单位姿也要有身份★：这里合成一条最小信封（request 单调、mission=operator），
  // 让"幂等/单调/隔离"对所有入口一视同仁；否则操作者口就是绕过准入的后门。
  item.identity.request_id = "op-" + std::to_string(++g_state.operator_request_seq);
  item.identity.mission_id = "operator";
  item.identity.session = g_state.execution_session.empty() ? "operator" : g_state.execution_session;
  item.identity.robot_id = g_state.robot_id;
  item.identity.generation = 0;
  item.identity.reference = nav_bt::kReferencePose;
  item.identity.revision = 1;
  item.identity.sequence = g_state.operator_request_seq;
  const nav_bt::TaskDecision decision =
      g_state.ledger.admit(item.identity, ros::Time::now().toSec(), g_state.has_current);
  g_state.task_last_request = item.identity.request_id;
  g_state.task_last_mission = item.identity.mission_id;
  g_state.task_last_session = item.identity.session;
  g_state.task_last_sequence = item.identity.sequence;
  if (decision.verdict == nav_bt::TaskVerdict::REJECT)
  {
    g_state.last_event = "task_reject";
    g_state.task_last_code = decision.code;
    g_state.task_rejected += 1;
    nav_bt::MissionScope scope;
    scope.mission_id = item.identity.mission_id;
    scope.session_id = item.identity.session;
    recordTerminalFailureForLocked("task_reject", item.identity.sequence, 0, scope);
    ROS_WARN("[bt] operator goal refused (%s)", decision.code.c_str());
    return;
  }
  if (decision.verdict == nav_bt::TaskVerdict::DUPLICATE)
  {
    g_state.last_event = "task_duplicate";
    g_state.task_duplicates += 1;
    return;
  }
  g_state.task_accepted += 1;
  if (!(g_state.terminal_stop_latch && !g_state.terminal_stop_recoverable))
  {
    g_state.terminal_failure.clear();
    if (g_state.terminal_stop_latch && g_state.terminal_stop_recoverable
        && !g_state.execution_fault)
    {
      g_state.execution_blocked = false;
      g_state.terminal_stop_latch = false;
      g_state.terminal_stop_recoverable = false;
      g_state.terminal_stop_confirmation_seq = 0;
    }
  }
  g_state.next_policy = nav_bt::GoalPolicy();
  if (!g_state.pending.push(item))
  {
    g_state.last_event = "queue_full";
    ROS_WARN("[bt] goal queue full (%zu); goal refused, none dropped",
             g_state.pending.max_size());
    return;
  }
  g_state.last_event = "queued";
  ROS_INFO("[bt] goal queued (depth=%zu, max=%zu)",
           g_state.pending.depth(), g_state.pending.max_size());
}

void pathStatusCallback(const std_msgs::String::ConstPtr& msg)
{
  bool ok = false;
  int points = 0;
  std::string reason;
  if (!nav_bt::parse_path_status(msg->data, &ok, &points, &reason))
  {
    ROS_WARN("[bt] malformed /global_path/status ignored");
    return;
  }
  std::lock_guard<std::mutex> lock(g_state.mutex);
  g_state.path_status_seen = true;
  g_state.path_ok = ok;
  g_state.path_points = points;
  g_state.path_reason = reason;
  g_state.last_event = (ok && points > 0) ? "path_ready"
                       : (!ok && !transient_plan_reason(reason)) ? "path_failed"
                       : "path_running";

  // Second evidence channel for a foreign cancel: 执行器在失败帧里携带 `cancel_seq`，
  // 表示"这个取消不是我发的"。★这里不认任何后端专属的 reason 字符串★（以前写死
  // `E_FAR_CANCEL_RECEIVED`，等于把 FAR 的私有词表钉进 BT 核心）；reason 只作诊断保留。
  std::uint64_t cancel_seq = 0;
  if (!ok && nav_bt::parse_status_cancel_seq(msg->data, &cancel_seq))
  {
    g_state.backend_cancel_reason = reason;
    nav_bt::OriginFacts facts;
    facts.self_issued = g_state.self_issued.count(cancel_seq) > 0;
    facts.leg_live = g_state.has_current;
    facts.already_accounted = g_state.external_cancel_seq == cancel_seq;
    // Already in a cancel of our own: a second channel carrying the same event
    // must not promote again (that produced two "cancel this node did not
    // issue" lines, and hence two origins, for one foreign stop).
    facts.already_latched = g_state.cancel_requested;
    const nav_bt::OriginSignal verdict = nav_bt::judge_origin_frame(facts);
    if (verdict != nav_bt::OriginSignal::IGNORE)
    {
      ++g_state.backend_cancel_seen;
      noteForeignSeqLocked(cancel_seq);
      if (verdict == nav_bt::OriginSignal::STOP_LEG)
        latchExternalStopLocked("external_backend", cancel_seq);
      else
        dropStaleQueueLocked("external_backend", cancel_seq);
    }
  }
}

void pathCallback(const nav_msgs::Path::ConstPtr& msg)
{
  double length = 0.0;
  for (std::size_t i = 1; i < msg->poses.size(); ++i)
  {
    const auto& a = msg->poses[i - 1].pose.position;
    const auto& b = msg->poses[i].pose.position;
    length += std::sqrt(std::pow(b.x - a.x, 2.0) + std::pow(b.y - a.y, 2.0) +
                        std::pow(b.z - a.z, 2.0));
  }
  std::lock_guard<std::mutex> lock(g_state.mutex);
  // An empty Path is the planner's refusal/cancel marker; it must not lend its
  // length to the next arrival.
  g_state.path_length_seen = msg->poses.size() >= 2;
  g_state.path_length = g_state.path_length_seen ? length : 0.0;
}

void plannerAckCallback(const std_msgs::String::ConstPtr& msg)
{
  std::uint64_t seq = 0;
  bool ok = false;
  std::string reason;
  const bool valid = g_state.execution_request_pub
      ? nav_bt::parse_execution_ack(msg->data, &seq, &ok, &reason)
      : nav_bt::parse_planner_ack(msg->data, &seq, &ok);
  if (!valid)
  {
    ROS_WARN("[bt] malformed planner ack ignored: %s", msg->data.c_str());
    return;
  }
  std::lock_guard<std::mutex> lock(g_state.mutex);
  if (!g_state.has_current || seq != g_state.current_seq) return;
  g_state.planner_ack_seq = seq;
  g_state.planner_ack_ok = ok;
  g_state.planner_ack_seen = true;
  if (!ok && g_state.execution_request_pub) g_state.failure_reason = reason;
  g_state.last_event = ok ? "planner_ok" : "planner_fail";
}

void executionStatusCallback(const std_msgs::String::ConstPtr& msg)
{
  try
  {
    boost::property_tree::ptree status;
    std::istringstream stream(msg->data);
    boost::property_tree::read_json(stream, status);
    const auto seq = status.get<std::uint64_t>("seq");
    const auto state = status.get<std::string>("state");
    std::lock_guard<std::mutex> lock(g_state.mutex);
    if (seq != g_state.current_seq) return;
    if (state == "latched")
    {
      g_state.execution_blocked = true;
      g_state.execution_fault = true;
    }
  }
  catch (const boost::property_tree::ptree_error& error)
  {
    ROS_WARN("[bt] malformed execution status: %s", error.what());
  }
}

void poseCallback(const geometry_msgs::PoseStamped::ConstPtr& msg)
{
  std::lock_guard<std::mutex> lock(g_state.mutex);
  g_state.pose = *msg;
  g_state.has_pose = true;
}

void arrivalCallback(const std_msgs::Bool::ConstPtr& msg)
{
  std::lock_guard<std::mutex> lock(g_state.mutex);
  g_state.arrival_signal = msg->data;
  g_state.last_event = msg->data ? "arrived_signal" : "arrival_reset";
}

void missionCallback(const std_msgs::String::ConstPtr& msg)
{
  nav_bt::TaskEnvelope envelope;
  std::string error;
  if (!nav_bt::parse_task_envelope(msg->data, &envelope, &error))
  {
    std::lock_guard<std::mutex> lock(g_state.mutex);
    g_state.last_event = "task_reject";
    g_state.task_last_code = error;
    g_state.task_rejected += 1;
    recordTerminalFailureForLocked("task_reject", 0, 0, nav_bt::MissionScope());
    ROS_WARN("[bt] task refused (%s): %s", error.c_str(), msg->data.c_str());
    return;
  }
  GoalItem item;
  item.identity = envelope.identity;
  item.policy = envelope.policy;
  item.goal.header.frame_id = "map";
  item.goal.header.stamp = ros::Time::now();
  item.goal.pose.position.x = envelope.geometry.x;
  item.goal.pose.position.y = envelope.geometry.y;
  item.goal.pose.position.z = envelope.geometry.z;
  item.goal.pose.orientation.z = std::sin(envelope.geometry.yaw / 2.0);
  item.goal.pose.orientation.w = std::cos(envelope.geometry.yaw / 2.0);

  std::lock_guard<std::mutex> lock(g_state.mutex);
  const bool recoverable_terminal_stop =
      g_state.terminal_stop_latch && g_state.terminal_stop_recoverable;
  if (g_state.terminal_failure.blocks_new_mission(g_state.stop_on_terminal_failure)
      || (g_state.execution_blocked && !recoverable_terminal_stop)
      || g_state.execution_fault)
  {
    g_state.last_event = "task_reject";
    g_state.task_last_code = g_state.terminal_failure.blocks_new_mission(
        g_state.stop_on_terminal_failure) ? "E_TASK_STOP_UNCONFIRMED"
                                         : "E_TASK_EXECUTION_BLOCKED";
    g_state.task_rejected += 1;
    ROS_WARN("[bt] mission refused while execution is blocked");
    return;
  }
  // ★引用类任务暂时一律拒★：本节点还没有 path_ref/support_ref 的解引用器，
  // 收下就只能按 (0,0,0) 下发 —— 那是 fail-open（二轮 L1 实测）。等 R2-05 把
  // 引用解析接到公共接口后再放开，判据与错误码先立好。
  if (envelope.identity.reference != nav_bt::kReferencePose)
  {
    g_state.last_event = "task_reject";
    g_state.task_last_code = nav_bt::kErrReferenceUnsupported;
    g_state.task_rejected += 1;
    nav_bt::MissionScope scope;
    scope.mission_id = envelope.identity.mission_id;
    scope.session_id = envelope.identity.session;
    recordTerminalFailureForLocked("task_reject", envelope.identity.sequence,
                                   envelope.identity.index, scope);
    ROS_WARN("[bt] task refused: reference=%s (resolver not wired)",
             envelope.identity.reference.c_str());
    return;
  }
  // 机器人身份不符：这条任务不是发给本机的，收下就会在本机上执行别人的任务。
  if (g_state.task_enforce && envelope.identity.robot_id != g_state.robot_id)
  {
    g_state.last_event = "task_reject";
    g_state.task_last_code = "E_TASK_ROBOT_MISMATCH";
    g_state.task_rejected += 1;
    nav_bt::MissionScope scope;
    scope.mission_id = envelope.identity.mission_id;
    scope.session_id = envelope.identity.session;
    recordTerminalFailureForLocked("task_reject", envelope.identity.sequence,
                                   envelope.identity.index, scope);
    ROS_WARN("[bt] task refused: robot=%s, this node is %s",
             envelope.identity.robot_id.c_str(), g_state.robot_id.c_str());
    return;
  }
  const nav_bt::TaskDecision decision =
      g_state.ledger.admit(envelope.identity, ros::Time::now().toSec(), g_state.has_current);
  g_state.task_last_request = envelope.identity.request_id;
  g_state.task_last_mission = envelope.identity.mission_id;
  g_state.task_last_session = envelope.identity.session;
  g_state.task_last_revision = envelope.identity.revision;
  g_state.task_last_sequence = envelope.identity.sequence;
  if (decision.verdict == nav_bt::TaskVerdict::REJECT)
  {
    g_state.last_event = "task_reject";
    g_state.task_last_code = decision.code;
    g_state.task_rejected += 1;
    nav_bt::MissionScope scope;
    scope.mission_id = envelope.identity.mission_id;
    scope.session_id = envelope.identity.session;
    recordTerminalFailureForLocked("task_reject", envelope.identity.sequence,
                                   envelope.identity.index, scope);
    ROS_WARN("[bt] task refused (%s): req=%s mission=%s seq=%lu rev=%lu",
             decision.code.c_str(), envelope.identity.request_id.c_str(),
             envelope.identity.mission_id.c_str(),
             static_cast<unsigned long>(envelope.identity.sequence),
             static_cast<unsigned long>(envelope.identity.revision));
    return;
  }
  if (decision.verdict == nav_bt::TaskVerdict::DUPLICATE)
  {
    // ★幂等★：同一 request 再投递不重复入队，返回与首次相同的结论。
    g_state.last_event = "task_duplicate";
    g_state.task_last_code = decision.code;
    g_state.task_duplicates += 1;
    ROS_INFO("[bt] duplicate task ignored (req=%s)", envelope.identity.request_id.c_str());
    return;
  }
  g_state.task_last_code.clear();
  g_state.task_accepted += 1;
  // 入站代次即本任务的执行代次：出站停止请求/状态面用的必须是同一套，
  // 否则"入站 gen"和"出站 exec_generation"各说一套（一轮 L1 指出的问题）。
  g_state.exec_generation = envelope.identity.generation;
  if (!g_state.pending.push(item))
  {
    g_state.last_event = "queue_full";
    ROS_WARN("[bt] mission queue full (%zu); goal refused, none dropped",
             g_state.pending.max_size());
    return;
  }
  nav_bt::MissionScope accepted_scope;
  accepted_scope.mission_id = envelope.identity.mission_id;
  accepted_scope.session_id = envelope.identity.session;
  if (!(g_state.terminal_stop_latch && !g_state.terminal_stop_recoverable))
  {
    const bool had_recoverable_terminal_stop =
        g_state.terminal_stop_latch && g_state.terminal_stop_recoverable;
    g_state.terminal_failure.clear_if_new_mission(accepted_scope);
    if (had_recoverable_terminal_stop && !g_state.terminal_failure.active()
        && !g_state.execution_fault)
    {
      g_state.execution_blocked = false;
      g_state.terminal_stop_latch = false;
      g_state.terminal_stop_recoverable = false;
      g_state.terminal_stop_confirmation_seq = 0;
    }
  }
  g_state.last_event = "queued";
  ROS_INFO("[bt] mission goal %d/%d queued (depth=%zu, req=%s seq=%lu)",
           envelope.identity.index, envelope.identity.total, g_state.pending.depth(),
           envelope.identity.request_id.c_str(),
           static_cast<unsigned long>(envelope.identity.sequence));
}

void policyCallback(const std_msgs::String::ConstPtr& msg)
{
  nav_bt::GoalPolicy policy;
  if (!nav_bt::parse_goal_policy(msg->data, &policy))
  {
    ROS_WARN("[bt] malformed goal policy ignored: %s", msg->data.c_str());
    return;
  }
  std::lock_guard<std::mutex> lock(g_state.mutex);
  g_state.next_policy = policy;
  g_state.last_event = "policy";
}

void cancelCallback(const std_msgs::String::ConstPtr& msg)
{
  std::uint64_t seq = 0;
  std::string scope, reason;
  if (!nav_bt::parse_cancel(msg->data, &seq, &scope, &reason))
  {
    ROS_WARN("[bt] malformed cancel ignored: %s", msg->data.c_str());
    return;
  }
  std::lock_guard<std::mutex> lock(g_state.mutex);
  g_state.cancel_requested = true;
  g_state.cancel_seq = std::max(g_state.cancel_seq + 1, seq);
  g_state.cancel_scope = scope;
  g_state.cancel_reason = reason;
  g_state.cancel_origin = "operator";
  g_state.cancel_ack_seen = false;
  g_state.cancel_ack_outcome.clear();
  // An explicit "all" already means "drop the queue"; a fault stop also drops
  // it below, once the executor has confirmed the stop.
  if (scope == "all") dropPendingLocked();
  g_state.last_event = "cancel_requested";
  ROS_WARN("[bt] cancel requested seq=%lu scope=%s", static_cast<unsigned long>(seq),
           scope.c_str());
}

void cancelAckCallback(const std_msgs::String::ConstPtr& msg)
{
  std::uint64_t seq = 0;
  std::string outcome;
  if (!nav_bt::parse_cancel_ack(msg->data, &seq, &outcome))
  {
    ROS_WARN("[bt] malformed cancel ack ignored: %s", msg->data.c_str());
    return;
  }
  std::lock_guard<std::mutex> lock(g_state.mutex);
  nav_bt::OriginAckFacts facts;
  facts.confirmed = outcome == "cancelled";
  facts.self_issued = g_state.self_issued.count(seq) > 0;
  facts.already_recorded = g_state.cancel_results.count(seq) > 0;
  // Corroboration: the same seq must have been seen on the wire or echoed by the
  // adapter.  Without it an ack is just a frame from an unnamed source -- that
  // is the difference between "somebody stopped the executor" and "a stray ack
  // arrived", and only the former may stop a live leg.
  facts.corroborated = g_state.foreign_seqs.count(seq) > 0 ||
                       g_state.external_cancel_seq == seq;
  facts.leg_live = g_state.has_current;
  // Already cancelling for another reason: this ack is confirmation, not a new
  // stop, and must not overwrite the recorded origin.
  facts.already_latched = g_state.cancel_requested;
  const nav_bt::OriginSignal verdict = nav_bt::judge_origin_ack(facts);

  g_state.cancel_ack_seen = true;
  g_state.cancel_ack_seq = seq;
  g_state.cancel_ack_outcome = outcome;
  g_state.cancel_ack_ok = facts.confirmed;
  g_state.cancel_results[seq] = outcome;
  while (g_state.cancel_results.size() > 128)
    g_state.cancel_results.erase(g_state.cancel_results.begin());

  if (verdict == nav_bt::OriginSignal::REMEMBER && facts.confirmed &&
      !facts.self_issued && !facts.corroborated)
  {
    ++g_state.stray_ack_seen;
    ROS_WARN("[bt] ack seq=%lu has no matching cancel frame on the wire; "
             "recorded, not acted on", static_cast<unsigned long>(seq));
  }
  if (verdict != nav_bt::OriginSignal::STOP_LEG) return;
  latchExternalStopLocked("external_ack", seq);
}

// Watch the executor's cancel input.  This node is one of its writers, but not
// the only one (the global adapter's own fault stop and an operator writing the
// topic directly are the other two).  Seeing a frame whose seq we did not
// publish is the strongest available evidence that somebody else stopped the
// executor -- stronger than the ack, because it does not depend on the executor
// answering at all.
void wireCancelCallback(const std_msgs::String::ConstPtr& msg)
{
  std::uint64_t seq = 0;
  std::string scope, reason;
  if (!nav_bt::parse_cancel(msg->data, &seq, &scope, &reason))
  {
    ROS_WARN("[bt] malformed frame on the cancel wire ignored: %s", msg->data.c_str());
    return;
  }
  std::lock_guard<std::mutex> lock(g_state.mutex);
  nav_bt::OriginFacts facts;
  facts.self_issued = g_state.self_issued.count(seq) > 0;
  facts.leg_live = g_state.has_current;
  facts.already_accounted = g_state.external_cancel_seq == seq;
  // Same event, second channel: do not promote twice.
  facts.already_latched = g_state.cancel_requested;
  const nav_bt::OriginSignal verdict = nav_bt::judge_origin_frame(facts);
  if (verdict == nav_bt::OriginSignal::IGNORE) return;
  noteForeignSeqLocked(seq);
  if (verdict == nav_bt::OriginSignal::STOP_LEG)
    latchExternalStopLocked("external_wire", seq);
  else
    dropStaleQueueLocked("external_wire", seq);
}

void localizationCallback(const std_msgs::Bool::ConstPtr& msg)
{
  std::lock_guard<std::mutex> lock(g_state.mutex);
  g_state.localization_ok = msg->data;
  if (!msg->data)
  {
    // ★定位失效＝任务作废（真人裁决 2026-11-26）★
    // 语义：定位失效后当前任务作废，**定位恢复不等于运动授权恢复**——
    // 恢复后必须由正式任务入口下发新目标才能重新武装。
    // 这里只做"清空待办"，普通规划失败仍走 recovery_mode 的原有策略，两者互不影响。
    dropPendingLocked(false);
    ++g_state.exec_generation;                 // ★故障撤销：执行代次 +1，旧任务一律作废★
    g_state.has_current = false;
    g_state.last_event = "localization_lost";
    ROS_WARN("[bt] localization lost: mission aborted, queued goals dropped "
             "(recovery requires a new goal)");
    return;
  }
  g_state.last_event = "localization_ok";
}

// Keep the 2 Hz compatibility status and lease independent of the event stream.
// Status callbacks run inline during a tick, including brief SUCCESS -> IDLE resets.
class ObservationStream
{
  ros::Publisher publisher_;
  std::vector<std::string> descriptions_;
  std::vector<BT::TreeNode::StatusChangeSubscriber> listeners_;
  std::string changes_;
  std::uint64_t sequence_ = 0;

public:
  ObservationStream(ros::NodeHandle& nh, BT::Tree& tree)
  {
    publisher_ = nh.advertise<std_msgs::String>("/nav/bt/events", 100, true);
    std::map<const BT::TreeNode*, std::pair<int, int>> parents;
    parents[tree.rootNode()] = {-1, 0};
    for (size_t i = 0; i < tree.nodes.size(); ++i)
    {
      auto* node = tree.nodes[i].get();
      if (auto* control = dynamic_cast<BT::ControlNode*>(node))
      {
        int order = 0;
        for (auto* child : control->children()) parents[child] = {int(i+1), order++};
      }
      if (auto* decorator = dynamic_cast<BT::DecoratorNode*>(node))
        parents[decorator->child()] = {int(i+1), 0};
    }
    for (size_t i = 0; i < tree.nodes.size(); ++i)
    {
      auto& node = *tree.nodes[i];
      auto parent = parents.at(&node);
      const std::string id = std::to_string(i+1);
      descriptions_.push_back("{\"id\":" + id + ",\"parent\":" + std::to_string(parent.first) +
          ",\"order\":" + std::to_string(parent.second) +
          ",\"type\":" + jsonString(node.registrationName()) +
          ",\"name\":" + jsonString(node.name()));
      listeners_.push_back(node.subscribeToStatusChange(
          [this, id](BT::TimePoint, const BT::TreeNode&, BT::NodeStatus from, BT::NodeStatus to) {
            if (!changes_.empty()) changes_ += ",";
            changes_ += "{\"id\":" + id + ",\"before\":" + jsonString(statusName(from)) +
                        ",\"after\":" + jsonString(statusName(to)) + "}";
          }));
    }
  }

  bool pending() const { return !changes_.empty(); }

  std::string nodes(const BT::Tree& tree) const
  {
    std::string result = "[";
    for (size_t i = 0; i < descriptions_.size(); ++i)
    {
      if (i) result += ",";
      result += descriptions_[i] + ",\"status\":" + jsonString(statusName(tree.nodes[i]->status())) + "}";
    }
    return result + "]";
  }

  void publish(const std_msgs::String& status)
  {
    std_msgs::String batch;
    batch.data = "{\"seq\":" + std::to_string(++sequence_) +
                 ",\"source_ms\":" + std::to_string(ros::Time::now().toNSec()/1000000) +
                 ",\"changes\":[" + changes_ + "],\"status\":" + status.data + "}";
    publisher_.publish(batch);
    changes_.clear();
  }
};
}  // namespace

int main(int argc, char** argv)
{
  ros::init(argc, argv, "bt_console");
  ros::NodeHandle nh;
  ros::NodeHandle pnh("~");
  g_state.execution_session = std::to_string(ros::WallTime::now().toNSec());

  std::string tree_file;
  pnh.param<std::string>("tree_file", tree_file, "");
  if (tree_file.empty())
  {
    ROS_ERROR("~tree_file is required");
    return 1;
  }

  std::string goal_topic = "/nav/bt/goal";
  std::string pose_topic = "/nav/local/pose";
  std::string out_goal_topic = "/nav/bt/goal_request";
  // ★S2 之后 BT 不写速度★：原来的 stop_topic（/robot/teleop/app_cmd_vel）是把零速塞进
  // 遥测复用器输入，等于 BT 间接控底盘。现在只发公共停止请求，走 Safety 撤权。
  std::string stop_request_topic = "/nav/safety/stop";
  std::string planner_goal_topic = "/nav/global/goal";
  std::string planner_start_topic = "/nav/3d/global/start";
  std::string path_status_topic = "/global_path/status";
  std::string path_topic = "/global_path";
  pnh.param<std::string>("goal_topic", goal_topic, goal_topic);
  pnh.param<std::string>("pose_topic", pose_topic, pose_topic);
  pnh.param<std::string>("out_goal_topic", out_goal_topic, out_goal_topic);
  pnh.param<std::string>("stop_request_topic", stop_request_topic, stop_request_topic);
  pnh.param<std::string>("robot_id", g_state.robot_id, g_state.robot_id);
  pnh.param<std::string>("session_id", g_state.session_id, g_state.session_id);
  pnh.param<std::string>("map_id", g_state.map_id, g_state.map_id);
  {
    int map_version_param = 0;
    pnh.param<int>("map_version", map_version_param, 0);
    g_state.map_version = map_version_param > 0
        ? static_cast<std::uint64_t>(map_version_param) : 0;
  }
  pnh.param<std::string>("capability_version", g_state.capability_version,
                         g_state.capability_version);
  pnh.param<std::string>("reference_type", g_state.reference_type,
                         g_state.reference_type);
  {
    std::string text;
    pnh.param<std::string>("transient_plan_reasons", text, "");
    if (!text.empty()) {
      g_state.transient_reasons.clear();
      std::stringstream stream(text);
      std::string item;
      while (std::getline(stream, item, ',')) {
        if (!item.empty()) g_state.transient_reasons.insert(item);
      }
    }
  }
  pnh.param<bool>("task_enforce", g_state.task_enforce, g_state.task_enforce);
  pnh.param<std::string>("planner_goal_topic", planner_goal_topic, planner_goal_topic);
  pnh.param<std::string>("planner_start_topic", planner_start_topic, planner_start_topic);
  pnh.param<std::string>("path_status_topic", path_status_topic, path_status_topic);
  pnh.param<std::string>("path_topic", path_topic, path_topic);
  pnh.param<double>("arrival_speed_floor_mps", g_state.arrival_speed_floor,
                    g_state.arrival_speed_floor);

  int queue_max = 16;
  pnh.param<int>("queue_max", queue_max, 16);
  g_state.pending.set_max(static_cast<std::size_t>(queue_max < 1 ? 1 : queue_max));

  pnh.param<double>("cancel_ack_timeout", g_state.cancel_ack_timeout, g_state.cancel_ack_timeout);
  pnh.param<std::string>("recovery_mode", g_state.recovery_mode, g_state.recovery_mode);
  pnh.param<bool>("stop_on_terminal_failure", g_state.stop_on_terminal_failure,
                  g_state.stop_on_terminal_failure);
  pnh.param<int>("retry_max", g_state.retry_max, g_state.retry_max);
  pnh.param<double>("retry_delay_s", g_state.retry_delay, g_state.retry_delay);
  if (g_state.recovery_mode != "skip" && g_state.recovery_mode != "retry"
      && g_state.recovery_mode != "replan" && g_state.recovery_mode != "abort")
  {
    ROS_ERROR("~recovery_mode must be skip|retry|replan|abort");
    return 1;
  }
  std::string cancel_input_topic = "/nav/bt/cancel";
  std::string cancel_topic = "/nav/local/cancel";
  std::string cancel_ack_topic = "/nav/local/cancel_ack";
  std::string policy_topic = "/nav/bt/goal_policy";
  std::string mission_topic = "/nav/bt/goal_mission";
  std::string localization_topic;
  pnh.param<std::string>("cancel_input_topic", cancel_input_topic, cancel_input_topic);
  pnh.param<std::string>("cancel_topic", cancel_topic, cancel_topic);
  pnh.param<std::string>("cancel_ack_topic", cancel_ack_topic, cancel_ack_topic);
  pnh.param<std::string>("policy_topic", policy_topic, policy_topic);
  pnh.param<std::string>("mission_topic", mission_topic, mission_topic);
  pnh.param<std::string>("localization_topic", localization_topic, std::string());

  // Optional downstream executor result.  Empty = pose-based arrival.
  std::string planner_result_topic;
  pnh.param<std::string>("planner_result_topic", planner_result_topic, std::string());
  g_state.planner_ack_enabled = !planner_result_topic.empty();
  std::string arrival_topic;
  pnh.param<std::string>("arrival_topic", arrival_topic, std::string());
  g_state.arrival_signal_enabled = !arrival_topic.empty();
  if (g_state.planner_ack_enabled && g_state.arrival_signal_enabled)
  {
    ROS_ERROR("~planner_result_topic and ~arrival_topic are mutually exclusive");
    return 1;
  }

  std::string execution_request_topic, execution_status_topic;
  pnh.param<std::string>("execution_request_topic", execution_request_topic, "");
  pnh.param<std::string>("execution_status_topic", execution_status_topic, "");
  pnh.getParam("recovery_rules", g_state.recovery_rules);
  for (const auto& rule : g_state.recovery_rules)
  {
    if (rule.second != "retry" && rule.second != "replan" &&
        rule.second != "skip" && rule.second != "abort")
    {
      ROS_ERROR("[bt] invalid recovery disposition: %s", rule.second.c_str());
      return 1;
    }
  }
  if (!execution_request_topic.empty())
    g_state.execution_request_pub = nh.advertise<std_msgs::String>(execution_request_topic, 1);
  ros::Subscriber execution_status_sub;
  if (!execution_status_topic.empty())
    execution_status_sub = nh.subscribe<std_msgs::String>(
        execution_status_topic, 10, executionStatusCallback);

  g_state.goal_pub = nh.advertise<geometry_msgs::PoseStamped>(out_goal_topic, 1);
  g_state.planner_goal_pub = nh.advertise<geometry_msgs::PoseStamped>(planner_goal_topic, 1);
  g_state.planner_start_pub = nh.advertise<geometry_msgs::PoseStamped>(planner_start_topic, 1, true);
  // 与 goal 同序、紧邻其前发布：下游按到达顺序配对（单发布者、TCP 保序）
  // ★latched★：后加入的订阅者也能拿到最近一次任务身份；配合"goal 前后各发一次"消除配对竞态
  g_state.goal_meta_pub = nh.advertise<std_msgs::String>(
      pnh.param<std::string>("goal_meta_topic", "/nav/bt/goal_meta"), 10, /*latch=*/true);
  g_state.goal_task_pub = nh.advertise<std_msgs::String>(
      pnh.param<std::string>("goal_task_topic", "/nav/bt/goal_task"), 10, /*latch=*/true);
  g_state.stop_request_pub = nh.advertise<std_msgs::String>(stop_request_topic, 5);
  g_state.cancel_pub = nh.advertise<std_msgs::String>(cancel_topic, 1);
  ros::Publisher status_pub = nh.advertise<std_msgs::String>("/nav/bt/status", 1);
  std::string lease_topic = "/nav/bt/lease";
  pnh.param<std::string>("lease_topic", lease_topic, lease_topic);
  ros::Publisher lease_pub = nh.advertise<std_msgs::Bool>(lease_topic, 1);

  ros::Subscriber goal_sub = nh.subscribe<geometry_msgs::PoseStamped>(
      goal_topic, 1, goalCallback);
  ros::Subscriber pose_sub = nh.subscribe<geometry_msgs::PoseStamped>(
      pose_topic, 1, poseCallback);
  ros::Subscriber path_status_sub = nh.subscribe<std_msgs::String>(
      path_status_topic, 10, pathStatusCallback);
  ros::Subscriber path_sub = nh.subscribe<nav_msgs::Path>(
      path_topic, 1, pathCallback);
  ros::Subscriber planner_ack_sub;
  if (g_state.planner_ack_enabled)
  {
    planner_ack_sub = nh.subscribe<std_msgs::String>(
        planner_result_topic, 1, plannerAckCallback);
    ROS_INFO("[bt] executor ack mode: %s", planner_result_topic.c_str());
  }
  else
  {
    ROS_INFO("[bt] pose-based arrival mode (no planner_result_topic)");
  }
  ros::Subscriber arrival_sub;
  if (g_state.arrival_signal_enabled)
  {
    arrival_sub = nh.subscribe<std_msgs::Bool>(arrival_topic, 1, arrivalCallback);
    ROS_INFO("[bt] external arrival signal mode: %s", arrival_topic.c_str());
  }
  ros::Subscriber cancel_sub = nh.subscribe<std_msgs::String>(
      cancel_input_topic, 1, cancelCallback);
  ros::Subscriber cancel_ack_sub = nh.subscribe<std_msgs::String>(
      cancel_ack_topic, 1, cancelAckCallback);
  // Same topic this node publishes to: we are watching the wire, not listening
  // to ourselves (frames we published are filtered by `self_issued`).
  ros::Subscriber cancel_wire_sub = nh.subscribe<std_msgs::String>(
      cancel_topic, 10, wireCancelCallback);
  ros::Subscriber policy_sub = nh.subscribe<std_msgs::String>(
      policy_topic, 1, policyCallback);
  ros::Subscriber mission_sub = nh.subscribe<std_msgs::String>(
      mission_topic, 16, missionCallback);
  ros::Subscriber localization_sub;
  if (!localization_topic.empty())
  {
    g_state.localization_check = true;
    localization_sub = nh.subscribe<std_msgs::Bool>(
        localization_topic, 1, localizationCallback);
    ROS_INFO("[bt] localization gate: %s", localization_topic.c_str());
  }
  ROS_INFO("[bt] cancel in %s, out %s, ack in %s, policy in %s, mission in %s",
           cancel_input_topic.c_str(), cancel_topic.c_str(),
           cancel_ack_topic.c_str(), policy_topic.c_str(), mission_topic.c_str());

  BT::BehaviorTreeFactory factory;
  factory.registerNodeType<WaitForGoal>("WaitForGoal");
  factory.registerNodeType<RequestPath>("RequestPath");
  factory.registerNodeType<WaitForPath>("WaitForPath");
  factory.registerNodeType<FollowPath>("FollowPath");
  factory.registerNodeType<WaitArrival>("WaitArrival");
  factory.registerNodeType<Dwell>("Dwell");
  factory.registerNodeType<Stop>("Stop");
  factory.registerNodeType<Recovery>("Recovery");
  factory.registerNodeType<CancelStop>("CancelStop");
  factory.registerNodeType<StopExecutor>("StopExecutor");
  factory.registerNodeType<IsCancelled>("IsCancelled");
  factory.registerNodeType<IsNotCancelled>("IsNotCancelled");
  factory.registerNodeType<CheckLocalization>("CheckLocalization");

  BT::Tree tree;
  try
  {
    tree = factory.createTreeFromFile(tree_file);
  }
  catch (const std::exception& error)
  {
    ROS_ERROR_STREAM("failed to load tree " << tree_file << ": " << error.what());
    return 1;
  }

  // ZMQ ports were hard-coded, so a second instance on the same host (another
  // master, a parallel test run, or sim + robot on one box) died in
  // PublisherZMQ on bind.  Defaults keep the previous behaviour.
  int zmq_pub_port = 5555;
  int zmq_sub_port = 5556;
  pnh.param<int>("zmq_pub_port", zmq_pub_port, 5555);
  pnh.param<int>("zmq_sub_port", zmq_sub_port, 5556);
  BT::PublisherZMQ groot_publisher(tree, 25,
                                   static_cast<unsigned>(zmq_pub_port),
                                   static_cast<unsigned>(zmq_sub_port));
  ROS_INFO("[bt] tree loaded: %s", tree_file.c_str());
  ROS_INFO("[bt] planner input %s, status %s", planner_goal_topic.c_str(),
           path_status_topic.c_str());
  ROS_INFO("[bt] Groot2 ZMQ publisher ports %d/%d", zmq_pub_port, zmq_sub_port);

  ObservationStream observations(nh, tree);
  ros::WallRate loop_rate(20.0);
  auto last_status = std::chrono::steady_clock::time_point();
  while (ros::ok())
  {
    tree.tickRoot();
    ros::spinOnce();

    const bool heartbeat =
        std::chrono::duration<double>(std::chrono::steady_clock::now() - last_status).count() >= 0.5;
    if (heartbeat)
    {
      std_msgs::Bool lease;
      lease.data = true;
      lease_pub.publish(lease);
    }
    if (heartbeat || observations.pending())
    {
      std_msgs::String status;
      std::string event, path_state, outcome;
      std::string terminal_failure_event;
      std::uint64_t terminal_failure_seq = 0;
      int terminal_failure_index = 0;
      bool terminal_stop_latch = false;
      bool terminal_stop_recoverable = false;
      std::uint64_t terminal_stop_confirmation_seq = 0;
      bool stop_on_terminal_failure = false;
      std::size_t depth = 0;
      int path_points = 0;
      std::uint64_t goal_seq = 0, current_seq = 0, outcome_seq = 0;
      bool arrival_signal = false;
      const char* planner_mode = "pose";
      bool cancel_requested = false;
      std::string cancel_scope, cancel_ack, recovery_mode, cancel_origin;
      std::uint64_t pending_dropped = 0, external_cancel_seq = 0;
      std::uint64_t wire_foreign_seen = 0, backend_cancel_seen = 0, stray_ack_seen = 0;
      std::uint64_t stale_queue_dropped = 0;
      std::uint64_t task_accepted = 0, task_duplicates = 0, task_rejected = 0;
      std::string task_code, task_req, task_mission, task_session, backend_cancel_reason;
      std::uint64_t task_revision = 0, task_sequence = 0;
      bool leg_active = false;
      int attempts = 0, goal_index = 0, goals_total = 0;
      bool localization_ok = true, localization_check = false;
      {
        std::lock_guard<std::mutex> lock(g_state.mutex);
        event = g_state.last_event;
        outcome = g_state.goal_outcome;
        outcome_seq = g_state.outcome_seq;
        terminal_failure_event = g_state.terminal_failure.event();
        terminal_failure_seq = g_state.terminal_failure.seq();
        terminal_failure_index = g_state.terminal_failure.goal_index();
        terminal_stop_latch = g_state.terminal_stop_latch;
        terminal_stop_recoverable = g_state.terminal_stop_recoverable;
        terminal_stop_confirmation_seq = g_state.terminal_stop_confirmation_seq;
        stop_on_terminal_failure = g_state.stop_on_terminal_failure;
        path_state = pathState();
        path_points = g_state.path_points;
        depth = g_state.pending.depth();
        goal_seq = g_state.goal_seq;
        current_seq = g_state.current_seq;
        arrival_signal = g_state.arrival_signal;
        planner_mode = g_state.planner_ack_enabled ? "ack"
                       : g_state.arrival_signal_enabled ? "signal" : "pose";
        cancel_requested = g_state.cancel_requested;
        cancel_scope = g_state.cancel_scope;
        cancel_ack = g_state.cancel_ack_outcome;
        cancel_origin = g_state.cancel_origin;
        pending_dropped = g_state.pending_dropped;
        external_cancel_seq = g_state.external_cancel_seq;
        wire_foreign_seen = g_state.wire_foreign_seen;
        backend_cancel_seen = g_state.backend_cancel_seen;
        stray_ack_seen = g_state.stray_ack_seen;
        stale_queue_dropped = g_state.stale_queue_dropped;
        leg_active = g_state.has_current;
        recovery_mode = g_state.recovery_mode;
        attempts = g_state.attempts;
        goal_index = g_state.goal_index;
        goals_total = g_state.goals_total;
        localization_ok = g_state.localization_ok;
        localization_check = g_state.localization_check;
        task_accepted = g_state.task_accepted;
        task_duplicates = g_state.task_duplicates;
        task_rejected = g_state.task_rejected;
        task_code = g_state.task_last_code;
        task_req = g_state.task_last_request;
        task_mission = g_state.task_last_mission;
        task_session = g_state.task_last_session;
        task_revision = g_state.task_last_revision;
        task_sequence = g_state.task_last_sequence;
        backend_cancel_reason = g_state.backend_cancel_reason;
      }
      const std::string nodes = observations.nodes(tree);
      status.data = std::string("{\"tree\":\"") +
                    (g_state.execution_request_pub ? "NavigateWithAction" : "NavigateWithPlanner") +
                    "\",\"root\":\"" +
                    statusName(tree.rootNode()->status()) + "\",\"event\":\"" + event +
                    "\",\"queue_depth\":" + std::to_string(depth) +
                    ",\"goal_seq\":" + std::to_string(goal_seq) +
                    ",\"current_seq\":" + std::to_string(current_seq) +
                    ",\"outcome\":\"" + outcome + "\"" +
                    ",\"outcome_seq\":" + std::to_string(outcome_seq) +
                    ",\"terminal_failure\":\"" + terminal_failure_event + "\"" +
                    ",\"terminal_failure_seq\":" + std::to_string(terminal_failure_seq) +
                    ",\"terminal_failure_index\":" + std::to_string(terminal_failure_index) +
                    ",\"terminal_stop_latch\":" + std::string(terminal_stop_latch ? "true" : "false") +
                    ",\"terminal_stop_recoverable\":" + std::string(terminal_stop_recoverable ? "true" : "false") +
                    ",\"terminal_stop_confirmation_seq\":" + std::to_string(terminal_stop_confirmation_seq) +
                    ",\"stop_on_terminal_failure\":" + std::string(stop_on_terminal_failure ? "true" : "false") +
                    ",\"path_state\":\"" + path_state + "\"" +
                    ",\"path_points\":" + std::to_string(path_points) +
                    ",\"planner_mode\":\"" + planner_mode + "\"" +
                    ",\"cancel_requested\":" + std::string(cancel_requested ? "true" : "false") +
                    ",\"cancel_scope\":\"" + cancel_scope + "\"" +
                    ",\"cancel_ack\":\"" + cancel_ack + "\"" +
                    ",\"cancel_origin\":\"" + cancel_origin + "\"" +
                    ",\"external_cancel_seq\":" + std::to_string(external_cancel_seq) +
                    ",\"wire_foreign_seen\":" + std::to_string(wire_foreign_seen) +
                    ",\"backend_cancel_seen\":" + std::to_string(backend_cancel_seen) +
                    ",\"stray_ack_seen\":" + std::to_string(stray_ack_seen) +
                    ",\"stale_queue_dropped\":" + std::to_string(stale_queue_dropped) +
                    ",\"leg_active\":" + std::string(leg_active ? "true" : "false") +
                    ",\"pending_dropped\":" + std::to_string(pending_dropped) +
                    ",\"attempts\":" + std::to_string(attempts) +
                    ",\"recovery_mode\":\"" + recovery_mode + "\"" +
                    ",\"goal_index\":" + std::to_string(goal_index) +
                    ",\"goals_total\":" + std::to_string(goals_total) +
                    ",\"localization_ok\":" + std::string(localization_ok ? "true" : "false") +
                    ",\"localization_check\":" + std::string(localization_check ? "true" : "false") +
                    ",\"arrival_signal\":" + std::string(arrival_signal ? "true" : "false") +
                    ",\"task_accepted\":" + std::to_string(task_accepted) +
                    ",\"task_duplicates\":" + std::to_string(task_duplicates) +
                    ",\"task_rejected\":" + std::to_string(task_rejected) +
                    ",\"task_code\":\"" + task_code + "\"" +
                    ",\"task_request\":\"" + task_req + "\"" +
                    ",\"task_mission\":\"" + task_mission + "\"" +
                    ",\"task_session\":\"" + task_session + "\"" +
                    ",\"task_revision\":" + std::to_string(task_revision) +
                    ",\"task_sequence\":" + std::to_string(task_sequence) +
                    ",\"backend_cancel_reason\":\"" + backend_cancel_reason + "\"" +
                    ",\"nodes\":" + nodes + "}";
      observations.publish(status);
      if (heartbeat)
      {
        status_pub.publish(status);
        last_status = std::chrono::steady_clock::now();
      }
    }
    loop_rate.sleep();
  }
  tree.haltTree();
  std_msgs::Bool lease;
  lease.data = false;
  lease_pub.publish(lease);
  publishStopRequest("bt_shutdown", "all", true);
  return 0;
}
