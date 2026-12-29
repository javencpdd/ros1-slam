"""Validate immutable field pairs and convert field cells to ordered visits."""
import math

from targets.lite3.maps.bundle import field_directory, require, read_file
from targets.lite3.operations.patrol import open_pair


class Field:
    domain = 'lite3'
    drafts = 'patrols'
    sources = dict(mapping='nav.odometry.super_lio', localization='nav.fw.hdl_nodelet_group')
    estimators = dict(mapping=[sources['mapping']], localization=[sources['localization']])

    def __init__(self, store, device, calibration):
        self.store = field_directory(store)
        require(isinstance(device, str) and device.strip(), '缺少设备标识')
        self.identity = dict(device=device, calibration_sha256=calibration)

    def activate(self, ref):
        import json
        require(set(ref) == {'site_id', 'version', 'site_sha256'}, '需要现场地图对')
        survey = open_pair(self.store, ref['site_id'], ref['version'])
        manifest = json.loads(read_file(survey.path.parent, 'manifest.json'))
        require(survey.digest == ref['site_sha256'] and
                manifest['capture']['calibration_sha256'] == self.identity['calibration_sha256'],
                '现场图或标定版本不匹配')
        self.survey = survey
        self.mapping, self.params = survey.mapping, survey.params
        self.prior = survey.path.parent / 'localization.pcd'

    def visits(self, task):
        self.survey.validate_draft(task)

        def point(p):
            return dict(pose=[*self.survey.pose(p), math.radians(p['yaw_deg'])],
                        layer=p['layer'], dwell_s=p['dwell_s'])

        return point(task['start']), [point(p) for p in task['stops']], task['laps']
