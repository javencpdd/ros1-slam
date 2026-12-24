// Host-only checks for terminal-failure lifetime and reset rules.
#include <nav_bt/terminal_failure.hpp>

#include <cassert>
#include <cstdio>

int main()
{
  assert(nav_bt::terminal_event_is_recoverable("recovered_skip"));
  assert(nav_bt::terminal_event_is_recoverable("recovered_abort"));
  assert(nav_bt::terminal_event_is_recoverable("retry_exhausted"));
  assert(nav_bt::terminal_event_is_recoverable("task_reject"));
  assert(!nav_bt::terminal_event_is_recoverable("executor_stop_unconfirmed"));
  assert(!nav_bt::terminal_event_is_recoverable("cancel_ack_fail"));
  assert(!nav_bt::terminal_event_is_recoverable("cancel_unacked"));
  assert(nav_bt::terminal_event_cleared_by_stop_confirmation("executor_stop_unconfirmed"));
  assert(nav_bt::terminal_event_cleared_by_stop_confirmation("cancel_ack_fail"));
  assert(!nav_bt::terminal_event_cleared_by_stop_confirmation("task_reject"));

  nav_bt::TerminalFailureTracker tracker;
  nav_bt::MissionScope mission{"mission_a", "session_1"};
  tracker.record("executor_stop_unconfirmed", 4, 1, mission);
  assert(tracker.terminal_failure_is_safety_latched());
  assert(tracker.blocks_new_mission(true));
  tracker.clear_if_new_mission({"mission_b", "session_2"});
  assert(tracker.active() && tracker.event() == "executor_stop_unconfirmed");
  assert(tracker.blocks_new_mission(true));
  tracker.clear();

  tracker.record("recovered_skip", 2, 1, mission);
  assert(tracker.active());
  assert(!tracker.blocks_execution(false));
  assert(tracker.blocks_execution(true));
  assert(tracker.event() == "recovered_skip");
  assert(tracker.seq() == 2 && tracker.goal_index() == 1);

  // A later queued goal belongs to the same mission and must not erase it.
  tracker.clear_if_new_mission(mission);
  assert(tracker.active() && tracker.event() == "recovered_skip");

  // A new run/session is allowed to clear the latch.
  tracker.clear_if_new_mission({"mission_a", "session_2"});
  assert(!tracker.active() && tracker.event().empty() && tracker.seq() == 0);
  assert(!tracker.blocks_execution(true));

  nav_bt::MissionScope parsed{"mission_b", "session_3"};
  tracker.record("retry_exhausted", 7, 2, parsed);
  tracker.clear();  // explicit operator/single-goal reset path
  assert(!tracker.active());

  // A parse rejection has no mission identity.  The next admitted task is a
  // fresh request and clears it instead of locking the node forever.
  tracker.record("task_reject", 0, 0, nav_bt::MissionScope());
  tracker.clear_if_new_mission(parsed);
  assert(!tracker.active());

  std::printf("TERMINAL FAILURE OK\n");
  return 0;
}
