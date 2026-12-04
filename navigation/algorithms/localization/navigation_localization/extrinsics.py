"""机器人外参唯一真源（schema v2）：单文件、多 Profile、选择与派生。

职责边界（2026-12-05 真人裁定）：
- 标定数据本身归 Robots（`lite3_calibration` 包里的 JSON）；
- Profile 选择归 Assembly（`nav_platform.assembly.calibration`）；
- 本模块只提供加载、结构校验、按显式身份解析与 T2 唯一派生。

v2 与 v1 的差别不是"多一个可选字段"，而是把 **运行域与估计模式** 变成 Profile
身份的一部分：
  · 生产 Profile：`execution_mode=real_robot`，`body_from_sensor` 为工厂标定值，
    `estimator.extrinsic_est_en=true`，`t2_status=nominal_pending_field_freeze`；
  · 仿真 Profile：`execution_mode=simulation`，`body_from_sensor=identity`（已核实
    仿真 LIO 的 body 与雷达重合），并显式 `allow_identity_body=true`；
    `estimator.extrinsic_est_en=false`，`t2_status=exact`。
`body_from_sensor=identity` 不等于 T2 是单位变换：T2 仍由
`base_from_sensor ∘ inverse(body_from_sensor)` 派生。

硬约束：
1. 只接受 schema v2；v1 直接拒绝，不保留双版本加载；
2. 缺键、非有限、重复 `calibration_id`、生产 body 恒等未声明、frame 重名一律拒绝；
3. `select()` 必须由 execution_mode / robot_model / sensor_set / estimator mode /
   extrinsic_est_en（以及可选的 robot_id / calibration_id）唯一命中；缺失、歧义、
   跨域混用、估计模式不符都拒绝；
4. T2 只从 `body_to_base()` 派生，调用方不得自己拼数值。
"""
import hashlib
import json
import math

from . import pose_contract as pc

SCHEMA_VERSION = 2
IDENTITY_EPS = 1e-9
MATCH_EPS = 1e-6
MODEL_DRIFT = 'E_EXTRINSIC_MODEL_DRIFT'
EXECUTION_MODES = ('simulation', 'real_robot')
T2_STATUSES = ('exact', 'nominal_pending_field_freeze')
FACET_KEYS = ('execution_mode', 'robot_model', 'sensor_set', 'estimator_mode',
              'extrinsic_est_en')
PROFILE_KEYS = {'calibration_id', 'applies_to', 'estimator', 'body_from_sensor',
                'allow_identity_body'}
APPLIES_KEYS = {'robot_model', 'sensor_set', 'execution_mode', 'robot_ids'}
ESTIMATOR_KEYS = {'mode', 'extrinsic_est_en', 't2_status'}


class ExtrinsicError(Exception):
    """外参不可用；code 供状态面与证据引用。"""

    def __init__(self, code, detail):
        super().__init__('%s: %s' % (code, detail))
        self.code = code
        self.detail = detail


def _finite(value, where):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ExtrinsicError('E_EXTRINSIC_FIELD', '%s must be a number' % where)
    number = float(value)
    if not math.isfinite(number):
        raise ExtrinsicError('E_EXTRINSIC_FIELD', '%s is not finite' % where)
    return number


def _vector(value, where, size=3):
    if not isinstance(value, (list, tuple)) or len(value) != size:
        raise ExtrinsicError('E_EXTRINSIC_FIELD',
                             '%s must be a list of %d numbers' % (where, size))
    return tuple(_finite(item, '%s[%d]' % (where, index)) for index, item in enumerate(value))


def _text(value, where):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ExtrinsicError('E_EXTRINSIC_FIELD', '%s must be a non-empty trimmed string' % where)
    return value


def _flag(value, where):
    if not isinstance(value, bool):
        raise ExtrinsicError('E_EXTRINSIC_FIELD', '%s must be a boolean' % where)
    return value


def _is_identity(xyz, rpy, eps=IDENTITY_EPS):
    return (all(abs(item) <= eps for item in xyz)
            and all(abs(item) <= eps for item in rpy))


def _pose_block(value, where):
    if not isinstance(value, dict) or set(value) - {'xyz', 'rpy'}:
        raise ExtrinsicError('E_EXTRINSIC_FIELD', '%s must be an object with xyz/rpy' % where)
    return _vector(value.get('xyz'), where + '.xyz'), _vector(value.get('rpy'), where + '.rpy')


