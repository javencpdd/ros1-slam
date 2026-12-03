"""机器人外参唯一真源：加载、校验、派生 T2（v9.1 R2-03）。

背景（R0-03 D1 裁定）：T2 曾有两份口径——`m2_mapping.launch` 的静态边写雷达值、
`localization_node` 的参数写 IMU 值，实读相距 5.1 cm，而结构审计仍报 PASS。
本模块把「外参数值」收进一份文件（`configs/lite3/robot_extrinsics.json`），
T2 一律由 `pose_contract` 的同一个函数派生；生产 TF 与定位位姿只允许用这个派生结果。

三条硬约束：
1. **fail-closed**：缺键、非有限、外参为恒等（等于没标定）、frame 重名，一律抛
   `ExtrinsicError`，不给默认值兜底；
2. **不缓存第二份数值**：调用方拿到的是派生结果，不是文件里的新字段；
3. **可核对**：`digest()` 给出数值核的指纹，状态面与证据里用它证明
   「TF 与位姿同源」，`check_observed()` 用现场 TF 值反查文件是否被改坏。
"""
import hashlib
import json
import math

import pose_contract as pc

SCHEMA_VERSION = 1
IDENTITY_EPS = 1e-9
MATCH_EPS = 1e-6
# 现场 TF 与文件不一致时的拒绝码：模型或外参任一侧被改坏都会命中。
MODEL_DRIFT = 'E_EXTRINSIC_MODEL_DRIFT'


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


def _frame(value, where):
    if not isinstance(value, str) or not value.strip():
        raise ExtrinsicError('E_EXTRINSIC_FIELD', '%s must be a non-empty frame name' % where)
    return value.strip()


def _is_identity(xyz, rpy, eps=IDENTITY_EPS):
    return (all(abs(item) <= eps for item in xyz)
            and all(abs(item) <= eps for item in rpy))


class Extrinsics:
    """外参数值集；只承载文件里的三个刚体变换，不派生缓存。"""

    __slots__ = ('schema_version', 'calibration_id', 'base_frame', 'sensor_frame',
                 'body_frame', 'base_from_sensor_xyz', 'base_from_sensor_rpy',
                 'body_from_sensor_xyz', 'body_from_sensor_rpy', 'source')

    def __init__(self, schema_version, calibration_id, base_frame, sensor_frame, body_frame,
                 base_from_sensor_xyz, base_from_sensor_rpy,
                 body_from_sensor_xyz, body_from_sensor_rpy, source='<inline>'):
        self.schema_version = schema_version
        self.calibration_id = calibration_id
        self.base_frame = base_frame
        self.sensor_frame = sensor_frame
        self.body_frame = body_frame
        self.base_from_sensor_xyz = base_from_sensor_xyz
        self.base_from_sensor_rpy = base_from_sensor_rpy
        self.body_from_sensor_xyz = body_from_sensor_xyz
        self.body_from_sensor_rpy = body_from_sensor_rpy
        self.source = source

    def core(self):
        """只含数值与 frame 的规范视图；`_doc` 之类注释键不进指纹。"""
        return {
            'schema_version': self.schema_version,
            'calibration_id': self.calibration_id,
            'frames': {'base': self.base_frame, 'sensor': self.sensor_frame,
                       'body': self.body_frame},
            'base_from_sensor': {'xyz': list(self.base_from_sensor_xyz),
                                 'rpy': list(self.base_from_sensor_rpy)},
            'body_from_sensor': {'xyz': list(self.body_from_sensor_xyz),
                                 'rpy': list(self.body_from_sensor_rpy)},
        }


