"""Headless scenario host API and local CLI. No implicit simulator startup."""
from targets.gazebo.operations.scenario_adapter import Scenario
from nav_platform.orchestration.operations import Operations
from nav_platform.orchestration.endpoint import client, serve


def open_session(prefix, port, *, root, selection, **options):
    return Operations(Scenario(root, selection), prefix, port, **options)


if __name__ == '__main__':
    client('gazebo')
