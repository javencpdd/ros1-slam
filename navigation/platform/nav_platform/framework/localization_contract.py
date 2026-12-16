"""定位公共契约的纯策略部分（v9.1 R2-03）：状态分类、状态面与健康面的构造。

为什么要单独一层：位姿本身是一条 `PoseStamped`，它携带不了"能不能用"。R2-03 之前
"能不能用"散在 `/nav/local/localization_ok`（Bool）、`localization_status`（自由 JSON）
与 BT 的取消链路里，语义无法核对，也没法让 Safety 公共核心消费。这里把语义定死：

| 事实 | state | reasons |
|---|---|---|
| 还没有任何样本 | unknown | E_LOC_NO_SAMPLE |
| 源戳非法/超前/回退 | unhealthy | E_LOC_STAMP_INVALID |
| 源戳停走（ROS 或墙钟任一超 max_age） | unhealthy | E_LOC_STALE |
| 位置跳变超门值 | unhealthy | E_LOC_JUMP |
| 位姿有效但仍在重定位 | degraded | E_LOC_RELOCALIZING |
| 以上皆无 | healthy | （空） |

约定（不在本模块重打时间戳）：
1. `observed_wall` / `age_s` 全部由调用方传入的**同一时钟**算出，本模块只做分类；
2. `gt_fallback` 恒为 false —— EST 失效就是失效，不允许回落到 GT 继续动；
3. `quality` 是算法自报的能力口径，`state` 是安全侧可消费的口径，两者不互相替代。
"""
STR_SOURCE_STATES = ('healthy', 'degraded', 'unhealthy', 'unknown')
import math

QUALITIES = ('converged', 'relocalizing', 'lost', 'unknown')

TYPE_STATUS = 'v9.localization_status/1'
TYPE_HEALTH = 'v9.health/1'
HEALTH_SOURCE_ID = 'localization'

REASON_NO_SAMPLE = 'E_LOC_NO_SAMPLE'
REASON_STAMP_INVALID = 'E_LOC_STAMP_INVALID'
REASON_STALE = 'E_LOC_STALE'
REASON_JUMP = 'E_LOC_JUMP'
REASON_RELOCALIZING = 'E_LOC_RELOCALIZING'
REASON_LOST = 'E_LOC_LOST'
REASON_NOT_NAV = 'E_LOC_NOT_NAV_SOURCE'
REASON_QUALITY_UNKNOWN = 'E_LOC_QUALITY_UNKNOWN'
# 外参漂移：现场 TF 与模型/外参文件不一致（代码常量在 extrinsics.MODEL_DRIFT）。
REASON_MODEL_DRIFT = 'E_EXTRINSIC_MODEL_DRIFT'


def classify(sample_present, fresh, stamp_ok=True, jump=False, reported_quality='converged'):
    """把事实与算法自报质量折成 (state, quality, reasons)。

    顺序有意为之：先"没有数据"，再"数据不可信"，最后才是"数据可用但状态降级"。
    跳变优先于重定位：跳变是已发生的位置错误，重定位只是过程态。
    `reported_quality` 取算法自报值（`QUALITIES`）——本模块只做映射，不替算法判质量。

    """
    if not sample_present:
        return 'unknown', 'unknown', (REASON_NO_SAMPLE,)
    if not stamp_ok:
        return 'unhealthy', 'lost', (REASON_STAMP_INVALID,)
    if jump:
        # 跳变先于"过期"：跳变样本被拒收之后，位姿自然也跟着变旧，
        # 但根因是跳变。先报过期会把成因藏起来（L1 实跑就是这个现象）。
        return 'unhealthy', 'lost', (REASON_JUMP,)
    if not fresh:
        return 'unhealthy', 'lost', (REASON_STALE,)
    if reported_quality == 'lost':
        # 算法自报丢失：位姿仍可能"新鲜"，但它已经不是可用依据。
        return 'unhealthy', 'lost', (REASON_LOST,)
    if reported_quality == 'relocalizing':
        return 'degraded', 'relocalizing', (REASON_RELOCALIZING,)
    if reported_quality != 'converged':
        # 算法没有声明"已收敛"（含 unknown）就不能当健康源：宁可降级让 Safety 撤权，
        # 也不许把未声明的质量当成 converged 放行。
        return 'degraded', 'unknown', (REASON_QUALITY_UNKNOWN,)
    return 'healthy', 'converged', ()


class StatusError(Exception):
    def __init__(self, code, detail):
        super().__init__('%s: %s' % (code, detail))
        self.code = code
        self.detail = detail


def _number(value, where):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise StatusError('E_LOC_STATUS_FIELD', '%s must be a number' % where)
    number = float(value)
    # 非有限值必须是"缺失"（None），不能伪装成一个数字。
    if not math.isfinite(number):
        raise StatusError('E_LOC_STATUS_FIELD', '%s is not finite' % where)
    return number


