"""Compatibility import for pre-A3 callers. Remove after old commands retire."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from apps.lite3_console.server import main, server, open_pair, write_new

if __name__ == '__main__':
    main()