class Profile:
    """一个标定身份：适用面 + 估计模式 + body 安装值。"""

    __slots__ = ('calibration_id', 'robot_model', 'sensor_set', 'execution_mode',
                 'robot_ids', 'estimator_mode', 'extrinsic_est_en', 't2_status',
                 'body_from_sensor_xyz', 'body_from_sensor_rpy', 'allow_identity_body')

    def __init__(self, calibration_id, applies_to, estimator, body_xyz, body_rpy,
                 allow_identity_body):
        self.calibration_id = calibration_id
        self.robot_model = applies_to['robot_model']
        self.sensor_set = applies_to['sensor_set']
        self.execution_mode = applies_to['execution_mode']
        self.robot_ids = applies_to.get('robot_ids')
        self.estimator_mode = estimator['mode']
        self.extrinsic_est_en = estimator['extrinsic_est_en']
        self.t2_status = estimator['t2_status']
        self.body_from_sensor_xyz = body_xyz
        self.body_from_sensor_rpy = body_rpy
        self.allow_identity_body = allow_identity_body

    def facets(self):
        return {
            'execution_mode': self.execution_mode,
            'robot_model': self.robot_model,
            'sensor_set': self.sensor_set,
            'estimator_mode': self.estimator_mode,
            'extrinsic_est_en': self.extrinsic_est_en,
        }

    def applies(self, execution_mode, robot_model, sensor_set, estimator_mode,
                extrinsic_est_en, robot_id):
        if (self.execution_mode, self.robot_model, self.sensor_set,
                self.estimator_mode, self.extrinsic_est_en) != (
                    execution_mode, robot_model, sensor_set, estimator_mode, extrinsic_est_en):
            return False
        if self.robot_ids is not None and robot_id not in self.robot_ids:
            return False
        return True


class CalibrationDocument:
    """v2 文档：公共几何 + Profile 列表。"""

    __slots__ = ('schema_version', 'base_frame', 'sensor_frame', 'body_frame',
                 'base_from_sensor_xyz', 'base_from_sensor_rpy', 'profiles', 'source')

    def __init__(self, schema_version, frames, base_xyz, base_rpy, profiles, source):
        self.schema_version = schema_version
        self.base_frame = frames['base']
        self.sensor_frame = frames['sensor']
        self.body_frame = frames['body']
        self.base_from_sensor_xyz = base_xyz
        self.base_from_sensor_rpy = base_rpy
        self.profiles = tuple(profiles)
        self.source = source


class ResolvedExtrinsics:
    """已选中的有效外参视图；数值核与 v1 调用面保持兼容。"""

    __slots__ = ('schema_version', 'calibration_id', 'base_frame', 'sensor_frame',
                 'body_frame', 'base_from_sensor_xyz', 'base_from_sensor_rpy',
                 'body_from_sensor_xyz', 'body_from_sensor_rpy', 'robot_model',
                 'sensor_set', 'execution_mode', 'robot_ids', 'estimator_mode',
                 'extrinsic_est_en', 't2_status', 'allow_identity_body', 'source')

    def __init__(self, document, profile):
        self.schema_version = document.schema_version
        self.calibration_id = profile.calibration_id
        self.base_frame = document.base_frame
        self.sensor_frame = document.sensor_frame
        self.body_frame = document.body_frame
        self.base_from_sensor_xyz = document.base_from_sensor_xyz
        self.base_from_sensor_rpy = document.base_from_sensor_rpy
        self.body_from_sensor_xyz = profile.body_from_sensor_xyz
        self.body_from_sensor_rpy = profile.body_from_sensor_rpy
        self.robot_model = profile.robot_model
        self.sensor_set = profile.sensor_set
        self.execution_mode = profile.execution_mode
        self.robot_ids = profile.robot_ids
        self.estimator_mode = profile.estimator_mode
        self.extrinsic_est_en = profile.extrinsic_est_en
        self.t2_status = profile.t2_status
        self.allow_identity_body = profile.allow_identity_body
        self.source = document.source

    def core(self):
        """只含数值与身份字段的规范视图；`_doc` 之类注释键不进指纹。"""
        return {
            'schema_version': self.schema_version,
            'calibration_id': self.calibration_id,
            'frames': {'base': self.base_frame, 'sensor': self.sensor_frame,
                       'body': self.body_frame},
            'base_from_sensor': {'xyz': list(self.base_from_sensor_xyz),
                                 'rpy': list(self.base_from_sensor_rpy)},
            'body_from_sensor': {'xyz': list(self.body_from_sensor_xyz),
                                 'rpy': list(self.body_from_sensor_rpy)},
            'applies_to': {'robot_model': self.robot_model, 'sensor_set': self.sensor_set,
                           'execution_mode': self.execution_mode,
                           'robot_ids': None if self.robot_ids is None else list(self.robot_ids)},
            'estimator': {'mode': self.estimator_mode,
                          'extrinsic_est_en': self.extrinsic_est_en,
                          't2_status': self.t2_status},
        }