def status_payload(source_id, state, quality, frame, src_stamp, observed_wall, age_s,
                   fresh, reasons=(), extrinsics=None, rejected=None, samples=0,
                   jump_gap_m=None, duplicate=0, navigation_allowed=None,
                   model_check=None):
    """构造 `v9.localization_status/1`。字段少了就抛，不给默认值掩盖缺项。"""
    if not isinstance(source_id, str) or not source_id.strip():
        raise StatusError('E_LOC_STATUS_FIELD', 'source_id must be a non-empty string')
    if state not in STR_SOURCE_STATES:
        raise StatusError('E_LOC_STATUS_FIELD', 'state %r not in %s' % (state, list(STR_SOURCE_STATES)))
    if quality not in QUALITIES:
        raise StatusError('E_LOC_STATUS_FIELD', 'quality %r not in %s' % (quality, list(QUALITIES)))
    if not isinstance(frame, str) or not frame.strip():
        raise StatusError('E_LOC_STATUS_FIELD', 'frame must be a non-empty string')
    reasons = list(reasons)
    if len(set(reasons)) != len(reasons):
        raise StatusError('E_LOC_STATUS_FIELD', 'reasons must be unique')
    if state == 'healthy' and reasons:
        raise StatusError('E_LOC_STATUS_FIELD', 'healthy status must not carry reasons')
    if state in ('unhealthy', 'degraded') and not reasons:
        raise StatusError('E_LOC_STATUS_FIELD', '%s status needs at least one reason' % state)
    unknown_reason = [item for item in reasons if item not in REASONS]
    if unknown_reason:
        raise StatusError('E_LOC_STATUS_FIELD', 'unknown reason codes %s' % unknown_reason)
    # 自洽性：healthy 必须 fresh；unknown 必然是"没有可用样本"，不可能 fresh。
    if state == 'healthy' and not fresh:
        raise StatusError('E_LOC_STATUS_FIELD', 'healthy status must be fresh')
    if state == 'unknown' and fresh:
        raise StatusError('E_LOC_STATUS_FIELD', 'unknown status cannot be fresh')
    payload = {
        'type_id': TYPE_STATUS,
        'schema_version': 1,
        'source_id': source_id,
        'state': state,
        'quality': quality,
        'frame': frame,
        'src_stamp': None if src_stamp is None else _number(src_stamp, 'src_stamp'),
        'observed_wall': _number(observed_wall, 'observed_wall'),
        'age_s': None if age_s is None else _number(age_s, 'age_s'),
        'fresh': bool(fresh),
        'reasons': reasons,
        # 恒 false：EST 失效就是失效，契约里没有"回落到 GT"这一档。
        'gt_fallback': False,
        'samples': int(samples),
        'duplicate': int(duplicate),
        'rejected': dict(rejected or {}),
        # 兼容旧消费面：`ok` 与 state 同源派生，不是第二个判据。
        'ok': state == 'healthy',
    }
    if navigation_allowed is not None:
        payload['navigation_allowed'] = bool(navigation_allowed)
    if model_check is not None:
        payload['model_check'] = str(model_check)
    if jump_gap_m is not None:
        payload['jump_gap_m'] = _number(jump_gap_m, 'jump_gap_m')
    if extrinsics is not None:
        payload['extrinsics'] = extrinsics
    return payload


def health_payload(status, ttl_s, detail=None):
    """把定位状态面折成 Safety 公共核心能吃的 `v9.health/1`。

    不新增契约：Safety 已有健康事实通道，定位只是其中一个来源（source_id=localization）。
    这样"定位异常撤权"不需要 BT 参与，也不需要 Safety 认识定位算法。
    """
    if not isinstance(status, dict) or status.get('type_id') != TYPE_STATUS:
        raise StatusError('E_LOC_STATUS_FIELD', 'health needs a localization status payload')
    state = status.get('state')
    if state not in STR_SOURCE_STATES:
        raise StatusError('E_LOC_STATUS_FIELD', 'state %r not in %s' % (state, list(STR_SOURCE_STATES)))
    ttl = _number(ttl_s, 'ttl_s')
    if not 0.001 <= ttl <= 60.0:
        raise StatusError('E_LOC_STATUS_FIELD', 'ttl_s out of range')
    payload = {
        'type_id': TYPE_HEALTH,
        'schema_version': 1,
        'source_id': HEALTH_SOURCE_ID,
        'state': state,
        'observed_wall': _number(status.get('observed_wall'), 'observed_wall'),
        'ttl_s': ttl,
        'reasons': list(status.get('reasons') or []),
    }
    if detail:
        payload['detail'] = str(detail)[:256]
    return payload


def resolve_source(requested, allow_gt_source=False):
    """定位源白名单；`sim_gt` 只在显式夹具里允许，杜绝"定位丢了就用真值"的静默回落。"""
    allowed = {'faster_lio', 'hdl', 'mcl_3dl', 'ndt'}
    if requested == 'sim_gt':
        if not allow_gt_source:
            raise StatusError('E_LOC_GT_SOURCE', 'sim_gt source requires explicit allow_gt_source')
        return requested
    if requested not in allowed:
        raise StatusError('E_LOC_SOURCE_UNKNOWN', 'unsupported source %r' % (requested,))
    return requested


# 状态面/健康面上允许出现的原因码全集；schema 的 enum 与此一致（有测试守）。
REASONS = (REASON_NO_SAMPLE, REASON_STAMP_INVALID, REASON_STALE, REASON_JUMP,
           REASON_RELOCALIZING, REASON_LOST, REASON_NOT_NAV, REASON_QUALITY_UNKNOWN,
           REASON_MODEL_DRIFT)

__all__ = ['STR_SOURCE_STATES', 'QUALITIES', 'REASONS', 'TYPE_STATUS', 'TYPE_HEALTH',
           'HEALTH_SOURCE_ID', 'REASON_NO_SAMPLE', 'REASON_STAMP_INVALID', 'REASON_STALE',
           'REASON_JUMP', 'REASON_RELOCALIZING', 'REASON_LOST', 'REASON_NOT_NAV',
           'REASON_QUALITY_UNKNOWN', 'REASON_MODEL_DRIFT',
           'StatusError', 'classify', 'status_payload', 'health_payload', 'resolve_source']
