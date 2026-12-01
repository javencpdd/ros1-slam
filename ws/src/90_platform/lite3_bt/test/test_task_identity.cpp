// Host-only tests for the task identity envelope and admission ledger (R2-04 S1).
#include <lite3_bt/task_identity.hpp>

#include <cassert>
#include <cstdio>
#include <string>

using namespace lite3_bt;

namespace
{

std::string pose_task(const std::string& req, const std::string& mission, int index = 0,
                      int total = 0, std::uint64_t seq = 1, std::uint64_t rev = 1)
{
  std::string text = "req=" + req + ";mission=" + mission + ";session=s1;robot=lite3;gen=0;"
                     "kind=pose;rev=" + std::to_string(static_cast<unsigned long long>(rev)) +
                     ";seq=" + std::to_string(static_cast<unsigned long long>(seq)) +
                     ";x=1;y=2;z=0;yaw=0";
  if (total > 0)
    text += ";index=" + std::to_string(index) + ";total=" + std::to_string(total);
  return text;
}

TaskEnvelope parse_ok(const std::string& text)
{
  TaskEnvelope envelope;
  std::string error;
  const bool ok = parse_task_envelope(text, &envelope, &error);
  if (!ok)
  {
    std::printf("unexpected parse failure: %s (%s)\n", error.c_str(), text.c_str());
    std::abort();
  }
  return envelope;
}

std::string parse_error(const std::string& text)
{
  TaskEnvelope envelope;
  std::string error;
  if (parse_task_envelope(text, &envelope, &error)) return std::string();
  return error;
}

}  // namespace

