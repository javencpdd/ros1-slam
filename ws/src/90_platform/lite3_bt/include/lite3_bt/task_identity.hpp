// 任务身份与准入判据（R2-04 S1）。
//
// 为什么要单独一份：BT 以前只认"位姿 + 策略"，任务身份（谁下的、第几版、第几条、
// 属于哪个 mission/session/执行代次）散在三个话题里，靠到达顺序猜。重复投递会被
// 当成两个任务，迟到帧会被当成新任务，跨 mission 的残留会被当成续跑。
//
// 本文件只做两件事，都不碰 ROS：
//   1) 把扁平信封 `<key>=<value>;...` 解析成 `TaskIdentity`（未知键一律拒，避免拼错静默）；
//   2) `TaskLedger` 按身份做准入：幂等（同 request 返回同一结论）、单调（sequence 只增）、
//      版本（revision 不退）、有效窗（ttl）、跨 mission 隔离（mission 在跑时不许换身份）。
//
// 判据全部落在"可比较的整数/字符串"上，不依赖墙钟推进，也不依赖消息到达顺序。
#ifndef LITE3_BT_TASK_IDENTITY_HPP
#define LITE3_BT_TASK_IDENTITY_HPP

#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <map>
#include <string>

#include <lite3_bt/bt_policy.hpp>

