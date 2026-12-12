#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname "$(realpath "$0")")"
source /opt/ros/humble/setup.bash
colcon build --packages-select orbbec_d2_camera --cmake-args -DCMAKE_BUILD_TYPE=Release
