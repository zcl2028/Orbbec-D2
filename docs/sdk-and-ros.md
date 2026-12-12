# SDK v2 与 ROS 2 路线

本项目通过 [D2 适配层](../sdk/README.md)调用 OpenNI2。Linux x86_64 使用 astra_camera 随附的 2.3.0.85，ARM64 和 Windows 使用 2.3.0.86 beta6。`sdk/` 的 v0.2.0 是本项目模块版本。

| 路线 | 对本样机的状态 |
|---|---|
| OpenNI2 + D2兼容补丁 | 已取深度/IR；当前使用 |
| [本仓库的 ROS 2 Humble 节点](../orbbec_d2_ws/README.md) | 已在 Ubuntu 22.04 x86_64 上验证 640×400 深度和红外双流，约 30 Hz |
| Orbbec SDK v1 | 官方支持表未列D2；没有得到本样机可用结论 |
| Orbbec SDK v2 | 未做桥接，未验证原生支持 |
| OrbbecSDK_ROS2 main | 旧SDK路线，可作ROS2消息和启动组织参考；没有D2适配验收 |
| OrbbecSDK_ROS2 v2-main | SDKv2路线，不会自动让OpenNI D2兼容 |

外层数据桥接最多复用部分上层接口，不能补出新硬件协议、固件能力、曝光同步、几何标定或官方支持资格。当前优先保留已工作的OpenNI2链路。

当前节点发布毫米深度图和可选的红外图，使用主机收到帧时的 ROS 时钟。伪彩话题由深度图生成。未验证硬件同步、几何配准或标定精度，当前不发布 `CameraInfo`、TF 或点云。

官方入口：[OpenNI](https://github.com/orbbec/OpenNI_SDK)、[SDK v2](https://github.com/orbbec/OrbbecSDK_v2)、[ROS2 main](https://github.com/orbbec/OrbbecSDK_ROS2/tree/main)、[ROS2 v2-main](https://github.com/orbbec/OrbbecSDK_ROS2/tree/v2-main)。支持列表会变化，提交问题前再核对上游。