def parse(document, source='<inline>'):
    """把已解析的 JSON 字典折成 Extrinsics；结构不合即拒，不给默认值。"""
    if not isinstance(document, dict):
        raise ExtrinsicError('E_EXTRINSIC_FIELD', 'extrinsics must be an object')
    version = document.get('schema_version')
    if isinstance(version, bool) or version != SCHEMA_VERSION:
        raise ExtrinsicError('E_EXTRINSIC_SCHEMA',
                             'schema_version %r != %d' % (version, SCHEMA_VERSION))
    calibration_id = document.get('calibration_id')
    if not isinstance(calibration_id, str) or not calibration_id.strip():
        raise ExtrinsicError('E_EXTRINSIC_FIELD', 'calibration_id must be a non-empty string')
    frames = document.get('frames')
    if not isinstance(frames, dict):
        raise ExtrinsicError('E_EXTRINSIC_FIELD', 'frames must be an object')
    base_frame = _frame(frames.get('base'), 'frames.base')
    sensor_frame = _frame(frames.get('sensor'), 'frames.sensor')
    body_frame = _frame(frames.get('body'), 'frames.body')
    if len({base_frame, sensor_frame, body_frame}) != 3:
        raise ExtrinsicError('E_EXTRINSIC_FIELD',
                             'frames must be three distinct names, got %s'
                             % [base_frame, sensor_frame, body_frame])
    base_block = document.get('base_from_sensor')
    if not isinstance(base_block, dict):
        raise ExtrinsicError('E_EXTRINSIC_FIELD', 'base_from_sensor must be an object')
    base_xyz = _vector(base_block.get('xyz'), 'base_from_sensor.xyz')
    base_rpy = _vector(base_block.get('rpy'), 'base_from_sensor.rpy')
    body_block = document.get('body_from_sensor')
    if not isinstance(body_block, dict):
        raise ExtrinsicError('E_EXTRINSIC_FIELD', 'body_from_sensor must be an object')
    body_xyz = _vector(body_block.get('xyz'), 'body_from_sensor.xyz')
    body_rpy = _vector(body_block.get('rpy'), 'body_from_sensor.rpy')
    if _is_identity(base_xyz, base_rpy):
        # 传感器装在 base 原点且零姿态 ⇒ 未标定；放行它等于让整条链偏 0.3 m 而无声。
        raise ExtrinsicError('E_EXTRINSIC_IDENTITY',
                             'base_from_sensor is identity: sensor mounting is not calibrated')
    if _is_identity(body_xyz, body_rpy) and document.get('allow_identity_body') is not True:
        # IMU 与雷达真的重合时才允许 body_from_sensor 为零；否则 T2 会静默退化成
        # 旧的雷达口径（[0.08799,0,-0.328415]），位姿与真值差 4.4 cm 且无告警。
        raise ExtrinsicError(
            'E_EXTRINSIC_IDENTITY',
            'body_from_sensor is identity: set "allow_identity_body": true if IMU and lidar '
            'really coincide')
    return Extrinsics(SCHEMA_VERSION, calibration_id.strip(), base_frame, sensor_frame,
                      body_frame, base_xyz, base_rpy, body_xyz, body_rpy, source)


def load(path):
    """从文件加载；读不到/不是 JSON 也按不可用处理（不猜）。"""
    try:
        with open(path, 'r', encoding='utf-8') as stream:
            document = json.load(stream)
    except (OSError, ValueError) as error:
        raise ExtrinsicError('E_EXTRINSIC_IO', '%s: %s' % (path, error))
    return parse(document, source=path)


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
    """数值核的 sha256：证明「生产 TF 与导航位姿取自同一份外参」。"""
    blob = json.dumps(extrinsics.core(), sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()


def check_observed(extrinsics, observed_xyz, observed_rpy, eps=MATCH_EPS):
    """把现场 TF 读到的 base←sensor 与文件比对；返回 (ok, detail)。

    这条不是"再多一道门"，而是防止模型改了、外参文件没跟着改的静默漂移：
    两侧都是同一物理量（base_from_sensor），对不上就是真不一致。
    """
    try:
        observed_xyz = _vector(observed_xyz, 'observed.xyz')
        observed_rpy = _vector(observed_rpy, 'observed.rpy')
    except ExtrinsicError as error:
        return False, error.code
    worst = max([abs(a - b) for a, b in zip(observed_xyz, extrinsics.base_from_sensor_xyz)]
                + [abs(a - b) for a, b in zip(observed_rpy, extrinsics.base_from_sensor_rpy)])
    if worst > eps:
        return False, 'E_EXTRINSIC_MODEL_DRIFT'
    return True, 'ok'


def describe(extrinsics):
    """给状态面/证据用的只读快照。"""
    xyz, rpy = body_to_base_rpy(extrinsics)
    return {
        'calibration_id': extrinsics.calibration_id,
        'digest': digest(extrinsics),
        'source': extrinsics.source,
        'frames': {'base': extrinsics.base_frame, 'sensor': extrinsics.sensor_frame,
                   'body': extrinsics.body_frame},
        'base_from_sensor': {'xyz': list(extrinsics.base_from_sensor_xyz),
                             'rpy': list(extrinsics.base_from_sensor_rpy)},
        'body_from_sensor': {'xyz': list(extrinsics.body_from_sensor_xyz),
                             'rpy': list(extrinsics.body_from_sensor_rpy)},
        't2_body_to_base': {'xyz': list(xyz), 'rpy': list(rpy)},
    }


__all__ = ['ExtrinsicError', 'Extrinsics', 'SCHEMA_VERSION', 'parse', 'load',
           'body_to_base', 'body_to_base_rpy', 'digest', 'check_observed', 'describe']
