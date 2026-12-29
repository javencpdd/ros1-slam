"""Offline field execution boundary. No chassis binding or hardware permit."""
from targets.lite3.maps.bundle import check_capture, read_file, digest, require
from targets.lite3.operations.admission import Field
from targets.lite3.operations.patrol import open_pair


class FieldExecution(Field):
    def __init__(self, store, device, calibration, site_id, version):
        super().__init__(store, device, calibration)
        self.site_id, self.version = site_id, version

    def capture(self, directory, capture_id, inputs):
        info = inputs.finish_capture(directory, capture_id)
        check_capture(info)
        require(info['capture_id'] == capture_id and
                info['calibration_sha256'] == self.identity['calibration_sha256'] and
                info['raw_sha256'] == digest(read_file(directory, 'raw.pcd')), '采集身份错误')
        return info

    def build(self, directory):
        from targets.lite3.maps.build import build_pair
        build_pair(directory, self.store, self.site_id, self.version, self.site_id)
        survey = open_pair(self.store, self.site_id, self.version)
        return dict(site_id=self.site_id, version=self.version, site_sha256=survey.digest)