namespace lite3_bt
{

// 任务参考类型
static const char* const kReferencePose = "pose";
static const char* const kReferencePath = "path_ref";
static const char* const kReferenceSupport = "support_ref";

// 错误码（拒绝原因，进状态面与日志，便于逐条归因）
static const char* const kErrFieldMissing = "E_TASK_FIELD_MISSING";
static const char* const kErrFieldUnknown = "E_TASK_FIELD_UNKNOWN";
static const char* const kErrReferenceType = "E_TASK_REFERENCE_TYPE";
static const char* const kErrReferenceShape = "E_TASK_REFERENCE_SHAPE";
static const char* const kErrWindowExpired = "E_TASK_WINDOW_EXPIRED";
static const char* const kErrMissionMismatch = "E_TASK_MISSION_MISMATCH";
static const char* const kErrRevisionStale = "E_TASK_REVISION_STALE";
static const char* const kErrSequenceBehind = "E_TASK_SEQUENCE_BEHIND";
static const char* const kErrSequenceReplay = "E_TASK_SEQUENCE_REPLAY";
static const char* const kErrReferenceUnsupported = "E_TASK_REFERENCE_UNSUPPORTED";

struct TaskIdentity
{
  std::string request_id;              // 幂等键，必填
  std::string mission_id;              // 任务族，必填
  std::string session;                 // 执行会话，必填
  std::string robot_id;                // 机器人身份，必填
  std::uint64_t generation = 0;        // 执行代次（与 Safety 的 generation 对齐）
  std::string reference = "pose";      // pose | path_ref | support_ref
  std::uint64_t revision = 1;          // 参考版本，只增
  int index = 0;                       // 多目标序号（1..total，0=未声明）
  int total = 0;                       // 多目标总数（0=未声明）
  std::uint64_t sequence = 0;          // 同一 mission 内的投递序，只增
  double valid_until = 0.0;            // 有效窗终点（epoch 秒；0=不限）
};

struct TaskGeometry
{
  bool has_pose = false;               // x/y/z 齐备
  bool has_reference = false;          // points 或 ref 齐备
  bool has_path_fields = false;        // 出现路径专属字段（非 pose 任务才允许）
  double x = 0.0;
  double y = 0.0;
  double z = 0.0;
  double yaw = 0.0;
  int points = 0;
  std::string ref_id;
};

struct TaskEnvelope
{
  TaskIdentity identity;
  TaskGeometry geometry;
  GoalPolicy policy;                 // 可选的执行策略（dwell/arrival/path/retry/label）
};

namespace detail
{

inline bool parse_u64(const std::string& text, std::uint64_t* out)
{
  if (out == 0 || text.empty()) return false;
  for (std::size_t i = 0; i < text.size(); ++i)
    if (text[i] < '0' || text[i] > '9') return false;
  *out = static_cast<std::uint64_t>(std::strtoull(text.c_str(), 0, 10));
  return true;
}

inline bool parse_f64(const std::string& text, double* out)
{
  if (out == 0 || text.empty()) return false;
  char* end = 0;
  const double value = std::strtod(text.c_str(), &end);
  if (end == 0 || *end != '\0' || !std::isfinite(value)) return false;
  *out = value;
  return true;
}

inline bool parse_i32(const std::string& text, int* out)
{
  if (out == 0 || text.empty()) return false;
  char* end = 0;
  const long value = std::strtol(text.c_str(), &end, 10);
  if (end == 0 || *end != '\0' || value < 0 || value > 1000000) return false;
  *out = static_cast<int>(value);
  return true;
}

// 身份串：只允许 [A-Za-z0-9_.:-]，长度 <= 64。空格与分号会破坏信封结构。
inline bool valid_token(const std::string& text)
{
  if (text.empty() || text.size() > 64) return false;
  for (std::size_t i = 0; i < text.size(); ++i)
  {
    const char c = text[i];
    const bool ok = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
                    (c >= '0' && c <= '9') || c == '_' || c == '.' || c == ':' || c == '-';
    if (!ok) return false;
  }
  return true;
}

}  // namespace detail

// 解析扁平信封。认得的键：
//   req mission session robot gen kind rev index total seq ttl
//   x y z yaw points ref
// 其余一律拒（E_TASK_FIELD_UNKNOWN），缺失必填项拒（E_TASK_FIELD_MISSING）。
inline bool parse_task_envelope(const std::string& text, TaskEnvelope* out, std::string* error)
{
  if (out == 0 || error == 0) return false;
  TaskEnvelope value;
  bool has_req = false, has_mission = false, has_session = false, has_robot = false;
  bool has_kind = false, has_rev = false, has_seq = false, has_gen = false;
  bool has_x = false, has_y = false, has_z = false;
  std::size_t start = 0;
  while (start <= text.size())
  {
    const std::size_t end = text.find(';', start);
    const std::string pair = text.substr(start, end == std::string::npos ? std::string::npos
                                                                        : end - start);
    if (!pair.empty())
    {
      const std::size_t eq = pair.find('=');
      if (eq == std::string::npos)
      {
        *error = kErrFieldUnknown;
        return false;
      }
      const std::string key = pair.substr(0, eq);
      const std::string raw = pair.substr(eq + 1);
      if (key == "req")
      {
        if (!detail::valid_token(raw)) { *error = kErrReferenceShape; return false; }
        value.identity.request_id = raw;
        has_req = true;
      }
      else if (key == "mission")
      {
        if (!detail::valid_token(raw)) { *error = kErrReferenceShape; return false; }
        value.identity.mission_id = raw;
        has_mission = true;
      }
      else if (key == "session")
      {
        if (!detail::valid_token(raw)) { *error = kErrReferenceShape; return false; }
        value.identity.session = raw;
        has_session = true;
      }
      else if (key == "robot")
      {
        if (!detail::valid_token(raw)) { *error = kErrReferenceShape; return false; }
        value.identity.robot_id = raw;
        has_robot = true;
      }
      else if (key == "gen")
      {
        if (!detail::parse_u64(raw, &value.identity.generation))
        {
          *error = kErrReferenceShape;
          return false;
        }
        has_gen = true;
      }
      else if (key == "kind")
      {
        if (raw == kReferencePose || raw == kReferencePath || raw == kReferenceSupport)
        {
          value.identity.reference = raw;
          has_kind = true;
        }
        else
        {
          *error = kErrReferenceType;
          return false;
        }
      }
      else if (key == "rev")
      {
        if (!detail::parse_u64(raw, &value.identity.revision)) { *error = kErrReferenceShape; return false; }
        has_rev = true;
      }
      else if (key == "index")
      {
        if (!detail::parse_i32(raw, &value.identity.index)) { *error = kErrReferenceShape; return false; }
      }
      else if (key == "total")
      {
        if (!detail::parse_i32(raw, &value.identity.total)) { *error = kErrReferenceShape; return false; }
      }
      else if (key == "seq")
      {
        if (!detail::parse_u64(raw, &value.identity.sequence)) { *error = kErrReferenceShape; return false; }
        has_seq = true;
      }
      else if (key == "ttl")
      {
        if (!detail::parse_f64(raw, &value.identity.valid_until)) { *error = kErrReferenceShape; return false; }
      }
      else if (key == "x")
      {
        if (!detail::parse_f64(raw, &value.geometry.x)) { *error = kErrReferenceShape; return false; }
        has_x = true;
      }
      else if (key == "y")
      {
        if (!detail::parse_f64(raw, &value.geometry.y)) { *error = kErrReferenceShape; return false; }
        has_y = true;
      }
      else if (key == "z")
      {
        if (!detail::parse_f64(raw, &value.geometry.z)) { *error = kErrReferenceShape; return false; }
        has_z = true;
      }
      else if (key == "yaw")
      {
        if (!detail::parse_f64(raw, &value.geometry.yaw)) { *error = kErrReferenceShape; return false; }
      }
      else if (key == "points")
      {
        if (!detail::parse_i32(raw, &value.geometry.points) || value.geometry.points < 1)
        {
          *error = kErrReferenceShape;
          return false;
        }
        value.geometry.has_path_fields = true;
      }
      else if (key == "dwell")
      {
        if (!parse_nonnegative(raw, &value.policy.dwell_s)) { *error = kErrReferenceShape; return false; }
      }
      else if (key == "arrival")
      {
        if (!parse_nonnegative(raw, &value.policy.arrival_timeout_s)) { *error = kErrReferenceShape; return false; }
      }
      else if (key == "path")
      {
        if (!parse_nonnegative(raw, &value.policy.path_timeout_s)) { *error = kErrReferenceShape; return false; }
      }
      else if (key == "retry")
      {
        if (!parse_int(raw, &value.policy.retry_max)) { *error = kErrReferenceShape; return false; }
      }
      else if (key == "label")
      {
        if (raw.size() > 80 || raw.find('\n') != std::string::npos) { *error = kErrReferenceShape; return false; }
        value.policy.label = raw;
      }
      else if (key == "ref")
      {
        if (!detail::valid_token(raw)) { *error = kErrReferenceShape; return false; }
        value.geometry.ref_id = raw;
        value.geometry.has_path_fields = true;
      }
      else
      {
        *error = kErrFieldUnknown;
        return false;
      }
    }
    if (end == std::string::npos) break;
    start = end + 1;
  }

  // 执行代次按契约必填：缺了就不知道这条任务属于哪一代执行上下文。
  if (!has_req || !has_mission || !has_session || !has_robot || !has_gen || !has_kind ||
      !has_rev || !has_seq)
  {
    *error = kErrFieldMissing;
    return false;
  }
  value.geometry.has_pose = has_x && has_y && has_z;
  value.geometry.has_reference = value.geometry.has_path_fields;

  const bool pose_kind = value.identity.reference == kReferencePose;
  if (pose_kind)
  {
    if (!value.geometry.has_pose)
    {
      *error = kErrFieldMissing;
      return false;
    }
    // ★非路径任务不得带路径字段★：位姿任务夹带 points/ref 说明发送方在拼一条"半路径"，
    // 收下就等于让下游按路径解释一个位姿任务。
    if (value.geometry.has_path_fields)
    {
      *error = kErrReferenceShape;
      return false;
    }
  }
  else
  {
    // ★引用类任务必须有可解析的 ref★：只有点数不算引用 —— 点数不能定位，
    // 下游拿到的是"零坐标"，等于把 (0,0,0) 当目标执行（二轮 L1 实测的 fail-open）。
    if (value.geometry.ref_id.empty() || value.geometry.points < 1)
    {
      *error = kErrFieldMissing;
      return false;
    }
    // 镜像：引用类任务不得夹带位姿，否则"引用"和"坐标"两套解释同时成立。
    if (has_x || has_y || has_z)
    {
      *error = kErrReferenceShape;
      return false;
    }
  }
  if (value.identity.total > 0)
  {
    if (value.identity.index < 1 || value.identity.index > value.identity.total)
    {
      *error = kErrReferenceShape;
      return false;
    }
  }
  else if (value.identity.index > 0)
  {
    // 声明了序号却不声明总数，无法判断越界，按缺项拒。
    *error = kErrFieldMissing;
    return false;
  }
  // index/total 统一由信封承载，执行策略沿用同一份，避免两处各说一套。
  value.policy.goal_index = value.identity.index;
  value.policy.goals_total = value.identity.total;
  *out = value;
  return true;
}

enum class TaskVerdict { ACCEPT, DUPLICATE, REJECT };

struct TaskDecision
{
  TaskVerdict verdict = TaskVerdict::REJECT;
  std::string code;      // ACCEPT/DUPLICATE 时为空；REJECT 时为错误码
};

// 准入台账。判据只用"已接受的序号/版本"，因此重放、乱序、跨 mission 都能逐条归因。
//
// 幂等：同一 request_id 再次到达，返回与首次相同的结论（ACCEPT 也只入队一次）。
// 隔离：mission 正在跑时，身份不同的任务一律拒（跨 mission 注入）。
class TaskLedger
{
public:
  TaskDecision admit(const TaskIdentity& identity, double now_s, bool mission_running)
  {
    TaskDecision decision;
    last_request_ = identity.request_id;

    const std::map<std::string, Ack>::const_iterator known = acks_.find(identity.request_id);
    if (known != acks_.end())
    {
      // ★重投必须报 DUPLICATE，不能把首次的 ACCEPT 原样返回★：调用方若按"ACCEPT 就入队"
      // 实现，重复投递会被再排一次（2026-12-01 探针实测踩到：accepted=2、duplicates=0）。
      // code 保留首次的拒绝码，便于调用方原样回报。
      decision.verdict = TaskVerdict::DUPLICATE;
      decision.code = known->second.code;
      ++duplicates_;
      last_code_ = decision.code;
      return decision;
    }

    const std::string scope = scope_key(identity);
    decision = judge(identity, scope, now_s, mission_running);
    Ack ack;
    ack.verdict = decision.verdict;
    ack.code = decision.code;
    acks_[identity.request_id] = ack;
    // 有界：长会话里 request 越来越多，只保留最近 512 条——被淘汰的只影响极早的重投
    while (acks_.size() > 512) acks_.erase(acks_.begin());
    last_code_ = decision.code;
    if (decision.verdict == TaskVerdict::ACCEPT)
    {
      ++accepted_;
      last_seq_[scope] = identity.sequence;
      if (identity.revision > last_rev_[scope]) last_rev_[scope] = identity.revision;
      has_live_ = true;
      live_mission_ = identity.mission_id;
      live_session_ = identity.session;
      live_generation_ = identity.generation;
    }
    else
    {
      ++rejected_;
    }
    return decision;
  }

