"""Pre-A3 command shim. Remove after the field deployment scripts migrate."""
from pathlib import Path
import runpy
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if __name__ == '__main__':
    runpy.run_module('deploy.lite3.package', run_name='__main__')
else:
    from deploy.lite3.package import *