def _parse_profile(raw, index, where):
    if not isinstance(raw, dict):
        raise ExtrinsicError('E_EXTRINSIC_FIELD', '%s.profiles[%d] must be an object'
                             % (where, index))
    unknown = set(raw) - PROFILE_KEYS
    if unknown:
        raise ExtrinsicError('E_EXTRINSIC_FIELD', '%s.profiles[%d] has unknown keys %s'
                             % (where, index, sorted(unknown)))
    calibration_id = _text(raw.get('calibration_id'), 'profiles[%d].calibration_id' % index)
    applies = raw.get('applies_to')
    if not isinstance(applies, dict) or set(applies) - APPLIES_KEYS:
        raise ExtrinsicError('E_EXTRINSIC_FIELD',
                             'profiles[%d].applies_to must contain only %s'
                             % (index, sorted(APPLIES_KEYS)))
    execution_mode = applies.get('execution_mode')
    if execution_mode not in EXECUTION_MODES:
        raise ExtrinsicError('E_EXTRINSIC_FIELD',
                             'profiles[%d].applies_to.execution_mode %r not in %s'
                             % (index, execution_mode, EXECUTION_MODES))
    robot_model = _text(applies.get('robot_model'), 'profiles[%d].applies_to.robot_model' % index)
    sensor_set = _text(applies.get('sensor_set'), 'profiles[%d].applies_to.sensor_set' % index)
    robot_ids = applies.get('robot_ids')
    if robot_ids is not None:
        if (not isinstance(robot_ids, list) or not robot_ids
                or any(not isinstance(item, str) or not item.strip() or item != item.strip()
                       for item in robot_ids)
                or len(set(robot_ids)) != len(robot_ids)):
            raise ExtrinsicError('E_EXTRINSIC_FIELD',
                                 'profiles[%d].applies_to.robot_ids must be unique non-empty strings'
                                 % index)
    estimator = raw.get('estimator')
    if not isinstance(estimator, dict) or set(estimator) - ESTIMATOR_KEYS:
        raise ExtrinsicError('E_EXTRINSIC_FIELD',
                             'profiles[%d].estimator must contain exactly %s'
                             % (index, sorted(ESTIMATOR_KEYS)))
    estimator_mode = _text(estimator.get('mode'), 'profiles[%d].estimator.mode' % index)
    extrinsic_est_en = _flag(estimator.get('extrinsic_est_en'),
                             'profiles[%d].estimator.extrinsic_est_en' % index)
    t2_status = estimator.get('t2_status')
    if t2_status not in T2_STATUSES:
        raise ExtrinsicError('E_EXTRINSIC_FIELD',
                             'profiles[%d].estimator.t2_status %r not in %s'
                             % (index, t2_status, T2_STATUSES))
    body_xyz, body_rpy = _pose_block(raw.get('body_from_sensor'),
                                     'profiles[%d].body_from_sensor' % index)
    allow_identity_body = raw.get('allow_identity_body', False)
    if _is_identity(body_xyz, body_rpy) and allow_identity_body is not True:
        raise ExtrinsicError(
            'E_EXTRINSIC_IDENTITY',
            'profiles[%d] body_from_sensor is identity without "allow_identity_body": true'
            % index)
    if allow_identity_body is not False and allow_identity_body is not True:
        raise ExtrinsicError('E_EXTRINSIC_FIELD',
                             'profiles[%d].allow_identity_body must be boolean' % index)
    return Profile(calibration_id,
                   {'robot_model': robot_model, 'sensor_set': sensor_set,
                    'execution_mode': execution_mode, 'robot_ids': robot_ids},
                   {'mode': estimator_mode, 'extrinsic_est_en': extrinsic_est_en,
                    't2_status': t2_status},
                   body_xyz, body_rpy, allow_identity_body)


