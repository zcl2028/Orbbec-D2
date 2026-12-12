# Orbbec D2 深度相机 · OpenNI2 与 ROS 2 Humble

[ROS 2 安装与启动](orbbec_d2_ws/README.md) · [Linux 独立 SDK](sdk/README.md) · [Windows 指南](docs/windows.md) · [驱动版本](docs/downloads.md) · [常见问题](#常见问题)

这块奥比中光／蚂里奥 D2 单目结构光相机购自淘宝，**28 元包邮**。插上 USB 后，系统能识别相机，原版 OpenNI2 却找不到深度设备。排查发现，驱动的设备列表漏掉了 D2 的产品编号 `060d`。本项目在独立副本中补上该编号，恢复毫米深度图和红外图输出，无需刷固件或替换系统库。

**实机结果**

在 Ubuntu 22.04 x86_64、ROS 2 Humble、USB 3.0 环境下，深度和红外同时输出 **640 × 400** 图像。订阅端各收到 **120 帧**，两路均为 **30.07 Hz**，图像格式正确，时间戳逐帧递增。[复现这次测试](orbbec_d2_ws/README.md#双流自检)

> 适配对象为 **Mx6000 TornadoD2**，深度接口 `2bc5:060d`，彩色接口 `2bc5:0505`。D2 Pro 和其他硬件版本需要单独验证。仓库不附带厂商 SDK 或编译好的驱动。

## 选择运行方式

| 想做什么 | 已验证的环境 | 从这里开始 |
| --- | --- | --- |
| 通过 ROS 2 发布深度和红外，打开伪彩预览 | Ubuntu 22.04 x86_64，Humble | [ROS 2 工作空间](orbbec_d2_ws/README.md) |
| 用 Python 预览深度图，或用 C / C++ 取流 | Linux x86_64，OpenNI 2.3.0.85 | [独立 SDK 快速启动](sdk/README.md#linux-x86_64-快速启动) |
| 在 RDK X5 上同时采集深度和红外 | Linux ARM64，OpenNI 2.3.0.86 beta6 | [ARM64 构建](sdk/README.md#linux-arm64-构建) |
| 在 Windows 上测距或预览红外 | Windows x64，OpenNI 2.3.0.86 beta6 | [驱动安装与探针](docs/windows.md) |
| 只采集 RGB 彩色画面 | Linux UVC，USB ID `2bc5:0505` | [OpenCV 取流参考](integrations/x5-ui/README.md) |

## ROS 2 快速开始

### 首次安装

```bash
git clone https://github.com/NorthQian/Orbbec-D2.git
cd Orbbec-D2
lsusb -d 2bc5:060d
```

先确认能看到深度设备，再按[安装与构建](orbbec_d2_ws/README.md#安装与构建)准备 **OpenNI SDK ROS2 v1.0.2** 中的 x64 运行库并编译。该包内的 OpenNI 版本是 **2.3.0.85**。打包器校验原库的 SHA-256，版本不同会停止。

### 日常启动

构建完成后，在仓库根目录任选一条命令。每次只启动一个相机驱动。

```bash
# 桌面预览深度图
./orbbec_d2_ws/start.sh

# 同时发布深度与红外，适合 SSH 或无显示器的主机
./orbbec_d2_ws/start.sh enable_ir:=true preview:=false
```

把书或纸箱放在镜头前约 50 厘米，观察白框内的距离。**近处偏红，远处偏蓝**。黑色表示无回波，灰色表示读数超出 300–1300 毫米的标称量程。按 **Q**、**Esc** 或 **Ctrl+C** 退出。

### 订阅图像

三路话题均使用 `sensor_msgs/msg/Image`。在 RViz 中添加 Image 显示项时，将 Reliability 设为 **Best Effort**。

| 话题 | 编码 | 含义 |
| --- | --- | --- |
| `/d2/depth/image_raw` | `16UC1` | 默认发布，单位为毫米，0 表示无效值 |
| `/d2/ir/image_raw` | `mono16` | 启用 `enable_ir:=true` 后发布红外强度 |
| `/d2/depth/image_color` | `bgr8` | 预览节点按需生成的深度伪彩图，RGB 彩色相机走独立 UVC 接口 |

驱动运行时，在仓库根目录另开终端检查深度话题。启用红外后，可在最后一行追加 `--ir`。

```bash
source /opt/ros/humble/setup.bash
source orbbec_d2_ws/install/local_setup.bash
ros2 run orbbec_d2_camera d2_check
```

## 常见问题

**能看到彩色画面，为什么没有深度图？**

D2 的深度和彩色接口分别枚举。看到 `/dev/video0` 只能证明系统发现了视频设备。用 `lsusb -d 2bc5:060d` 检查深度接口，确认当前用户可读写对应的 USB 节点，并关闭其他占用相机的程序。

**为什么官方写 400 × 640，收到的却是 640 × 400？**

适配器向 OpenNI 请求 400 × 640 的标准深度流，驱动旋转后输出 640 × 400。适配器将被驱动覆盖的前 8 个深度样本置零。使用实际输出尺寸和步长读取图像，标定参数也需要按输出方向核验。[帧格式说明](docs/reverse-engineering/driver_findings.md)

**如何判断距离是否可信？**

先在 0.3–1.3 米范围内放置已知距离的目标。无回波、超量程和错误匹配都可能造成误判，非零读数也可能有误。ROS 消息使用主机接收时间。此次取流测试没有验证测距精度、曝光同步或几何配准，节点暂未发布 `CameraInfo`、TF 和点云。

**能同时开高清深度和高清红外吗？**

请用标准模式进行双流采集。RDK X5 的 USB 3.0 实验中，单路高清深度或红外可达到约 30 Hz，高清双流会触发超时，适配器已禁止该组合。[性能与限制](docs/performance.md)

## 硬件与其他实验

<details>
<summary>D2 官方产品图与标称参数</summary>

[![奥比中光 D2 官方产品图](https://www.orbbec.com.cn/uploads/20211107/4476252a81340ec42a40de474f4f9ffb.jpg)](https://www.orbbec.com.cn/index/product/info.html?cate=38&id=31)

下表沿用[官方产品页](https://www.orbbec.com.cn/index/product/info.html?cate=38&id=31)的宽高顺序，详见 [D2 规格与型号辨识记录](docs/research-notes/01_产品参数与型号辨识.md)。产品图由官网提供，版权归原权利人所有。

| 参数 | 厂商标称值 |
| --- | --- |
| 技术 / 基线 | 单目 3D 结构光 / 55 mm |
| 深度距离 | 0.3–1.3 m |
| 深度分辨率 | 800×1280、400×640，均为 30 fps |
| 彩色分辨率 | 1536×2048 @ 15 fps，696×928、768×1024、480×640、240×320 @ 30 fps |
| 精度 | 0.3 m 时 ±0.3 mm，1 m 时 ±3 mm |
| 深度 FOV | H45° / V68° / D78°（±3%） |
| 彩色 FOV | H58.5° / V72° / D86.5°（±5%） |
| 功耗 / 数据接口 | ≤2.2 W / USB 2.0、USB 3.0 |
| 供电接口 | Type-C |
| 官网列出的系统 | Android、Windows 7、Windows 10 |
| 使用环境 | 室内、室外（80000 Lux @ 1 m） |
| 工作温度 | −20～50 °C |
| 尺寸 | 107.00 × 27.60 × 21.00 mm |
| 安全 | Class 1，产品简介另提及 RoHS |

历史样机固件为 5.8.23。标称参数和实际取流结果应分开理解，0.1 mm 输出单位也不能代表测距精度。

</details>

- [标定与时序工具](tools/calibration/README.md)包含出厂参数解码、棋盘格和时序检查工具。
- [RDK X5 应用锁](integrations/x5-ui/README.md)使用 RGB 人脸与 PIN。照片或视频可能冒用人脸，务必保留 PIN。[深度与红外防伪](experiments/ir-face/README.md)仍处于实验阶段。
- [Windows Hello 研究](docs/windows-hello.md)记录了红外源的接入进展，目前尚不能用于 Hello 登录。
- [SDK 与 ROS 2 路线](docs/sdk-and-ros.md)说明本项目使用的 OpenNI2 适配层及 Orbbec SDK v2 的支持情况。

## 开发与验证

[SDK 源码](sdk/) · [ROS 2 包](orbbec_d2_ws/src/orbbec_d2_camera/) · [Windows 工具](windows/) · [早期 Linux 加载器](linux/) · [模型清单](models/) · [资料索引](docs/source-inventory.md)

在仓库根目录另开终端运行离线测试。ROS 2 节点使用系统 Python，请将下面的虚拟环境留在测试终端。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python tools/check_publication.py
python -m unittest discover -s sdk/tests -v
python -m unittest discover -s models -p 'test_*.py' -v
PYTHONPATH=integrations/x5-ui python -m unittest discover -s integrations/x5-ui/tests -v
PYTHONPATH=tools/calibration python -m unittest discover -s tools/calibration -p 'test_*.py' -v
PYTHONPATH=experiments/ir-face:integrations/x5-ui python -m unittest discover -s experiments/ir-face/tests -v
python tools/calibration/timing_probe.py --self-test
python tools/calibration/read_factory.py --self-test
```

离线测试使用合成数据、模拟相机和临时目录。实机取流请按上方的 [ROS 2 自检步骤](orbbec_d2_ws/README.md#双流自检)验证。历史版本的 [WSL 检查记录](evidence/publication-checks.json)和[源码来源清单](evidence/provenance.json)可供追溯。

## 参与与许可

提交问题前请阅读[已知限制](docs/known-issues.md)、[贡献指南](CONTRIBUTING.md)和[安全边界](SECURITY.md)。请附型号、固件、USB ID 和速率、系统架构、原库 SHA-256、复现命令及脱敏日志，避免上传照片、人脸特征、PIN 或密钥。

本项目由社区维护，与奥比中光无隶属关系。自研代码采用 [MIT 许可](LICENSE)，厂商 SDK、模型、微软参考代码和官方图片的权利归属见[第三方说明](THIRD_PARTY_NOTICES.md)。本项目不刷固件、不调整激光安全参数，也不提供认证或精度保证。
