# Orbbec D2 · ROS 2 Humble 工作空间

`orbbec_d2_camera` 通过 OpenNI2 读取 D2 的深度和红外数据。C++ 节点 `d2_node` 独占相机，Python 节点 `d2_viewer` 和 `d2_check` 通过 ROS 2 订阅图像。预览与自检都不保存图像。

[安装与构建](#安装与构建) · [日常启动](#日常启动) · [双流自检](#双流自检) · [话题与参数](#话题与参数) · [故障排查](#故障排查)

## 安装与构建

实测环境为 Ubuntu 22.04 x86_64、ROS 2 Humble、USB 3.0 和 Mx6000 TornadoD2。请先安装 ROS 2 Humble，使用系统 Python 3 和 Bash。下面的命令从 **Orbbec-D2 仓库根目录**开始。已经构建过的用户可直接跳到[日常启动](#日常启动)。

### 1. 检查环境和设备

```bash
cd orbbec_d2_ws
source /opt/ros/humble/setup.bash
sudo apt install build-essential cmake unzip usbutils python3-colcon-common-extensions \
  python3-numpy python3-opencv libusb-1.0-0 libudev1 \
  ros-humble-ament-cmake ros-humble-rclcpp ros-humble-rclpy \
  ros-humble-rcl-interfaces ros-humble-sensor-msgs ros-humble-ros2launch
lsusb -d 2bc5:
```

输出应包含深度接口 `2bc5:060d`，设备名称可能显示为 Astra。如果只看到彩色接口 `2bc5:0505`，请先检查连接。

### 2. 准备 OpenNI2

**仓库不含厂商二进制文件。** 请自行取得 Orbbec 的 **OpenNI SDK ROS2 v1.0.2**。这里需要其中的 OpenNI **2.3.0.85 x64**。如果已有完整的 D2 运行目录，可将其 `include/` 和 `lib/` 放入 `vendor/d2/`，直接跳到第 4 步。

以下示例假定 ZIP 位于 `~/Downloads/`。测试所用文件的 SHA-256 为 `7e317216c2277b5dedfbdecea9a3cbc79768a6d28995a42c24f0e141967b6edb`，可用来比对版本。

```bash
SDK_ZIP="$HOME/Downloads/OpenNI_SDK_ROS2_v1.0.2_20220809_b32e47_linux.tar.zip"
sha256sum "$SDK_ZIP"
```

在同一终端解压 ZIP 中的 tar.gz。若已解压，可跳过前两行，直接把 `ASTRA` 指向已有的 `astra_camera` 目录。

```bash
mkdir -p build/openni-ros2
unzip -p "$SDK_ZIP" '*.tar.gz' | tar -xzf - -C build/openni-ros2
ASTRA="$PWD/build/openni-ros2/ros2_astra_camera/astra_camera"
ls "$ASTRA/include/openni2/OniCAPI.h" "$ASTRA/openni2_redist/x64/libOpenNI2.so"
```

### 3. 构建 D2 适配库

首次执行时，目标目录 `vendor/d2` 必须尚未创建。[打包器](../sdk/package.py)校验原库哈希，在独立副本中把枚举表的旧 PID `0300` 替换为 D2 的 `060d`，保留原始 SDK 和系统库。

```bash
python3 ../sdk/package.py --astra-x64 "$ASTRA" --output vendor/d2
cmake -S ../sdk -B build/d2-sdk \
  -DD2_PACKAGE="$PWD/vendor/d2" -DCMAKE_BUILD_TYPE=Release
cmake --build build/d2-sdk --target d2sdk -j2
```

### 4. 编译 ROS 2 包

```bash
./build.sh
```

修改 ROS 2 包源码后，重新执行这一步并重启节点。若只改了 [D2 适配库](../sdk/README.md)的 C++ 源码，先重新执行上一步的 `cmake --build` 命令，再运行 `./build.sh`。

## 日常启动

以下命令在 `orbbec_d2_ws/` 中执行，任选一条。也可从仓库根目录运行 `./orbbec_d2_ws/start.sh`。

```bash
# 桌面默认显示深度预览，无图形会话时只发布深度话题
./start.sh

# 无窗口，同时发布深度和红外
./start.sh enable_ir:=true preview:=false

# 同时发布深度和红外，并显示深度预览
./start.sh enable_ir:=true preview:=true
```

窗口中近处偏红，远处偏蓝，黑色表示无回波，灰色表示超出标称量程。中心白框显示 21 × 21 像素中落在 300–1300 毫米范围内的读数中位数。使用脚本启动预览后，按 **Q**、**Esc** 或关闭窗口会同时停止相机节点。无窗口时按 **Ctrl+C** 停止。

## 双流自检

在两个终端中分别进入 `orbbec_d2_ws/`。如果只希望本机接收图像，请在两个终端中都先执行 `export ROS_LOCALHOST_ONLY=1`。

**终端一** 启动深度和红外，保持运行。

```bash
./start.sh enable_ir:=true preview:=false
```

**终端二** 检查每路 120 帧，要求接收帧率至少为 25 Hz。

```bash
source /opt/ros/humble/setup.bash
source install/local_setup.bash
ros2 run orbbec_d2_camera d2_check --ir --frames 120 --min-fps 25
```

2026-12-12 在合并后的工作空间实测得到以下输出。非零比例随拍摄场景变化，不能用于判定测距精度。

```text
PASS /d2/depth/image_raw frames=120/120 fps=30.07 nonzero=72.89% bad_stamp=0 bad_layout=0
PASS /d2/ir/image_raw frames=120/120 fps=30.07 nonzero=68.55% bad_stamp=0 bad_layout=0
```

不带参数的 `d2_check` 只检查 60 帧深度图，默认超时 12 秒，不设最低帧率。仅当驱动启用了红外时才加 `--ir`。要检查伪彩图，在终端一启用 `preview:=true`，并在终端二的命令末尾加 `--color`。

## 话题与参数

所有图像均为 640 × 400 的 `sensor_msgs/msg/Image`，采用 SensorDataQoS。RViz 订阅时将 Reliability 设为 **Best Effort**。

| 话题 | 编码 | 内容与发布条件 |
| --- | --- | --- |
| `/d2/depth/image_raw` | `16UC1` | 默认发布，小端毫米深度，0 为无效值 |
| `/d2/ir/image_raw` | `mono16` | `enable_ir:=true` 时发布红外强度 |
| `/d2/depth/image_color` | `bgr8` | 预览节点运行且有订阅者时发布无标注的深度伪彩图 |

`start.sh` 会自动加载环境。直接使用下面的 launch 命令时，`preview` 和 `enable_ir` 的默认值均为 `false`。

```bash
source /opt/ros/humble/setup.bash
source install/local_setup.bash
ros2 launch orbbec_d2_camera d2.launch.py preview:=true enable_ir:=false
```

相机节点已运行时，可在加载环境的桌面终端用 `ros2 run orbbec_d2_camera d2_viewer` 单独打开预览，无需再启动驱动。

深度和伪彩图的默认坐标系为 `d2_depth_optical_frame`，红外为 `d2_ir_optical_frame`。ROS 时间戳取主机收到帧的时间。原始深度保留超量程读数。未验证深度与红外配准、曝光同步或全量程测距精度，当前不发布 `CameraInfo`、TF 或点云。

## 故障排查

| 现象 | 检查方法 |
| --- | --- |
| `Missing ... libd2sdk.so` | 确认已完成第 3 步，并在工作空间中检查 `vendor/d2/lib/libd2sdk.so` |
| `upstream file mismatch` | 核对 ZIP 版本和 `ASTRA` 路径。打包器只接受哈希匹配的原库 |
| 相机打不开 | 检查 USB ID 和设备节点读写权限，关闭其他取流程序。重新插拔后重启驱动 |
| 预览全黑或全灰 | 将书或纸箱放在镜头正前方约 50 厘米处，观察中心读数 |
| 话题存在但收不到图 | 确认两端 ROS 域与网络设置一致，订阅端使用 Best Effort。伪彩话题还需要运行预览节点 |
| USB 线程优先级警告 | 用 `d2_check` 检查接收帧率、格式和时间戳。上面的双流实测出现过此警告，两路均通过检查 |

[返回仓库首页](../README.md) · [SDK 使用说明](../sdk/README.md) · [MIT 许可](../LICENSE) · [第三方说明](../THIRD_PARTY_NOTICES.md)
