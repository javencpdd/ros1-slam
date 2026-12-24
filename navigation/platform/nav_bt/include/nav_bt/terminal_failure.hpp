// Persistent terminal-failure latch for the BT status surface.
//
// WaitArrival failures are transient because Recovery may retry or replan.
// Once recovery selects skip/abort/exhaustion, however, the terminal event
// must remain visible even if the tree immediately dequeues another goal.
// This helper is ROS-free so the lifetime rules are host-testable.
#ifndef NAV_BT_TERMINAL_FAILURE_HPP
#define NAV_BT_TERMINAL_FAILURE_HPP

#include <cstdint>
#include <string>

namespace nav_bt
{

inline bool terminal_event_cleared_by_stop_confirmation(const std::string& event)
{
  return event == "executor_stop_unconfirmed" || event == "cancel_ack_fail"
      || event == "cancel_unacked";
}

inline bool terminal_event_is_recoverable(const std::string& event)
{
  return event == "recovered_skip" || event == "recovered_abort"
      || event == "retry_exhausted" || event == "task_reject";
}

struct MissionScope
{
  std::string mission_id;
  std::string session_id;
};

class TerminalFailureTracker
{
public:
  void record(const std::string& event, std::uint64_t seq, int goal_index,
              const MissionScope& scope)
  {
    active_ = true;
    event_ = event;
    seq_ = seq;
    goal_index_ = goal_index;
    scope_ = scope;
  }

  void clear()
  {
    active_ = false;
    event_.clear();
    seq_ = 0;
    goal_index_ = 0;
    scope_ = MissionScope();
  }

  // A mission batch has one mission/session identity.  Recoverable terminal
  // failures clear for a new identity; an unconfirmed-stop safety latch never
  // does and requires an explicit confirmed-stop clear/process restart.
  void clear_if_new_mission(const MissionScope& scope)
  {
    if (!active_ || terminal_failure_is_safety_latched()) return;
    if (scope.mission_id != scope_.mission_id ||
        scope.session_id != scope_.session_id)
      clear();
  }

  bool active() const { return active_; }
  bool terminal_failure_is_safety_latched() const
  {
    return active_ && !terminal_event_is_recoverable(event_);
  }
  bool blocks_execution(bool stop_on_terminal_failure) const
  {
    return stop_on_terminal_failure && active_;
  }
  bool blocks_new_mission(bool stop_on_terminal_failure) const
  {
    return stop_on_terminal_failure && terminal_failure_is_safety_latched();
  }
  const std::string& event() const { return event_; }
  std::uint64_t seq() const { return seq_; }
  int goal_index() const { return goal_index_; }
  const MissionScope& scope() const { return scope_; }

private:
  bool active_ = false;
  std::string event_;
  std::uint64_t seq_ = 0;
  int goal_index_ = 0;
  MissionScope scope_;
};

}  // namespace nav_bt

#endif  // NAV_BT_TERMINAL_FAILURE_HPP
