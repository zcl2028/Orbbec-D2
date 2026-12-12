#include <cstdint>
#include <memory>
#include <stdexcept>
#include <string>

#include <rcl_interfaces/msg/parameter_descriptor.hpp>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/image_encodings.hpp>
#include <sensor_msgs/msg/image.hpp>

#include "d2sdk.h"

namespace {
using Image = sensor_msgs::msg::Image;
constexpr int kWidth = 640;
constexpr int kHeight = 400;
constexpr int kFps = 30;

class D2Camera final : public rclcpp::Node {
 public:
  D2Camera() : Node("d2_camera", "/d2") {
    rcl_interfaces::msg::ParameterDescriptor startup;
    startup.read_only = true;
    const bool enable_ir = declare_parameter("enable_ir", false, startup);
    depth_frame_ = declare_parameter<std::string>("depth_frame_id", "d2_depth_optical_frame", startup);
    ir_frame_ = declare_parameter<std::string>("ir_frame_id", "d2_ir_optical_frame", startup);
    if (depth_frame_.empty() || (enable_ir && ir_frame_.empty())) {
      throw std::invalid_argument("Optical frame IDs must be nonempty");
    }

    D2Device *raw = nullptr;
    check(d2_open(&raw));
    device_.reset(raw);
    check(d2_configure(raw, D2_DEPTH, D2_DEPTH_MM, kWidth, kHeight, kFps));
    const auto qos = rclcpp::SensorDataQoS();
    depth_ = create_publisher<Image>("depth/image_raw", qos);
    if (enable_ir) {
      check(d2_configure(raw, D2_IR, D2_GRAY16, kWidth, kHeight, kFps));
      ir_ = create_publisher<Image>("ir/image_raw", qos);
    }
    check(d2_start(raw));
    RCLCPP_INFO(get_logger(), "D2 640x400 @ 30 Hz: %s (16UC1 mm)", depth_->get_topic_name());
    if (ir_) {
      RCLCPP_INFO(get_logger(), "Infrared: %s (mono16)", ir_->get_topic_name());
    }
  }

  void read_and_publish() {
    D2Frame frame{};
    const int rc = d2_read(device_.get(), 1000, &frame);
    if (!rclcpp::ok()) return;
    if (rc == D2_TIMEOUT && ++timeouts_ < 3) {
      RCLCPP_WARN(get_logger(), "Waiting for the D2 stream");
      return;
    }
    check(rc);
    timeouts_ = 0;
    // ROS receive time. The vendor clock is not a ROS epoch or a verified exposure time.
    const auto stamp = now();
    const bool depth = frame.sensor == D2_DEPTH;
    if ((!depth && (frame.sensor != D2_IR || !ir_)) ||
        frame.format != (depth ? D2_DEPTH_MM : D2_GRAY16) ||
        frame.width != kWidth || frame.height != kHeight || !frame.data ||
        frame.stride != 2 * kWidth || frame.bytes != 2 * kWidth * kHeight) {
      throw std::runtime_error("Unexpected D2 image layout");
    }
    if (frame.flags & (D2_COUNTER_GAP | D2_COUNTER_NONINCREASING)) {
      RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 2000, "%s frame counter discontinuity at %d",
                           depth ? "Depth" : "IR", frame.frame_index);
    }

    auto image = std::make_unique<Image>();
    image->header.stamp = stamp;
    image->header.frame_id = depth ? depth_frame_ : ir_frame_;
    image->width = frame.width;
    image->height = frame.height;
    image->encoding = depth ? sensor_msgs::image_encodings::TYPE_16UC1
                            : sensor_msgs::image_encodings::MONO16;
    image->is_bigendian = false;
    image->step = frame.stride;
    // The SDK buffer is invalidated by the next read for this sensor.
    const auto *pixels = static_cast<const uint8_t *>(frame.data);
    image->data.assign(pixels, pixels + frame.bytes);
    (depth ? depth_ : ir_)->publish(std::move(image));
  }

 private:
  void check(int rc) const {
    if (rc != D2_OK) throw std::runtime_error(d2_error(device_.get()));
  }

  std::unique_ptr<D2Device, decltype(&d2_close)> device_{nullptr, d2_close};
  rclcpp::Publisher<Image>::SharedPtr depth_, ir_;
  std::string depth_frame_, ir_frame_;
  int timeouts_ = 0;
};
}  // namespace

int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  int status = 0;
  try {
    auto camera = std::make_shared<D2Camera>();
    rclcpp::executors::SingleThreadedExecutor executor;
    executor.add_node(camera);
    // Let incoming frames pace the loop. All SDK calls stay on this thread.
    while (rclcpp::ok()) {
      camera->read_and_publish();
      if (rclcpp::ok()) executor.spin_some();
    }
  } catch (const std::exception &e) {
    if (rclcpp::ok()) {
      RCLCPP_ERROR(rclcpp::get_logger("d2_camera"), "%s", e.what());
      status = 1;
    }
  }
  if (rclcpp::ok()) rclcpp::shutdown();
  return status;
}
