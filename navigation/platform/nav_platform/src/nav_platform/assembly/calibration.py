"""Assembly-side calibration profile selection (2026-12-05 真人裁定).

职责只到这里：读 Robots 包里的 v2 标定文件，按运行域与图里声明的
robot_model / sensor_set / estimator 模式选出**唯一** Profile，再把
`calibration_id`、数值核 digest 与适用面注入节点参数。数值派生在
`navigation_localization.extrinsics`；节点只按 id 解析并复核，不自行选择。
"""
import os
import sys
from pathlib import Path

from nav_platform.assembly.config import FrameworkError

SOURCE_PACKAGE = Path(__file__).resolve().parents[5] / 'algorithms' / 'localization'


def _asset_root():
    """资产根与 render 同判据：NAV_ASSET_ROOT 优先，其次「navigation/ + ws/ 并存」。

    不用固定层数——包进安装空间后层数就变，旧写法会静默指错。
    """
    override = os.environ.get('NAV_ASSET_ROOT')
    if override:
        return Path(override).resolve()
    for parent in Path(__file__).resolve().parents:
        if (parent / 'navigation').is_dir() and (parent / 'ws').is_dir():
            return parent
    return None


def _find_from_package_space(value):
    """安装态：把 a/b/<pkg>/rest 里的 <pkg> 段换成该包的实际路径。"""
    try:
        import rospkg
    except ImportError:
        return None
    pack = rospkg.RosPack()
    parts = value.split('/')
    for index, candidate in enumerate(parts[:-1]):
        rest = '/'.join(parts[index + 1:])
        if not rest or not candidate:
            continue
        try:
            path = pack.get_path(candidate)
        except Exception:
            continue
        return str(Path(path) / rest)
    return None


def _extrinsics():
    try:
        from navigation_localization import extrinsics as ex
        return ex
    except ImportError:
        # 组合/测试可能在未安装 navigation_localization 的宿主上运行；运行态必须
        # 用安装包，这里只把源码包放进导入路径，不搜索 devel 输出。
        sys.path.insert(0, str(SOURCE_PACKAGE))
        from navigation_localization import extrinsics as ex
        return ex


def _resolve_path(value):
    if not isinstance(value, str) or not value.strip():
        raise FrameworkError('E_CALIBRATION_PATH', 'extrinsics_file must be a non-empty path')
    if value.startswith('$(find '):
        package, sep, rest = value[len('$(find '):].partition(')')
        if not sep or not package or not rest.startswith('/'):
            raise FrameworkError('E_CALIBRATION_PATH', value)
        try:
            import rospkg
            return str(Path(rospkg.RosPack().get_path(package)) / rest.lstrip('/'))
        except Exception as error:  # rospkg may be absent on pure composition hosts
            raise FrameworkError('E_CALIBRATION_PATH', '%s: %s' % (value, error))
    path = Path(value)
    if path.is_absolute():
        return str(path)
    root = _asset_root()
    candidate = (root / path) if root is not None else None
    if candidate is not None and candidate.exists():
        return str(candidate)
    found = _find_from_package_space(value)
    if found is not None:
        return found
    if candidate is None:
        raise FrameworkError('E_CALIBRATION_PATH',
                             'relative path without asset root: %s' % value)
    return str(candidate)


DECLARED_KEYS = ('robot_model', 'sensor_set', 'estimator_mode', 'extrinsic_est_en')
SELECTION_KEYS = ('calibration_id', 'calibration_digest', 'execution_mode', 'robot_id',
                  'robot_model', 'sensor_set', 'estimator_mode', 'extrinsic_est_en',
                  'calibration_t2_status')


def _declared(params):
    block = params.get('calibration')
    if not isinstance(block, dict):
        raise FrameworkError('E_CALIBRATION_DECL', 'localization_source requires a calibration block')
    expected = set(DECLARED_KEYS)
    if set(block) != expected:
        raise FrameworkError('E_CALIBRATION_DECL',
                             'calibration block must contain exactly %s' % sorted(expected))
    if not isinstance(block['extrinsic_est_en'], bool):
        raise FrameworkError('E_CALIBRATION_DECL', 'calibration.extrinsic_est_en must be boolean')
    for key in ('robot_model', 'sensor_set', 'estimator_mode'):
        if not isinstance(block[key], str) or not block[key].strip():
            raise FrameworkError('E_CALIBRATION_DECL', 'calibration.%s must be non-empty' % key)
    return block


def _select(ex, path, mode, robot_id, declared):
    try:
        return ex.select(ex.load(path), mode, declared['robot_model'], declared['sensor_set'],
                         declared['estimator_mode'], declared['extrinsic_est_en'],
                         robot_id=robot_id)
    except ex.ExtrinsicError as error:
        raise FrameworkError('E_CALIBRATION_PROFILE', '%s: %s' % (error.code, error.detail))


def _injected(resolved, mode, robot_id, ex):
    return {
        'calibration_id': resolved.calibration_id,
        'calibration_digest': ex.digest(resolved),
        'execution_mode': mode,
        'robot_id': robot_id,
        'robot_model': resolved.robot_model,
        'sensor_set': resolved.sensor_set,
        'estimator_mode': resolved.estimator_mode,
        'extrinsic_est_en': resolved.extrinsic_est_en,
        'calibration_t2_status': resolved.t2_status,
    }


def apply(component, params, execution_context):
    """选择并注入；不适用本组件时原样返回。所有失败都在启动前抛出。

    graph.check 注入一遍后，render 的 check_plan / 执行前复核会对同一实例再调
    一次；第二条路径必须幂等——带齐注入键时按文件重算并逐项比对，不一致即拒。
    """
    if component.get('id') != 'nav.fw.localization_source':
        return params
    if params.get('t2_source', 'extrinsics') != 'extrinsics':
        return params
    context = execution_context or {}
    mode = context.get('execution_mode')
    robot_id = context.get('robot_id')
    ex = _extrinsics()
    if 'calibration' in params:
        declared = _declared(params)
        path = _resolve_path(params.get('extrinsics_file'))
        resolved = _select(ex, path, mode, robot_id, declared)
        params.pop('calibration')
        params.update(_injected(resolved, mode, robot_id, ex))
        return params
    if not all(key in params for key in SELECTION_KEYS):
        raise FrameworkError('E_CALIBRATION_DECL', 'localization_source requires a calibration block')
    declared = {key: params[key] for key in DECLARED_KEYS}
    path = _resolve_path(params.get('extrinsics_file'))
    resolved = _select(ex, path, mode, robot_id, declared)
    expected = _injected(resolved, mode, robot_id, ex)
    changed = sorted(key for key in SELECTION_KEYS if params[key] != expected[key])
    if changed:
        raise FrameworkError('E_CALIBRATION_PROFILE',
                             'injected selection disagrees with recheck: %s' % changed)
    return params
