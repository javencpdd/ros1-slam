"""Install-state import guard.

Loaded through PYTHONPATH as ``sitecustomize`` when NAV_INSTALL_PREFIX is set.
Top-level business modules present in the target installation are resolved from
the installation's dist-packages even if a test fixture inserts a source path.
At interpreter exit every installed-name module's ``__file__`` is written to
NAV_INSTALL_IMPORT_LOG; any module resolving outside the installation makes the
process fail with exit code 97.
"""
import atexit
import importlib.machinery
import json
import os
import sys


def _top_level_names(dist):
    names = set()
    try:
        entries = os.listdir(dist)
    except OSError:
        return names
    for entry in entries:
        if entry.endswith('.py') and entry != '__init__.py':
            names.add(entry[:-3])
        elif os.path.isdir(os.path.join(dist, entry)) and os.path.isfile(
                os.path.join(dist, entry, '__init__.py')):
            names.add(entry)
    return names


class _InstallFinder:
    def __init__(self, paths, names):
        self.paths = paths
        self.names = names

    def find_spec(self, fullname, path=None, target=None):
        if '.' in fullname or fullname not in self.names:
            return None
        return importlib.machinery.PathFinder.find_spec(fullname, self.paths)


def _install():
    prefix = os.environ.get('NAV_INSTALL_PREFIX')
    if not prefix:
        return
    dist = os.path.join(prefix, 'lib', 'python3', 'dist-packages')
    extra = [p for p in os.environ.get(
        'NAV_INSTALL_EXTRA_PATHS', '').split(os.pathsep) if p]
    names = _top_level_names(dist)
    for path in extra:
        names |= _top_level_names(path)
    names -= {'repo_paths', 'fixtures'}
    if not names:
        return
    sys.meta_path.insert(0, _InstallFinder([dist] + extra, names))

    def report():
        roots = [os.path.realpath(p) + os.sep for p in [dist] + extra]
        repo = os.environ.get('NAV_REPO_ROOT')
        repo_nav = os.path.join(repo, 'navigation') + os.sep if repo else ''
        loaded, outside, source_business = {}, [], []
        for name, module in list(sys.modules.items()):
            where = getattr(module, '__file__', None)
            if name.split('.')[0] in names:
                loaded[name] = where
                if (where and not any(os.path.realpath(where).startswith(root)
                                      for root in roots)):
                    outside.append([name, where])
            if repo_nav and where:
                real = os.path.realpath(where)
                parts = real.split(os.sep)
                is_test = (os.path.basename(real).startswith('test_')
                           or os.path.basename(real) in
                           ('repo_paths.py', 'fixtures.py', 'scenarios.py')
                           or 'tests' in parts or 'test' in parts
                           or 'regression' in parts)
                if real.startswith(repo_nav) and not is_test:
                    source_business.append([name, where])
        payload = {'install_prefix': prefix, 'dist_packages': dist,
                   'extra_paths': extra,
                   'modules': dict(sorted(loaded.items())),
                   'outside': outside, 'source_business': source_business}
        target = os.environ.get('NAV_INSTALL_IMPORT_LOG')
        if target:
            with open(target, 'w') as handle:
                json.dump(payload, handle, indent=2, sort_keys=True)
        if outside or source_business:
            sys.stderr.write(
                'install guard: install-outside=%s source-business=%s\n'
                % (json.dumps(outside, sort_keys=True),
                   json.dumps(source_business, sort_keys=True)))
            os._exit(97)

    atexit.register(report)


_install()