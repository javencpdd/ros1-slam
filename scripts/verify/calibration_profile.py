"""Verification-only helper: build the v2 Profile selection that assembly injects.

探针与契约场景直接起定位节点，不经过装配；这里按同一套选择面
（运行域/机型/传感器/估计模式/在线估计开关）解析 Profile，并把
```
calibration_id / digest / execution_mode / robot_* / estimator_* / t2_status
```
展开成命令行参数。节点仍会复核适用面与 digest，脚本不得绕过。
"""
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO = SCRIPT_DIR.parents[1]
LOCALIZATION = REPO / 'navigation/algorithms/localization'
if str(LOCALIZATION) not in sys.path:
    sys.path.insert(0, str(LOCALIZATION))

from navigation_localization import extrinsics as ex  # noqa: E402

SOURCE_CALIBRATION = (REPO / 'navigation/robots/lite3_calibration/calibration/'
                      'robot_extrinsics.json')


def calibration_path():
    if SOURCE_CALIBRATION.is_file():
        return SOURCE_CALIBRATION
    import rospkg
    return (Path(rospkg.RosPack().get_path('lite3_calibration'))
            / 'calibration/robot_extrinsics.json')


def selection(execution_mode='simulation', robot_id='generic_sim',
              robot_model='lite3', sensor_set='mid360',
              estimator_mode='faster_lio', path=None):
    path = Path(path) if path is not None else calibration_path()
    extrinsic_est_en = execution_mode == 'real_robot'
    profile = ex.select(ex.load(path), execution_mode, robot_model, sensor_set,
                        estimator_mode, extrinsic_est_en, robot_id=robot_id)
    return {
        'extrinsics_file': str(path),
        'calibration_id': profile.calibration_id,
        'calibration_digest': ex.digest(profile),
        'execution_mode': execution_mode,
        'robot_model': robot_model,
        'sensor_set': sensor_set,
        'estimator_mode': estimator_mode,
        'robot_id': robot_id,
        'extrinsic_est_en': extrinsic_est_en,
        'calibration_t2_status': profile.t2_status,
    }


def node_args(**kwargs):
    params = selection(**kwargs)
    rendered = []
    for key, value in params.items():
        if value is True:
            value = 'true'
        elif value is False:
            value = 'false'
        rendered.append('_%s:=%s' % (key, value))
    return rendered
