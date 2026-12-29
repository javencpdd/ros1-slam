"""Local Lite3 host API and CLI. No hardware driver is opened by this module."""
from targets.lite3.operations.execution_adapter import FieldExecution
from nav_platform.orchestration.operations import Operations
from nav_platform.orchestration.endpoint import client, serve


def open_session(prefix, port, *, store, device, calibration, site_id, version, **options):
    target = FieldExecution(store, device, calibration, site_id, version)
    return Operations(target, prefix, port, **options)


if __name__ == '__main__':
    client('lite3')
