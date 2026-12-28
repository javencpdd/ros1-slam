"""Compatibility import for pre-A3 callers. Remove after old commands retire."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from targets.lite3.paths import DATA, ROOT, GRAPH
from targets.lite3.maps.site import SITE, check, planner_map
from targets.lite3.maps.import_site import read_site_archive
from targets.lite3.operations.patrol import PATROL, Survey, MAX_VISITS, parameters