def parse(document, source='<inline>'):
    """把已解析的 v2 JSON 字典折成 CalibrationDocument；结构不合即拒。"""
    if not isinstance(document, dict):
        raise ExtrinsicError('E_EXTRINSIC_FIELD', 'extrinsics must be an object')
    version = document.get('schema_version')
    if isinstance(version, bool) or version != SCHEMA_VERSION:
        raise ExtrinsicError(
            'E_EXTRINSIC_SCHEMA',
            'schema_version %r != %d (v1 has been retired; migrate to v2)'
            % (version, SCHEMA_VERSION))
    frames = document.get('frames')
    if not isinstance(frames, dict):
        raise ExtrinsicError('E_EXTRINSIC_FIELD', 'frames must be an object')
    base_frame = _text(frames.get('base'), 'frames.base')
    sensor_frame = _text(frames.get('sensor'), 'frames.sensor')
    body_frame = _text(frames.get('body'), 'frames.body')
    if len({base_frame, sensor_frame, body_frame}) != 3:
        raise ExtrinsicError('E_EXTRINSIC_FIELD',
                             'frames must be three distinct names, got %s'
                             % [base_frame, sensor_frame, body_frame])
    base_xyz, base_rpy = _pose_block(document.get('base_from_sensor'), 'base_from_sensor')
    if _is_identity(base_xyz, base_rpy):
        # 传感器装在 base 原点且零姿态 ⇒ 未标定；放行它等于让整条链偏 0.3 m 而无声。
        raise ExtrinsicError('E_EXTRINSIC_IDENTITY',
                             'base_from_sensor is identity: sensor mounting is not calibrated')
    raw_profiles = document.get('profiles')
    if not isinstance(raw_profiles, list) or not raw_profiles:
        raise ExtrinsicError('E_EXTRINSIC_FIELD', 'profiles must be a non-empty list')
    profiles = [_parse_profile(item, index, source) for index, item in enumerate(raw_profiles)]
    identifiers = [profile.calibration_id for profile in profiles]
    if len(set(identifiers)) != len(identifiers):
        raise ExtrinsicError('E_EXTRINSIC_PROFILE_ID',
                             'duplicate calibration_id in profiles: %s' % identifiers)
    return CalibrationDocument(SCHEMA_VERSION,
                               {'base': base_frame, 'sensor': sensor_frame, 'body': body_frame},
                               base_xyz, base_rpy, profiles, source)


def load(path):
    """从文件加载 v2；读不到/不是 JSON 也按不可用处理（不猜）。"""
    try:
        with open(path, 'r', encoding='utf-8') as stream:
            document = json.load(stream)
    except (OSError, ValueError) as error:
        raise ExtrinsicError('E_EXTRINSIC_IO', '%s: %s' % (path, error))
    return parse(document, source=path)


def select(document, execution_mode, robot_model, sensor_set, estimator_mode,
           extrinsic_est_en, robot_id=None, calibration_id=None):
    """按运行域 + 机器人型号 + 传感器组合 + 估计模式唯一解析 Profile。

    `calibration_id` 显式给出时还要复核适用面：id 属于另一个运行域/估计模式
    一律按跨域混用拒绝，而不是"按 id 找到就放行"。
    """
    if execution_mode not in EXECUTION_MODES:
        raise ExtrinsicError('E_EXTRINSIC_PROFILE_MISMATCH',
                             'execution_mode %r not in %s' % (execution_mode, EXECUTION_MODES))
    robot_model = _text(robot_model, 'selection.robot_model')
    sensor_set = _text(sensor_set, 'selection.sensor_set')
    estimator_mode = _text(estimator_mode, 'selection.estimator_mode')
    extrinsic_est_en = _flag(extrinsic_est_en, 'selection.extrinsic_est_en')
    if robot_id is not None:
        robot_id = _text(robot_id, 'selection.robot_id')
    by_id = None
    if calibration_id is not None:
        calibration_id = _text(calibration_id, 'selection.calibration_id')
        matches = [profile for profile in document.profiles
                   if profile.calibration_id == calibration_id]
        if not matches:
            raise ExtrinsicError('E_EXTRINSIC_PROFILE_ID',
                                 'calibration_id %r not in %s'
                                 % (calibration_id, document.source))
        by_id = matches[0]
        if not by_id.applies(execution_mode, robot_model, sensor_set, estimator_mode,
                             extrinsic_est_en, robot_id):
            raise ExtrinsicError(
                'E_EXTRINSIC_PROFILE_MISMATCH',
                'calibration_id %r does not apply to %s/%s/%s/%s/extrinsic_est_en=%s/robot=%s'
                % (calibration_id, execution_mode, robot_model, sensor_set, estimator_mode,
                   extrinsic_est_en, robot_id))
        return ResolvedExtrinsics(document, by_id)
    matches = [profile for profile in document.profiles
               if profile.applies(execution_mode, robot_model, sensor_set, estimator_mode,
                                  extrinsic_est_en, robot_id)]
    if not matches:
        raise ExtrinsicError(
            'E_EXTRINSIC_NO_PROFILE',
            'no profile for %s/%s/%s/%s/extrinsic_est_en=%s/robot=%s in %s'
            % (execution_mode, robot_model, sensor_set, estimator_mode,
               extrinsic_est_en, robot_id, document.source))
    if len(matches) > 1:
        raise ExtrinsicError('E_EXTRINSIC_AMBIGUOUS',
                             'profiles %s all match %s/%s/%s/%s/extrinsic_est_en=%s/robot=%s'
                             % ([profile.calibration_id for profile in matches],
                                execution_mode, robot_model, sensor_set, estimator_mode,
                                extrinsic_est_en, robot_id))
    return ResolvedExtrinsics(document, matches[0])


