"""Locate repo-relative resources by walking upwards, not by counting levels."""
from pathlib import Path


def find(relative):
    for base in Path(__file__).resolve().parents:
        candidate = base / relative
        if candidate.exists():
            return candidate
    raise ModuleNotFoundError('repo resource not found: %s' % relative)
