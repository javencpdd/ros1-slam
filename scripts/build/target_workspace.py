#!/usr/bin/env python3
"""Plan a target's ROS1 dependency closure; build only its isolated source view."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

TARGETS = ("robot", "m20", "x86_sim")
MAX_JOBS = 4
DEPEND_TAGS = {"depend", "build_depend", "build_export_depend", "buildtool_depend",
               "buildtool_export_depend", "exec_depend", "run_depend"}
NOETIC = Path("/opt/ros/noetic")
HOST_ONLY_PATHS = ('web', 'subprojects/console', 'data/console')
ROBOT_FORBIDDEN = re.compile(
    r"(?:^|[-_])(?:lib)?(?:gazebo|mujoco)\d*(?:[-_]|$)"
    r"|(?:^|[-_])(?:torch|torchvision|torchaudio|pytorch|tensorflow|tensorboard|gym|gymnasium|rllib|ray|training)(?:[-_]|$)"
    r"|(?:^|[-_])stable[-_]baselines\d*(?:[-_]|$)", re.IGNORECASE)


class PlanError(ValueError):
    pass


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def active(element):
    """Deliberately narrow REP-149 evaluator: no eval or ambient substitutions."""
    condition = element.get("condition")
    if condition is None:
        return True
    match = re.fullmatch(r"\s*\$ROS_VERSION\s*(==|!=)\s*(?:([12])|'([12])'|\"([12])\")\s*", condition)
    if not match:
        raise PlanError(f"unsupported dependency condition: {condition!r}")
    return (next(value for value in match.groups()[1:] if value is not None) == "1") == (match[1] == "==")


def manifest(path):
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError) as exc:
        raise PlanError(f"invalid manifest {path}: {exc}") from exc
    name = (root.findtext("name") or "").strip()
    if root.tag != "package" or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", name):
        raise PlanError(f"invalid package name/root in {path}")
    if root.get("format", "1") not in {"1", "2", "3"}:
        raise PlanError(f"unsupported package format in {path}")
    return name, root


def within(path, boundary):
    try:
        path.relative_to(boundary)
        return True
    except ValueError:
        return False


def check_host_only_context(context):
    """Reject a robot image/source context containing host-only demo trees."""
    context = Path(context)
    found = [rel for rel in HOST_ONLY_PATHS
             if (context / rel).exists() or (context / rel).is_symlink()]
    if found:
        raise PlanError("robot image context contains host-only paths: %s" % ", ".join(found))
    return list(HOST_ONLY_PATHS)


def discover(source, overrides):
    """CATKIN_IGNORE excludes a subtree; every manifest is a package boundary."""
    packages, ignored, visited = {}, set(), set()

    def walk(directory, excluded=False):
        resolved = directory.resolve()
        if not within(resolved, source):
            raise PlanError(f"source symlink escapes workspace: {directory}")
        if resolved in visited:
            raise PlanError(f"source directory alias/cycle: {directory}")
        visited.add(resolved)
        excluded |= (directory / "CATKIN_IGNORE").exists() or (directory / ".catkin").exists()
        relative = directory.relative_to(source).as_posix()
        xml_path = directory / overrides.get(relative, "package.xml")
        if relative in overrides and not excluded:
            if not xml_path.is_file():
                raise PlanError(f"required ROS1 override manifest missing: {xml_path}")
            default_xml = directory / "package.xml"
            if default_xml.is_symlink() and not default_xml.is_file():
                raise PlanError(f"dangling manifest symlink: {default_xml}")
            if default_xml.exists() and default_xml.read_bytes() != xml_path.read_bytes():
                raise PlanError(f"package.xml differs from explicit ROS1 manifest: {directory}; reconcile the source selection before building")
        if xml_path.is_file():
            if not within(xml_path.resolve(), source):
                raise PlanError(f"manifest escapes workspace: {xml_path}")
            try:
                name, root = manifest(xml_path)
            except PlanError:
                if excluded:
                    return
                raise
            if excluded:
                ignored.add(name)
            else:
                if name in packages:
                    raise PlanError(f"duplicate package {name}: {packages[name]['path']}, {directory}")
                packages[name] = {"path": directory, "manifest": xml_path, "xml": root}
            return
        for child in sorted(directory.iterdir()):
            if child.name.startswith(".") or not child.is_dir():
                continue
            walk(child, excluded)

    walk(source)
    return packages, ignored


def output_paths(workspace, target):
    profile = workspace / ".profiles" / target
    base = workspace if target == "x86_sim" else profile
    return {"profile": profile, "source_view": profile / "src",
            **{name: base / name for name in ("build", "devel", "install")}}


def check_outputs(paths, workspace):
    source = workspace / "src"
    for label, path in paths.items():
        if not within(path, workspace) or within(path, source) or path == workspace:
            raise PlanError(f"unsafe {label} path: {path}")
        for part in [path, *path.parents]:
            if part == workspace:
                break
            if part.is_symlink():
                raise PlanError(f"symlink output/ancestor forbidden: {part}")
        if path.exists() and not path.is_dir():
            raise PlanError(f"output is not a directory: {path}")


def public_packages(config, navigation):
    declared = config.get("python_packages", {})
    if not isinstance(declared, dict):
        raise PlanError("python_packages must map package names to source directories")
    checked = {}
    for name, entry in declared.items():
        if (not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name)
                or not isinstance(entry, str) or Path(entry).is_absolute()):
            raise PlanError(f"invalid public package entry: {name}")
        path = navigation.parent / entry
        if path.resolve() != path or not within(path, navigation) or not (path / "pyproject.toml").is_file():
            raise PlanError(f"public package must resolve to one Navigation source: {path}")
        checked[name] = str(path)
    return checked


def _tree_digest(root):
    result = hashlib.sha256()
    for path in sorted(Path(root).rglob("*")):
        relative = path.relative_to(root)
        if any(part in {".git", "__pycache__"} or part.endswith(".egg-info")
               for part in relative.parts):
            continue
        if path.is_file() and not path.is_symlink() and path.suffix != ".pyc":
            result.update(relative.as_posix().encode() + b"\0"
                          + digest(path).encode() + b"\n")
    return result.hexdigest()


def source_fingerprint(sources, external_roots=()):
    """Record actual source bytes and in-package symlinks for an output key.

    Links that leave the package are rejected unless they resolve inside an
    explicit external root (the repository data plane); such links fold the
    target content into the fingerprint.
    """
    external_roots = [Path(item).resolve() for item in external_roots]
    result = hashlib.sha256()
    for name, source in sorted(sources.items()):
        root = Path(source)
        for path in sorted(root.rglob("*")):
            relative = path.relative_to(root)
            if any(part in {".git", "__pycache__"} or part.endswith(".egg-info") for part in relative.parts):
                continue
            if path.is_symlink():
                target = path.resolve()
                if not path.exists():
                    raise PlanError(f"build-key source link escapes its package: {path}")
                if within(target, root):
                    value = "link:" + os.readlink(path)
                elif any(within(target, external_roots_root) for external_roots_root in external_roots):
                    payload = _tree_digest(target) if target.is_dir() else digest(target)
                    value = "extlink:" + os.readlink(path) + ":" + payload
                else:
                    raise PlanError(f"build-key source link escapes its package: {path}")
            elif path.is_file() and path.suffix != ".pyc":
                value = "file:" + digest(path)
            else:
                continue
            result.update(json.dumps([name, relative.as_posix(), value]).encode() + b"\n")
    return result.hexdigest()


def plan(workspace, target, profiles_path, extra_sources=(), *, navigation_source=None,
         workspaces_root=None, abi=None, environment_sha256=None):
    if target not in TARGETS:
        raise PlanError(f"unknown target: {target}")
    workspace = Path(os.path.abspath(workspace))
    source = workspace / "src"
    navigation = Path(os.path.abspath(navigation_source or workspace.parent / "navigation"))
    if workspace.resolve() != workspace or not (source.is_dir() or navigation.is_dir()):
        raise PlanError(f"workspace must resolve to a real source location: {workspace}")
    if source.is_symlink():
        raise PlanError(f"source root must not be a symlink: {source}")
    if navigation.resolve() != navigation or (navigation.exists() and not navigation.is_dir()):
        raise PlanError(f"Navigation source must be a real directory: {navigation}")
    try:
        config = json.loads(Path(profiles_path).read_text())
        profile = config["targets"][target]
    except (OSError, ValueError, KeyError) as exc:
        raise PlanError(f"invalid profiles file: {exc}") from exc
    if config.get("schema_version") != 1:
        raise PlanError("unsupported profile schema_version")
    if target == "m20" or not profile.get("supported", False):
        raise PlanError(f"target {target} unsupported: {profile.get('reason', 'no adapter')}")
    roots = profile.get("roots")
    if not isinstance(roots, list) or not roots or not all(isinstance(n, str) for n in roots):
        raise PlanError(f"target {target} requires explicit nonempty package roots")
    overrides = config.get("manifest_overrides", {})
    legacy_overrides = {key: value for key, value in overrides.items() if not key.startswith("navigation/")}
    navigation_overrides = {key[len("navigation/"):]: value for key, value in overrides.items()
                            if key.startswith("navigation/")}
    packages, ignored = (discover(source, legacy_overrides)
                         if source.is_dir() else ({}, set()))
    configured_external = config.get("external_roots", [])
    if not isinstance(configured_external, list) or not all(
            isinstance(item, str) and item for item in configured_external):
        raise PlanError("external_roots must be a list of nonempty absolute paths")
    env_external = os.environ.get("ROS1_SLAM_EXTERNAL_ROOTS", "")
    external_roots = [item for item in env_external.split(":") if item] \
        if env_external else list(configured_external)
    if not all(os.path.isabs(item) for item in external_roots):
        raise PlanError("external_roots entries must be absolute paths")
    extra_sources = [Path(os.path.abspath(path)) for path in extra_sources]
    external_paths = []
    for item in external_roots:
        path = Path(os.path.abspath(item))
        if path not in external_paths:
            external_paths.append(path)
        if path not in extra_sources:
            extra_sources.append(path)
    isomorphic_overrides = {navigation, *external_paths}
    roots_to_merge = ([navigation] if navigation.is_dir() else []) + extra_sources
    for extra in roots_to_merge:
        if not extra.is_dir():
            raise PlanError(f"extra source is not a directory: {extra}")
        extra_packages, extra_ignored = discover(
            extra, navigation_overrides if extra in isomorphic_overrides else {})
        for name, package in extra_packages.items():
            if name in packages:
                raise PlanError(f"duplicate package {name}: {packages[name]['path']}, {package['path']}")
            packages[name] = package
        ignored |= extra_ignored
    known_local = set(config.get("local_packages", [])) | set(roots) | ignored
    selected, external = {}, set()

    def select(name, chain):
        if target != "x86_sim" and ROBOT_FORBIDDEN.search(name):
            raise PlanError(f"robot target forbids dependency: {' -> '.join(chain + [name])}")
        if name not in packages:
            if name in known_local or name.startswith(("lite3_", "v8_")):
                raise PlanError(f"missing/ignored local package: {' -> '.join(chain + [name])}")
            external.add(name)
            return
        package = packages[name]
        try:
            relative = package["path"].relative_to(source).as_posix()
        except ValueError:
            relative = package["path"].as_posix()
        if target != "x86_sim" and any(part in {"95_simulation", "training"} for part in relative.split("/")):
            raise PlanError(f"robot target forbids simulation/training package: {' -> '.join(chain + [name])} ({relative})")
        if name in selected:
            return
        selected[name] = {"name": name, "path": str(package["path"]),
                          "manifest": str(package["manifest"]), "manifest_sha256": digest(package["manifest"])}
        root = package["xml"]
        for build_type in root.findall("export/build_type"):
            if active(build_type) and (build_type.text or "").strip() != "catkin":
                raise PlanError(f"non-catkin package unsupported by catkin_make: {name}")
        for element in root:
            if element.tag in {"group_depend", "member_of_group"}:
                raise PlanError(f"group dependencies unsupported: {name}")
            if element.tag in DEPEND_TAGS and active(element):
                dependency = (element.text or "").strip()
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]*", dependency):
                    raise PlanError(f"invalid dependency name in {name}: {dependency!r}")
                select(dependency, chain + [name])

    for name in roots:
        if name not in packages:
            raise PlanError(f"target root missing/ignored: {name}")
        select(name, [])
    python_packages = public_packages(config, navigation)
    output_root = workspace
    generation = None
    paths = output_paths(workspace, target)
    if workspaces_root is not None:
        if not isinstance(abi, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", abi):
            raise PlanError("generated workspace layout requires an explicit safe ABI")
        if not isinstance(environment_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", environment_sha256):
            raise PlanError("generated workspace layout requires a pinned environment SHA-256")
        output_root = Path(os.path.abspath(workspaces_root))
        profile_base = output_root / "navigation" / target / abi
        source_roots = (source, navigation, *(path.resolve() for path in extra_sources))
        if (output_root.resolve() != output_root
                or any(within(profile_base, root) or within(root, profile_base) for root in source_roots)):
            raise PlanError(f"unsafe generated workspace root: {output_root}")
        sources = {name: package["path"] for name, package in selected.items()}
        sources.update({f"python/{name}": path for name, path in python_packages.items()})
        generation = {"system": "navigation", "target": target, "abi": abi,
                      "profiles_sha256": digest(Path(profiles_path)),
                      "package_sources_sha256": source_fingerprint(
                          sources, external_roots=(navigation.parent / "data",)),
                      "builder_sha256": digest(Path(__file__)),
                      "environment_sha256": environment_sha256,
                      "python_version": sys.version.split()[0], "ros_distro": "noetic"}
        build_key = hashlib.sha256(json.dumps(generation, sort_keys=True).encode()).hexdigest()
        generation["build_key"] = build_key
        profile_path = profile_base / build_key
        paths = {"profile": profile_path, "source_view": profile_path / "src",
                 **{name: profile_path / name for name in ("build", "devel", "install")}}
    check_outputs(paths, output_root)
    result = {"schema_version": 1, "target": target, "ros_distro": "noetic", "ros_version": 1,
              "extra_sources": [str(Path(item).resolve()) for item in extra_sources],
              "workspace": str(workspace), "roots": roots, "packages": sorted(selected.values(), key=lambda p: p["name"]),
              "external_dependencies": sorted(external), "external_dependency_status": "NOT_CHECKED",
              "ignored_packages": sorted(ignored), "paths": {k: str(v) for k, v in paths.items()},
              "profiles_sha256": digest(Path(profiles_path)), "tests_enabled": False}
    if navigation.is_dir():
        result["navigation_source"] = str(navigation)
    if python_packages:
        result["python_packages"] = python_packages
    if generation is not None:
        result.update(output_root=str(output_root), generation=generation)
    result["rosdep_check_command"] = ["rosdep", "check", "--from-paths",
        *[str(paths["source_view"] / p["name"]) for p in result["packages"]],
        "--ignore-src", "--rosdistro", "noetic",
        *[arg for kind in ("build", "buildtool", "build_export", "buildtool_export", "exec")
          for arg in ("--dependency-types", kind)]]
    result["rosdep_check_note"] = "Advisory only; requires the generated source view. No check or installation was performed."
    host_only_status = "not-applicable"
    if target != "x86_sim":
        root = workspace.parent
        for package in result["packages"]:
            package_path = Path(package["path"]).resolve()
            for relative in HOST_ONLY_PATHS:
                boundary = (root / relative).resolve()
                if within(package_path, boundary):
                    raise PlanError("robot target selected host-only package: %s" % package_path)
        if paths["source_view"].exists():
            check_host_only_context(paths["source_view"])
            host_only_status = "checked"
        else:
            host_only_status = "pending-source-view"
    result["host_only"] = {
        "paths": list(HOST_ONLY_PATHS),
        "robot_forbidden": target != "x86_sim",
        "status": host_only_status,
    }
    return result


def identity(result):
    fields = ("schema_version", "target", "ros_distro", "ros_version", "workspace",
              "extra_sources", "roots", "packages", "paths", "profiles_sha256", "tests_enabled",
              "generation", "output_root")
    return {key: result[key] for key in fields if key in result}


def check_cache(result):
    paths = {key: Path(value) for key, value in result["paths"].items()}
    check_outputs(paths, Path(result.get("output_root", result["workspace"])))
    marker = paths["profile"] / "identity.json"
    if marker.is_symlink():
        raise PlanError(f"symlink profile identity forbidden: {marker}")
    if marker.exists():
        try:
            previous = json.loads(marker.read_text())
        except (OSError, ValueError) as exc:
            raise PlanError(f"invalid profile identity: {marker}") from exc
        if previous != identity(result):
            raise PlanError("profile/cache identity mismatch; use a separately reviewed clean target space")
    else:
        lock_file = paths["profile"] / ".build.lock"
        if any(p.exists() and any("generation" not in result or entry != lock_file
                                  for entry in p.iterdir()) for p in paths.values()):
            raise PlanError("unowned existing target output; refusing legacy/full-workspace cache reuse")
    cache = paths["build"] / "CMakeCache.txt"
    if cache.is_symlink():
        raise PlanError("symlink CMakeCache.txt forbidden")
    if cache.exists():
        # Do not let the key span lines: real caches interleave blank lines and
        # "//comment" blocks before entries, and a newline-wide class swallowed
        # the comment into the key ("\\n//catkin devel space\\nCATKIN_DEVEL_PREFIX")
        # making every such key look missing.  Hit live on 2026-11-21.
        values = dict(re.findall(r"^([^#/:\n][^:=\n]*):[^=\n]*=(.*)$", cache.read_text(), re.M))
        expected = {"CMAKE_HOME_DIRECTORY": str(paths["source_view"]),
                    "CATKIN_DEVEL_PREFIX": str(paths["devel"]), "CMAKE_INSTALL_PREFIX": str(paths["install"]),
                    "CATKIN_WHITELIST_PACKAGES": ";".join(p["name"] for p in result["packages"])}
        for key, value in expected.items():
            if values.get(key) != value:
                raise PlanError(f"CMake cache mismatch: {key}")
    return paths


def require_noetic(env=None):
    env = os.environ if env is None else env
    if not (NOETIC / "setup.bash").is_file() or not shutil.which("catkin_make"):
        raise PlanError("ROS1 Noetic/catkin_make unavailable; plan works without ROS, build requires native Noetic")
    if env.get("ROS_DISTRO") != "noetic" or env.get("ROS_VERSION") != "1":
        raise PlanError("build requires a sourced ROS1 Noetic underlay (ROS_DISTRO=noetic, ROS_VERSION=1)")
    prefixes = [Path(p).resolve() for p in env.get("CMAKE_PREFIX_PATH", "").split(os.pathsep) if p]
    if prefixes != [NOETIC]:
        raise PlanError("foreign/missing CMAKE_PREFIX_PATH overlay; source only /opt/ros/noetic/setup.bash in a clean shell")
    for value in env.get("ROS_PACKAGE_PATH", "").split(os.pathsep):
        if value and Path(value).resolve() not in {NOETIC / "share", NOETIC / "stacks"}:
            raise PlanError("foreign ROS_PACKAGE_PATH overlay; use a clean Noetic shell")


def is_mount_point(path):
    return os.path.ismount(str(path))


def clear_owned_output(path, mount_check=is_mount_point):
    """Delete one fixed output tree, keeping the directory itself when it is a mountpoint.

    The x86 simulation layout mounts build/devel/install as container volumes, so the
    directory node cannot be removed (rmdir on a mountpoint fails with EBUSY).  Their
    contents are still this target's own output, so empty them and leave the mountpoint
    in place rather than aborting the whole clean half-way through the list.
    """
    if not path.exists():
        return "absent"
    if mount_check(path):
        for child in sorted(path.iterdir()):
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child)
            else:
                child.unlink()
        return "emptied"
    shutil.rmtree(path)
    return "removed"


def clean_owned(result, mount_check=is_mount_point):
    """Delete only fixed outputs whose target/workspace ownership is established.

    Mounted outputs are emptied instead of removed; see clear_owned_output().
    """
    paths = {key: Path(value) for key, value in result["paths"].items()}
    check_outputs(paths, Path(result.get("output_root", result["workspace"])))
    marker = paths["profile"] / "identity.json"
    if marker.is_symlink() or not marker.is_file():
        raise PlanError("--clean requires an owned profile identity; migrate legacy outputs explicitly")
    try:
        previous = json.loads(marker.read_text())
    except (OSError, ValueError) as exc:
        raise PlanError("--clean refuses invalid profile identity") from exc
    for key in ("schema_version", "target", "workspace", "paths", "ros_distro", "ros_version"):
        if previous.get(key) != identity(result)[key]:
            raise PlanError(f"--clean ownership mismatch: {key}")
    allowed = {"src", "identity.json"}
    if result["target"] != "x86_sim" or "generation" in result:
        allowed |= {"build", "devel", "install"}
    if "generation" in result:
        allowed |= {".build.lock", ".catkin_workspace", "install.ready.json"}
    if {p.name for p in paths["profile"].iterdir()} - allowed:
        raise PlanError("--clean refuses unexpected files in the profile directory")
    generated_markers = []
    if "generation" in result:
        generated_markers = [paths["profile"] / name
                             for name in ("install.ready.json", ".catkin_workspace")]
        for path in generated_markers:
            if path.is_symlink() or (path.exists() and not path.is_file()):
                raise PlanError(f"--clean refuses invalid generated marker: {path}")
    # Every check above runs before the first mutation; a refusal leaves all outputs intact.
    for path in generated_markers:
        path.unlink(missing_ok=True)
    cleared = {key: clear_owned_output(paths[key], mount_check)
               for key in ("source_view", "build", "devel", "install")}
    marker.unlink()
    return cleared


def prepare_view(result, paths):
    source_view = paths["source_view"]
    expected = {p["name"] for p in result["packages"]}
    if source_view.exists():
        unexpected = {p.name for p in source_view.iterdir()} - expected - {"CMakeLists.txt"}
        if unexpected:
            raise PlanError(f"unexpected source-view entries: {sorted(unexpected)}")
    top = source_view / "CMakeLists.txt"
    noetic_top = NOETIC / "share/catkin/cmake/toplevel.cmake"
    if top.exists() or top.is_symlink():
        if top.is_symlink():
            valid_top = top.resolve() == noetic_top
        else:
            valid_top = top.is_file() and noetic_top.is_file() and top.read_bytes() == noetic_top.read_bytes()
        if not valid_top:
            raise PlanError(f"foreign source-view CMakeLists.txt: {top}")
    for package in result["packages"]:
        original, xml_path = Path(package["path"]), Path(package["manifest"])
        destination = source_view / package["name"]
        if xml_path.name == "package.xml":
            if destination.is_symlink():
                if os.path.isabs(os.readlink(destination)) or destination.resolve() != original.resolve():
                    raise PlanError(f"source-view link mismatch: {destination}")
            elif destination.exists():
                raise PlanError(f"source-view package must be a managed symlink: {destination}")
        elif destination.exists() or destination.is_symlink():
            if destination.is_symlink() or not destination.is_dir():
                raise PlanError(f"manifest wrapper mismatch: {destination}")
            expected_children = {child.name for child in original.iterdir()} | {"package.xml"}
            if {p.name for p in destination.iterdir()} != expected_children:
                raise PlanError(f"manifest wrapper entries changed: {destination}")
            for child in destination.iterdir():
                if child.name == "package.xml":
                    if child.is_symlink() or child.read_bytes() != xml_path.read_bytes():
                        raise PlanError(f"manifest wrapper XML mismatch: {child}")
                elif not child.is_symlink() or child.resolve() != (original / child.name).resolve():
                    raise PlanError(f"manifest wrapper link mismatch: {child}")
    # Validate everything above before the first mutation.
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    for package in result["packages"]:
        original, xml_path = Path(package["path"]), Path(package["manifest"])
        destination = source_view / package["name"]
        if destination.exists() or destination.is_symlink():
            continue
        if xml_path.name == "package.xml":
            destination.symlink_to(os.path.relpath(original, source_view), target_is_directory=True)
        else:
            destination.mkdir()
            for child in original.iterdir():
                if child.name != "package.xml":
                    (destination / child.name).symlink_to(os.path.relpath(child, destination), target_is_directory=child.is_dir())
            (destination / "package.xml").write_bytes(xml_path.read_bytes())
    if result["target"] != "x86_sim":
        check_host_only_context(paths["source_view"])
    (paths["profile"] / "identity.json").write_text(json.dumps(identity(result), indent=2) + "\n")


def stage_missing_install_libs(paths, runner):
    devel, install = paths["devel"] / "lib", paths["install"] / "lib"
    if not (devel.is_dir() and install.is_dir()):
        return
    before = {path for path in install.rglob("*") if path.is_file() and not path.is_symlink()}
    runner(["cp", "-a", "-n", str(devel) + "/.", str(install)], check=True)
    staged = sorted(path for path in install.rglob("*")
                    if path.is_file() and not path.is_symlink() and path not in before)
    manifest = paths["install"] / "staged_libs.sha256"
    manifest.write_text("".join(f"{digest(path)}  ./{path.relative_to(install)}\n" for path in staged))


def materialize_external_symlinks(prefix, source_view=None):
    """Replace install symlinks that point outside the prefix with real copies.

    CMake preserves symlinks from the generated source view, so directory
    installs of linked resources would otherwise leave dangling links in the
    install tree. A link target that does not resolve from the install location
    is re-resolved through the matching source-view entry when available.
    Internal links are kept; unresolvable external links are fatal.
    """
    prefix = Path(prefix)
    resolved_prefix = prefix.resolve()
    source_view = Path(source_view).resolve() if source_view else None
    external, broken = [], []
    for dirpath, dirnames, filenames in os.walk(str(prefix), followlinks=False):
        for name in [*dirnames, *filenames]:
            path = Path(dirpath) / name
            if not path.is_symlink():
                continue
            target = Path(os.path.realpath(path))
            if within(target, resolved_prefix):
                continue
            if not target.exists() and source_view is not None:
                relative = path.relative_to(prefix)
                if len(relative.parts) >= 3 and relative.parts[0] == "share":
                    candidate = source_view.joinpath(*relative.parts[1:])
                    if candidate.exists():
                        target = candidate.resolve()
            if not target.exists():
                broken.append(str(path.relative_to(prefix)))
                continue
            external.append((path, target))
    if broken:
        raise PlanError("install contains broken external symlinks: %s"
                        % ", ".join(sorted(broken)))
    for path, target in external:
        path.unlink()
        if target.is_dir():
            shutil.copytree(target, path, symlinks=False)
        else:
            shutil.copy2(target, path)
    manifest = prefix / "materialized.symlinks.txt"
    manifest.write_text("".join(
        "%s <- %s\n" % (path.relative_to(prefix), target)
        for path, target in sorted(external)))
    return sorted(str(path.relative_to(prefix)) for path, _ in external)


def backfill_declared_plugin_assets(prefix, source_view):
    """Install plugin XMLs that package.xml declares but CMake does not install.

    Vendored packages keep the upstream files byte-for-byte, so a missing
    install(FILES) rule cannot be fixed in their CMakeLists. Copy only the
    exact XML paths declared as ``<nodelet plugin="${prefix}/...">`` from the
    source package into the install share; valid installed copies are kept.
    """
    prefix = Path(prefix)
    copied = []
    for entry in Path(source_view).iterdir():
        package_xml = entry / "package.xml"
        if not package_xml.is_file():
            continue
        try:
            root = ET.parse(package_xml).getroot()
        except (ET.ParseError, OSError):
            continue
        name = root.findtext("name")
        if not name:
            continue
        package_share = prefix / "share" / name
        if not package_share.is_dir():
            continue
        for nodelet in root.findall(".//nodelet"):
            declared = nodelet.get("plugin") or ""
            if not declared.startswith("${prefix}/"):
                continue
            relative = declared[len("${prefix}/"):]
            source = package_xml.parent / relative
            destination = prefix / "share" / name / relative
            if not source.is_file():
                continue
            if destination.is_file() and destination.stat().st_size > 0:
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            copied.append((str(destination.relative_to(prefix)), digest(source)))
    if copied:
        manifest = prefix / "backfilled.plugin_assets.txt"
        manifest.write_text("".join("%s  %s\n" % (sha, path) for path, sha in sorted(copied)))
    return sorted(path for path, _ in copied)


def _require_modern_setuptools():
    """公共包用 [project] 元数据；setuptools<61 会装成空壳。构建前就把版本挡在这里。"""
    import setuptools

    parts = setuptools.__version__.split(".")
    major, minor = int(parts[0]), int(parts[1])
    if (major, minor) < (61, 0):
        raise PlanError(
            "public packages need setuptools>=61, build environment has %s "
            "(the image pins it; do not pip-install by hand)"
            % setuptools.__version__)


def install_public_packages(result, paths, runner):
    packages = result.get("python_packages", {})
    if not packages:
        return
    _require_modern_setuptools()
    with tempfile.TemporaryDirectory(prefix="navigation-public-") as directory:
        stage = Path(directory)
        sources = []
        for name, source in packages.items():
            destination = stage / name
            shutil.copytree(source, destination, ignore=shutil.ignore_patterns(
                ".git", "__pycache__", "*.egg-info", "build"))
            sources.append(str(destination))
        built = stage / "packages"
        pip_command = [sys.executable, "-m", "pip", "--isolated", "install", "--quiet",
                       "--no-deps", "--no-compile", "--disable-pip-version-check"]
        if "generation" in result:
            # The supplied build environment already contains the packaging tools.
            pip_command.extend(("--no-index", "--no-build-isolation"))
        runner([*pip_command, "--target", str(built), *sources], check=True)
        installed = [item for item in sorted(built.rglob("*"))
                     if item.is_file() and item.suffix != ".pyc"]
        if not installed:
            raise PlanError("public packages produced no installable files")
        # ★2026-12-03（G2）★ 构建工具版本不足时，pip 会把 pyproject 包装成
        # `UNKNOWN-0.0.0.dist-info` 空壳（setuptools<61 不认 [project] 元数据），
        # 产物看着有文件、实际一个模块都没有。这里按清单逐个断言顶层包目录
        # （或单文件模块 <name>.py）存在，把「错产物」挡在安装之前，而不是等
        # 运行时 ImportError。
        missing = [name for name in packages
                   if not ((built / name).is_dir() or (built / f"{name}.py").is_file())]
        if missing:
            raise PlanError(
                "public packages installed without importable modules: %s "
                "(check setuptools>=61 in the build environment)" % ", ".join(sorted(missing)))
        inventory = "".join(f"{digest(item)}  {item.relative_to(built)}\n" for item in installed)
        for label in ("devel", "install"):
            prefix = paths[label]
            destination = prefix / "lib/python3/dist-packages"
            if not within(destination.resolve(), prefix) or destination.resolve() != destination:
                raise PlanError(f"unsafe public Python install prefix: {destination}")
            shutil.copytree(built, destination, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            (prefix / "python_packages.sha256").write_text(inventory)


def build(result, jobs, runner=subprocess.run, clean=False, install=False):
    if jobs > MAX_JOBS:
        print(f"[target-build] --jobs {jobs} exceeds hard limit {MAX_JOBS}; "
              f"using {MAX_JOBS}", file=sys.stderr)
        jobs = MAX_JOBS
    require_noetic()
    if "generation" not in result:
        return _build(result, jobs, runner, clean, install)
    import fcntl

    paths = {key: Path(value) for key, value in result["paths"].items()}
    output_root = Path(result["output_root"])
    check_outputs(paths, output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    generation_lock = output_root / ".build.lock"
    with os.fdopen(os.open(generation_lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), "r+") as generation_handle:
        try:
            fcntl.flock(generation_handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise PlanError(f"another generation build is active under: {output_root}") from exc
        paths["profile"].mkdir(parents=True, exist_ok=True)
        lock = paths["profile"] / ".build.lock"
        with os.fdopen(os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), "r+") as handle:
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise PlanError(f"target build already active: {paths['profile']}") from exc
            return _build(result, jobs, runner, clean, install)


def _build(result, jobs, runner, clean, install):
    if clean:
        clean_owned(result)
    paths = check_cache(result)
    ready = paths["profile"] / "install.ready.json"
    if "generation" in result and (ready.exists() or ready.is_symlink()):
        if ready.is_symlink() or not ready.is_file():
            raise PlanError(f"invalid install readiness marker: {ready}")
        ready.unlink()
    prepare_view(result, paths)
    names = ";".join(p["name"] for p in result["packages"])
    cmake_args = ["-DCMAKE_BUILD_TYPE=Release", "-DROS_EDITION=ROS1", "-DPYTHON_EXECUTABLE=/usr/bin/python3",
                  "-DCATKIN_ENABLE_TESTING=OFF", f"-DCATKIN_WHITELIST_PACKAGES={names}",
                  f"-DCATKIN_DEVEL_PREFIX={paths['devel']}", f"-DCMAKE_INSTALL_PREFIX={paths['install']}"]
    # The upstream simulator lacks a message-header target dependency. Configure
    # and generate selected-view messages before compilation; never edit upstream.
    if any(p["name"] == "livox_laser_simulation" for p in result["packages"]):
        top = paths["source_view"] / "CMakeLists.txt"
        if not top.exists():
            runner(["catkin_init_workspace", str(paths["source_view"])], check=True)
        runner(["cmake", str(paths["source_view"]), *cmake_args, "-G", "Unix Makefiles"], cwd=paths["build"], check=True)
        help_result = runner(["make", "help"], cwd=paths["build"], check=True, capture_output=True, text=True)
        message_targets = sorted(set(re.findall(r"^\.\.\. ([A-Za-z0-9_]+_generate_messages_cpp)$", help_result.stdout, re.M)))
        if message_targets:
            runner(["make", "-j1", *message_targets], cwd=paths["build"], check=True)
        else:
            jobs = 1
    base = (Path(result["workspace"]) if result["target"] == "x86_sim" and "generation" not in result
            else paths["profile"])
    command = ["catkin_make", "-C", str(base), "--source", str(paths["source_view"]),
               "--build", str(paths["build"]), *cmake_args]
    runner(command + [f"-j{jobs}"], check=True)
    if install:
        # Same cache/args as build; install space is verified by the caller.
        runner(command + ["install", f"-j{jobs}"], check=True)
        if result["target"] == "x86_sim":
            stage_missing_install_libs(paths, runner)
        install_public_packages(result, paths, runner)
        materialize_external_symlinks(paths["install"], paths["source_view"])
        backfill_declared_plugin_assets(paths["install"], paths["source_view"])
        if "generation" in result:
            setup = paths["install"] / "setup.bash"
            if not setup.is_file():
                raise PlanError(f"missing Catkin installation: {setup}")
            record = {"identity_sha256": digest(paths["profile"] / "identity.json"),
                      "install_prefix": str(paths["install"]), "setup_sha256": digest(setup)}
            inventory = paths["install"] / "python_packages.sha256"
            if inventory.is_file():
                record["python_inventory_sha256"] = digest(inventory)
            with ready.open("x") as stream:
                json.dump(record, stream, indent=2)
                stream.write("\n")
    return command


def main(argv=None):
    repo = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "build"))
    parser.add_argument("--target", required=True, choices=TARGETS)
    parser.add_argument("--workspace", type=Path, default=repo / "ws")
    parser.add_argument("--profiles", type=Path, default=repo / "tooling/build/profiles.json")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--workspaces-root", type=Path,
                        help="generate under system/target/ABI/build-key at this root")
    parser.add_argument("--abi", help="explicit target ABI for a generated workspace")
    parser.add_argument("--environment-sha256",
                        help="SHA-256 of the pinned builder image or environment lock")
    parser.add_argument("--clean", action="store_true", help="build only: clean fixed outputs owned by this target")
    parser.add_argument("--install", action="store_true", help="build only: also run catkin_make install with the same cache/args")
    parser.add_argument("--extra-source", action="append", default=[],
                        help="additional package roots merged into the target view (repeatable)")
    args = parser.parse_args(argv)
    try:
        if args.jobs < 1:
            raise PlanError("jobs must be positive")
        if args.clean and args.action != "build":
            raise PlanError("--clean is only valid with the explicit build action")
        if args.install and args.action != "build":
            raise PlanError("--install is only valid with the explicit build action")
        extra = list(args.extra_source)
        if args.target == "x86_sim" and not extra:
            default_extra = repo / "subprojects" / "simulation" / "ws" / "src"
            if default_extra.is_dir():
                extra.append(str(default_extra))
        layout_inputs = (args.workspaces_root, args.abi, args.environment_sha256)
        if any(layout_inputs) and not all(layout_inputs):
            raise PlanError("--workspaces-root, --abi and --environment-sha256 must be supplied together")
        result = plan(args.workspace, args.target, args.profiles, extra,
                      navigation_source=repo / "navigation",
                      workspaces_root=args.workspaces_root, abi=args.abi,
                      environment_sha256=args.environment_sha256)
        if args.action == "build":
            build(result, args.jobs, clean=args.clean, install=args.install)
        else:
            try:
                check_cache(result)
                result["cache_conflicts"] = []
            except PlanError as exc:
                result["cache_conflicts"] = [str(exc)]
            print(json.dumps(result, indent=2))
        return 0
    except (PlanError, OSError, subprocess.CalledProcessError) as exc:
        print(f"[target-build] {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
