"""Read-only BehaviorTree XML discovery for the console."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
import xml.etree.ElementTree as ET

import paths

TREES_DIR = (paths.REPO_ROOT / 'navigation' / 'platform' / 'nav_bt' / 'trees').resolve()
DEFAULT_TREE = 'navigate_with_planner.xml'
_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]*$')


class TreeError(ValueError):
    """Invalid tree name or malformed XML."""


def _trees_dir():
    return Path(TREES_DIR)


def _tree_path(name):
    raw = str(name or DEFAULT_TREE)
    if not _NAME.match(raw) or '..' in raw:
        raise TreeError('invalid tree name')
    if not raw.endswith('.xml'):
        raw += '.xml'
    base = _trees_dir()
    path = (base / raw).resolve()
    try:
        path.relative_to(base)
    except ValueError as error:
        raise TreeError('tree escapes trees directory') from error
    if not path.is_file():
        raise TreeError('tree not found')
    return path


def _node(element):
    tag = element.tag.split('}', 1)[-1]
    attrs = {key: value for key, value in element.attrib.items() if key != 'name'}
    item = {
        'tag': tag,
        'name': element.attrib.get('name') or '',
        'attrs': attrs,
        'children': [_node(child) for child in list(element)],
    }
    return item


def _count_node(node):
    return 1 + sum(_count_node(child) for child in node['children'])


def _parse(path):
    try:
        root = ET.fromstring(path.read_bytes())
    except (ET.ParseError, OSError) as error:
        raise TreeError('cannot parse tree: %s' % error) from error
    if root.tag == 'BehaviorTree':
        main = root.attrib.get('ID') or ''
        behavior = root
    else:
        main = root.attrib.get('main_tree_to_execute') or ''
        behavior = root.find('BehaviorTree')
        if behavior is None:
            raise TreeError('missing BehaviorTree element')
        main = main or behavior.attrib.get('ID') or ''
    children = [_node(child) for child in list(behavior)]
    tree_node = {
        'tag': 'BehaviorTree',
        'name': behavior.attrib.get('ID') or main or '',
        'attrs': {key: value for key, value in behavior.attrib.items() if key != 'ID'},
        'children': children,
    }
    return {
        'file': path.name,
        'main_tree_to_execute': main,
        'root': tree_node,
        'node_count': _count_node(tree_node),
        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def list_trees():
    base = _trees_dir()
    files = sorted(base.glob('*.xml')) if base.is_dir() else []
    items = []
    for path in files:
        try:
            parsed = _parse(path)
        except TreeError:
            items.append({'name': path.name, 'file': path.name, 'ok': False,
                          'error': 'malformed tree'})
            continue
        items.append({
            'name': path.name,
            'file': path.name,
            'ok': True,
            'main_tree_to_execute': parsed['main_tree_to_execute'],
            'node_count': parsed['node_count'],
            'sha256': parsed['sha256'],
        })
    return {
        'ok': True,
        'default': DEFAULT_TREE,
        'builtin_status_trees': ['navigate_with_planner.xml', 'navigate_with_action.xml'],
        'trees': items,
    }


def load_tree(name=None):
    path = _tree_path(name or DEFAULT_TREE)
    parsed = _parse(path)
    parsed['ok'] = True
    return parsed