  void release_mission() { has_live_ = false; }

  bool has_live() const { return has_live_; }
  const std::string& live_mission() const { return live_mission_; }
  const std::string& live_session() const { return live_session_; }
  std::uint64_t live_generation() const { return live_generation_; }
  std::uint64_t accepted() const { return accepted_; }
  std::uint64_t duplicates() const { return duplicates_; }
  std::uint64_t rejected() const { return rejected_; }
  std::string last_code() const { return last_code_; }
  std::string last_request() const { return last_request_; }

private:
  struct Ack
  {
    TaskVerdict verdict = TaskVerdict::REJECT;
    std::string code;
  };

  static std::string scope_key(const TaskIdentity& identity)
  {
    return identity.mission_id + "|" + identity.session;
  }

  TaskDecision judge(const TaskIdentity& identity, const std::string& scope, double now_s,
                     bool mission_running)
  {
    TaskDecision decision;
    // 有效窗：过期任务不许在"迟到"之后仍被执行。
    if (identity.valid_until > 0.0 && now_s > identity.valid_until)
    {
      decision.verdict = TaskVerdict::REJECT;
      decision.code = kErrWindowExpired;
      return decision;
    }
    // 跨 mission 注入：前一个任务还没结束就换 mission/session/代次，等于在别人的
    // 执行上下文里塞任务。代次换了说明 Safety 已经换代，同样必须拒。
    if (mission_running && has_live_ &&
        (identity.mission_id != live_mission_ || identity.session != live_session_ ||
         identity.generation != live_generation_))
    {
      decision.verdict = TaskVerdict::REJECT;
      decision.code = kErrMissionMismatch;
      return decision;
    }
    const std::map<std::string, std::uint64_t>::const_iterator seq = last_seq_.find(scope);
    if (seq != last_seq_.end() && identity.sequence <= seq->second)
    {
      // 同序重放与乱序分开报：前者是重复投递，后者是顺序错乱，处置不同。
      decision.verdict = TaskVerdict::REJECT;
      decision.code = identity.sequence == seq->second ? kErrSequenceReplay : kErrSequenceBehind;
      return decision;
    }
    const std::map<std::string, std::uint64_t>::const_iterator rev = last_rev_.find(scope);
    if (rev != last_rev_.end() && identity.revision < rev->second)
    {
      decision.verdict = TaskVerdict::REJECT;
      decision.code = kErrRevisionStale;
      return decision;
    }
    decision.verdict = TaskVerdict::ACCEPT;
    decision.code.clear();
    return decision;
  }

  std::map<std::string, Ack> acks_;                  // request_id -> 首次结论
  std::map<std::string, std::uint64_t> last_seq_;    // mission|session -> 最大已接受序
  std::map<std::string, std::uint64_t> last_rev_;    // mission|session -> 最大已接受版本
  bool has_live_ = false;
  std::string live_mission_;
  std::string live_session_;
  std::uint64_t live_generation_ = 0;
  std::uint64_t accepted_ = 0;
  std::uint64_t duplicates_ = 0;
  std::uint64_t rejected_ = 0;
  std::string last_code_;
  std::string last_request_;
};

}  // namespace lite3_bt

#endif  // LITE3_BT_TASK_IDENTITY_HPP
