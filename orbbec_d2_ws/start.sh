#!/usr/bin/env bash
# Desktop default: show a window. Pass preview:=false for a headless publisher.
set -eo pipefail
cd "$(dirname "$(realpath "$0")")"
if [[ ! -f install/local_setup.bash ]]; then
  ./build.sh
fi
source /opt/ros/humble/setup.bash
source install/local_setup.bash
preview=false
if [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]]; then
  preview=true
fi
for arg in "$@"; do
  if [[ "$arg" == preview:=* ]]; then
    exec ros2 launch orbbec_d2_camera d2.launch.py "$@"
  fi
done
exec ros2 launch orbbec_d2_camera d2.launch.py preview:="$preview" "$@"
