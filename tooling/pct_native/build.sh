#!/usr/bin/env bash
# Build the isolated Noetic/x86 runtime from a pinned PCT_planner source archive.
set -euo pipefail
tool=$(dirname "$(realpath "$0")")
archive=$(realpath "${1:?supply the upstream tar.gz and a Python 3.8 wheel directory}")
wheels=$(realpath "${2:?supply offline wheels}")
root=/opt/pct-native
test "$(uname -m)" = x86_64
python3 -c 'import sys; assert sys.version_info[:2] == (3, 8)'
echo "bc662bf661ff6b7c6609d1fe2a8c6cc07f0d3862930a6c3bd6543d7ae8ef0af4  $archive" | sha256sum -c -
cd "$root"
if [[ -n "$(ls -A)" ]]; then
    echo "Use an empty, writable mount at $root" >&2
    exit 1
fi
tar --no-same-owner -xzf "$archive" --strip-components=1
patch --batch --fuzz=0 -p1 < "$tool/support.patch"
cd planner/lib
for project in 3rdparty/gtsam-4.1.1 3rdparty/osqp .; do
    cmake -S "$project" -B "$project/build" -DCMAKE_INSTALL_PREFIX="$PWD/$project/install" \
        -DCMAKE_BUILD_TYPE=Release -DGTSAM_USE_SYSTEM_EIGEN=ON -DGTSAM_BUILD_UNSTABLE=OFF \
        -DGTSAM_BUILD_TESTS=OFF -DGTSAM_BUILD_EXAMPLES_ALWAYS=OFF -DGTSAM_WITH_TBB=OFF \
        -DPYTHON_EXECUTABLE=/usr/bin/python3
    cmake --build "$project/build" --parallel "${PCT_JOBS:-4}"
    if [[ $project != . ]]; then cmake --install "$project/build"; fi
done
cp build/src/{a_star/a_star*,trajectory_optimization/traj_opt*,ele_planner/ele_planner*,map_manager/py_map_manager*}.so .
python3 -m pip install --no-index --require-hashes --find-links="$wheels" --no-deps --no-compile \
    -r "$tool/requirements.txt" --target "$root/python"
cp "$tool/worker.py" "$root/"