def resolve(document, calibration_id, execution_mode, robot_model, sensor_set, estimator_mode,
            extrinsic_est_en, robot_id=None):
    """按显式 id 解析并复核适用面；节点/消费者用它防止跨域注入。"""
    return select(document, execution_mode, robot_model, sensor_set, estimator_mode,
                  extrinsic_est_en, robot_id=robot_id, calibration_id=calibration_id)


def body_to_base(extrinsics):
    """T2：body → base_link 的刚体变换（7 元组）。这是全项目唯一的派生入口。"""
    return pc.body_to_base_from_pair(extrinsics.base_from_sensor_xyz,
                                    extrinsics.base_from_sensor_rpy,
                                    extrinsics.body_from_sensor_xyz,
                                    extrinsics.body_from_sensor_rpy)


def body_to_base_rpy(extrinsics):
    """T2 的 (xyz, rpy) 视图；rpy 供参数面与证据阅读，不参与计算。"""
    pose = body_to_base(extrinsics)
    return tuple(pose[:3]), pc.rpy_from_quat(pose[3:])


def digest(extrinsics):
    """数值核 + Profile 身份的 sha256：证明 TF、位姿与选择结果同源。"""
    blob = json.dumps(extrinsics.core(), sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()


def check_observed(extrinsics, observed_xyz, observed_rpy, eps=MATCH_EPS):
    """把现场 TF 读到的 base←sensor 与文件比对；返回 (ok, detail)。"""
    try:
        observed_xyz = _vector(observed_xyz, 'observed.xyz')
        observed_rpy = _vector(observed_rpy, 'observed.rpy')
    except ExtrinsicError as error:
        return False, error.code
    worst = max([abs(a - b) for a, b in zip(observed_xyz, extrinsics.base_from_sensor_xyz)]
                + [abs(a - b) for a, b in zip(observed_rpy, extrinsics.base_from_sensor_rpy)])
    if worst > eps:
        return False, MODEL_DRIFT
    return True, 'ok'


def describe(extrinsics):
    """给状态面/证据用的只读快照：名义 Profile 与有效 T2 分开写。"""
    xyz, rpy = body_to_base_rpy(extrinsics)
    t2_identity = _is_identity(xyz, rpy, eps=MATCH_EPS)
    return {
        'schema_version': extrinsics.schema_version,
        'calibration_id': extrinsics.calibration_id,
        'digest': digest(extrinsics),
        'source': extrinsics.source,
        'frames': {'base': extrinsics.base_frame, 'sensor': extrinsics.sensor_frame,
                   'body': extrinsics.body_frame},
        'applies_to': {'robot_model': extrinsics.robot_model,
                       'sensor_set': extrinsics.sensor_set,
                       'execution_mode': extrinsics.execution_mode,
                       'robot_ids': (None if extrinsics.robot_ids is None
                                     else list(extrinsics.robot_ids))},
        'estimator': {'mode': extrinsics.estimator_mode,
                      'extrinsic_est_en': extrinsics.extrinsic_est_en},
        't2_status': extrinsics.t2_status,
        'base_from_sensor': {'xyz': list(extrinsics.base_from_sensor_xyz),
                             'rpy': list(extrinsics.base_from_sensor_rpy)},
        'nominal_body_from_sensor': {'xyz': list(extrinsics.body_from_sensor_xyz),
                                     'rpy': list(extrinsics.body_from_sensor_rpy)},
        'effective_t2_body_to_base': {'xyz': list(xyz), 'rpy': list(rpy),
                                      'is_identity': t2_identity},
        'body_is_identity': _is_identity(extrinsics.body_from_sensor_xyz,
                                         extrinsics.body_from_sensor_rpy),
    }


__all__ = ['ExtrinsicError', 'Profile', 'CalibrationDocument', 'ResolvedExtrinsics',
           'SCHEMA_VERSION', 'EXECUTION_MODES', 'T2_STATUSES', 'parse', 'load', 'select',
           'resolve', 'body_to_base', 'body_to_base_rpy', 'digest', 'check_observed',
           'describe']