int main()
{
  // ---- 信封解析：正常路径 ----
  TaskEnvelope envelope = parse_ok(pose_task("r1", "m1", 2, 3, 5, 4));
  assert(envelope.identity.request_id == "r1");
  assert(envelope.identity.mission_id == "m1");
  assert(envelope.identity.session == "s1");
  assert(envelope.identity.robot_id == "lite3");
  assert(envelope.identity.reference == kReferencePose);
  assert(envelope.identity.revision == 4 && envelope.identity.sequence == 5);
  assert(envelope.identity.index == 2 && envelope.identity.total == 3);
  assert(envelope.geometry.has_pose && !envelope.geometry.has_path_fields);
  assert(envelope.geometry.x == 1.0 && envelope.geometry.y == 2.0);

  // 必填项缺失
  assert(parse_error("mission=m1;session=s1;robot=lite3;kind=pose;rev=1;seq=1;x=1;y=2;z=0") ==
         kErrFieldMissing);
  assert(parse_error("req=r1;session=s1;robot=lite3;kind=pose;rev=1;seq=1;x=1;y=2;z=0") ==
         kErrFieldMissing);
  assert(parse_error("req=r1;mission=m1;robot=lite3;kind=pose;rev=1;seq=1;x=1;y=2;z=0") ==
         kErrFieldMissing);
  // 缺执行代次（契约必填）
  assert(parse_error("req=r1;mission=m1;session=s1;robot=lite3;kind=pose;rev=1;seq=1;"
                     "x=1;y=2;z=0") == kErrFieldMissing);
  // 未知键（拼错键名不许静默）
  assert(parse_error("req=r1;mission=m1;session=s1;robot=lite3;gen=0;kind=pose;rev=1;seq=1;"
                     "x=1;y=2;z=0;dwellx=1") == kErrFieldUnknown);
  // 参考类型
  assert(parse_error("req=r1;mission=m1;session=s1;robot=lite3;gen=0;kind=cloud;rev=1;seq=1;"
                     "points=3") == kErrReferenceType);
  // 位姿任务夹带路径字段
  assert(parse_error("req=r1;mission=m1;session=s1;robot=lite3;gen=0;kind=pose;rev=1;seq=1;"
                     "x=1;y=2;z=0;points=3") == kErrReferenceShape);
  // 引用任务缺引用、或夹带位姿
  assert(parse_error("req=r1;mission=m1;session=s1;robot=lite3;gen=0;kind=path_ref;rev=1;seq=1") ==
         kErrFieldMissing);
  // 只有点数不算"可解析引用"（点数不能定位）⇒ 缺项
  assert(parse_error("req=r1;mission=m1;session=s1;robot=lite3;gen=0;kind=path_ref;rev=1;seq=1;"
                     "points=3") == kErrFieldMissing);
  // 有 ref 又夹带位姿 ⇒ 形状错
  assert(parse_error("req=r1;mission=m1;session=s1;robot=lite3;gen=0;kind=path_ref;rev=1;seq=1;"
                     "points=3;ref=mapv1;x=1") == kErrReferenceShape);
  // 序号/总数
  // 声明序号却不声明总数：无法判越界，按缺项拒（helper 只在 total>0 时才写 index）
  assert(parse_error("req=r1;mission=m1;session=s1;robot=lite3;kind=pose;rev=1;seq=1;"
                     "x=1;y=2;z=0;index=2") == kErrFieldMissing);
  assert(parse_error(pose_task("r1", "m1", 4, 3)) == kErrReferenceShape);
  assert(parse_error(pose_task("r1", "m1", 0, 3)) == kErrReferenceShape);
  // 身份串里出现空格/分号
  assert(parse_error("req=r 1;mission=m1;session=s1;robot=lite3;gen=0;kind=pose;rev=1;seq=1;"
                     "x=1;y=2;z=0") == kErrReferenceShape);

  // 引用类任务正常路径
  TaskEnvelope path_envelope = parse_ok("req=p1;mission=m1;session=s1;robot=lite3;gen=2;"
                                        "kind=path_ref;rev=1;seq=2;points=42;ref=mapv1");
  assert(path_envelope.identity.reference == kReferencePath);
  assert(path_envelope.geometry.points == 42 && path_envelope.geometry.ref_id == "mapv1");
  assert(path_envelope.geometry.has_reference && !path_envelope.geometry.has_pose);

  // ---- 准入台账：幂等 ----
  {
    TaskLedger ledger;
    const TaskIdentity id = parse_ok(pose_task("r1", "m1")).identity;
    TaskDecision first = ledger.admit(id, 0.0, false);
    assert(first.verdict == TaskVerdict::ACCEPT && first.code.empty());
    assert(ledger.accepted() == 1);
    // 同一 request 再来一次：报 DUPLICATE（首次结论由 code 承载），且不得再算一次接受
    TaskDecision again = ledger.admit(id, 0.0, false);
    assert(again.verdict == TaskVerdict::DUPLICATE && again.code.empty());
    assert(ledger.accepted() == 1 && ledger.duplicates() == 1);
    assert(ledger.has_live() && ledger.live_mission() == "m1");
  }

  // ---- 准入台账：序号单调 / 重放 ----
  {
    TaskLedger ledger;
    assert(ledger.admit(parse_ok(pose_task("r1", "m1", 0, 0, 5)).identity, 0.0, false).verdict ==
           TaskVerdict::ACCEPT);
    // 同序、不同 request ⇒ 重放
    TaskDecision replay = ledger.admit(parse_ok(pose_task("r2", "m1", 0, 0, 5)).identity, 0.0, false);
    assert(replay.verdict == TaskVerdict::REJECT && replay.code == kErrSequenceReplay);
    // 落后序号 ⇒ 乱序
    TaskDecision behind = ledger.admit(parse_ok(pose_task("r3", "m1", 0, 0, 4)).identity, 0.0, false);
    assert(behind.verdict == TaskVerdict::REJECT && behind.code == kErrSequenceBehind);
    // 前进序号 ⇒ 接受
    assert(ledger.admit(parse_ok(pose_task("r4", "m1", 0, 0, 6)).identity, 0.0, false).verdict ==
           TaskVerdict::ACCEPT);
    assert(ledger.accepted() == 2 && ledger.rejected() == 2);
  }

  // ---- 准入台账：版本只增 ----
  {
    TaskLedger ledger;
    assert(ledger.admit(parse_ok(pose_task("r1", "m1", 0, 0, 1, 7)).identity, 0.0, false).verdict ==
           TaskVerdict::ACCEPT);
    TaskDecision stale = ledger.admit(parse_ok(pose_task("r2", "m1", 0, 0, 2, 6)).identity, 0.0, false);
    assert(stale.verdict == TaskVerdict::REJECT && stale.code == kErrRevisionStale);
    assert(ledger.admit(parse_ok(pose_task("r3", "m1", 0, 0, 3, 8)).identity, 0.0, false).verdict ==
           TaskVerdict::ACCEPT);
  }

  // ---- 准入台账：有效窗 ----
  {
    TaskLedger ledger;
    TaskIdentity id = parse_ok(pose_task("r1", "m1")).identity;
    id.valid_until = 100.0;
    TaskDecision late = ledger.admit(id, 101.0, false);
    assert(late.verdict == TaskVerdict::REJECT && late.code == kErrWindowExpired);
    // 拒绝也要记住：重投返回 DUPLICATE 且带原拒绝码，不许因为重投就翻成接受
    TaskDecision late_again = ledger.admit(id, 0.0, false);
    assert(late_again.verdict == TaskVerdict::DUPLICATE &&
           late_again.code == kErrWindowExpired);
    // 窗内允许
    TaskLedger fresh;
    TaskDecision inside = fresh.admit(id, 99.0, false);
    assert(inside.verdict == TaskVerdict::ACCEPT);
    // 过期结论被记住：同一 request 再来仍拒绝，且不会因为时间回拨而变成通过
    TaskDecision again = fresh.admit(id, 50.0, false);
    assert(again.verdict == TaskVerdict::DUPLICATE && fresh.accepted() == 1);
  }

  // ---- 准入台账：跨 mission 注入 ----
  {
    TaskLedger ledger;
    assert(ledger.admit(parse_ok(pose_task("r1", "m1")).identity, 0.0, false).verdict ==
           TaskVerdict::ACCEPT);
    // 前一个 mission 还在跑：换 mission 必须拒
    TaskDecision intrude = ledger.admit(parse_ok(pose_task("r2", "m2")).identity, 0.0, true);
    assert(intrude.verdict == TaskVerdict::REJECT && intrude.code == kErrMissionMismatch);
    // 换 session 同样拒
    TaskIdentity other_session = parse_ok(pose_task("r3", "m1")).identity;
    other_session.session = "s2";
    other_session.sequence = 9;
    TaskDecision session_intrude = ledger.admit(other_session, 0.0, true);
    assert(session_intrude.verdict == TaskVerdict::REJECT &&
           session_intrude.code == kErrMissionMismatch);
    // 换代次也拒
    TaskIdentity new_gen = parse_ok(pose_task("r4", "m1")).identity;
    new_gen.generation = 1;
    new_gen.sequence = 10;
    assert(ledger.admit(new_gen, 0.0, true).code == kErrMissionMismatch);
  }

  // ---- 准入台账：任务结束后允许换 mission ----
  {
    TaskLedger ledger;
    assert(ledger.admit(parse_ok(pose_task("r1", "m1")).identity, 0.0, false).verdict ==
           TaskVerdict::ACCEPT);
    ledger.release_mission();
    assert(!ledger.has_live());
    TaskDecision next = ledger.admit(parse_ok(pose_task("r2", "m2")).identity, 0.0, false);
    assert(next.verdict == TaskVerdict::ACCEPT);
    assert(ledger.live_mission() == "m2");
  }

  std::printf("TASK IDENTITY OK\n");
  return 0;
}
