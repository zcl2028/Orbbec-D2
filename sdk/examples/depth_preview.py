"""D2 毫米深度检测和实时预览。只在内存中处理深度帧。

默认统计 10 秒。加 --preview 持续预览，按 Q、Esc 或关闭窗口退出。
近红远蓝，黑色表示无回波，灰色表示超出标称量程。中心框显示当前帧
21×21 区域非零值的中位数。汇总按全部帧统计，比例取值 0 到 1。
"""
import argparse
import ctypes as c
import json
import os
from pathlib import Path
import time

import numpy as np

if __package__:
    from .capture import Frame, load_sdk
else:
    from capture import Frame, load_sdk

WIDTH, HEIGHT = 640, 400
DEPTH, MM = 3, 100
NEAR, FAR = 300, 1300
CX, CY = WIDTH // 2, HEIGHT // 2
WINDOW = "D2 depth"


def depth_view(frame):
    layout = (frame.sensor, frame.format, frame.width, frame.height, frame.stride, frame.bytes)
    if not frame.data or layout != (DEPTH, MM, WIDTH, HEIGHT, WIDTH * 2, WIDTH * HEIGHT * 2):
        raise ValueError(f"深度帧格式异常 {layout}")
    # SDK 持有缓冲区，仅在下次读取前使用。
    buf = (c.c_uint16 * (WIDTH * HEIGHT)).from_address(frame.data)
    return np.ctypeslib.as_array(buf).reshape(HEIGHT, WIDTH)


class Stats:
    def __init__(self):
        self.frames = self.nonzero = self.in_range = self.center_frames = 0
        self.center_in_range = 0
        self.first_ns = self.last_ns = self.gaps = self.bad_counter = 0
        # 持续预览时只保留直方图，不累积帧。
        self.hist = np.zeros(65536, dtype=np.int64)

    def add(self, depth, frame):
        if not self.frames:
            self.first_ns = frame.host_received_ns
        self.last_ns = frame.host_received_ns
        self.frames += 1
        self.gaps += bool(frame.flags & 8)
        self.bad_counter += bool(frame.flags & 4)
        samples = depth.ravel()[8:]  # 驱动覆盖了开头 16 字节
        self.nonzero += np.count_nonzero(samples)
        self.in_range += np.count_nonzero((samples >= NEAR) & (samples <= FAR))
        center = depth[CY-10:CY+11, CX-10:CX+11]
        valid = center[center != 0]
        if valid.size:
            self.center_frames += 1
            np.add.at(self.hist, valid, 1)
            median = float(np.median(valid))
            self.center_in_range += NEAR <= median <= FAR
            return median
        return None

    def summary(self):
        elapsed = self.last_ns - self.first_ns
        samples = self.frames * (WIDTH * HEIGHT - 8)
        counts = self.hist.cumsum()
        n = int(counts[-1])
        median = None
        if n:
            ranks = [(n - 1) // 2, n // 2]
            median = float(np.searchsorted(counts, ranks, side="right").mean())
        return {
            "frames": self.frames, "width": WIDTH, "height": HEIGHT,
            "host_fps": round((self.frames - 1) * 1e9 / elapsed, 2) if elapsed > 0 else None,
            "gap_events": self.gaps, "bad_counter": self.bad_counter,
            "nonzero_ratio": self.nonzero / samples if samples else 0,
            "in_300_1300_mm_ratio": self.in_range / samples if samples else 0,
            "center_nonzero_frames": self.center_frames,
            "center_in_range_frames": self.center_in_range,
            "center_nonzero_ratio": n / (self.frames * 441) if self.frames else 0,
            "center_median_mm": median,
            "center_status": ("no_return" if median is None else
                              "in_nominal_range" if NEAR <= median <= FAR else "out_of_range"),
        }


def show(cv2, depth, center):
    levels = (FAR - depth.astype(np.float32)) * (255 / (FAR - NEAR))
    image = cv2.applyColorMap(levels.clip(0, 255).astype(np.uint8), cv2.COLORMAP_TURBO)
    image[(depth < NEAR) | (depth > FAR)] = 55
    image[depth == 0] = 0
    if center is None:
        label = "No return"
    elif not NEAR <= center <= FAR:
        label = "Out of range"
    else:
        label = f"{center:g} mm"
    cv2.rectangle(image, (CX-10, CY-10), (CX+10, CY+10), (255, 255, 255), 1)
    cv2.rectangle(image, (0, 0), (WIDTH, 30), (20, 20, 20), -1)
    cv2.putText(image, f"Center: {label}     300-1300 mm     Q / Esc: exit", (8, 21),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.imshow(WINDOW, image)
    if (cv2.waitKey(1) & 255) in (27, ord("q"), ord("Q")):
        return False
    # OpenCV 4.5 GTK3 reports -1 for VISIBLE even on a live window.
    try:
        visible = cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE)
        if visible < 0:
            return cv2.getWindowProperty(WINDOW, cv2.WND_PROP_AUTOSIZE) >= 0
        return visible > 0
    except cv2.error:  # Some backends throw once the user closes the window.
        return False


def run(args):
    sdk = load_sdk(args.package)
    device = c.c_void_p()
    stats = Stats()

    def check(rc):
        if rc:
            raise RuntimeError((sdk.d2_error(device) or b"SDK error").decode(errors="replace"))

    if args.preview:
        if not (os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")):
            raise RuntimeError("没有图形会话，请去掉 --preview 运行检测")
        import cv2
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(WINDOW, WIDTH, HEIGHT)
    try:
        check(sdk.d2_open(c.byref(device)))
        check(sdk.d2_configure(device, DEPTH, MM, WIDTH, HEIGHT, 30))
        check(sdk.d2_start(device))
        frame = Frame()
        start = time.monotonic()
        while args.seconds is None or time.monotonic() - start < args.seconds:
            check(sdk.d2_read(device, 3000, c.byref(frame)))
            depth = depth_view(frame)
            center = stats.add(depth, frame)
            if args.preview and not show(cv2, depth, center):
                break
    except KeyboardInterrupt:
        pass
    finally:
        if device:
            sdk.d2_close(device)
        if args.preview:
            cv2.destroyAllWindows()
    print(json.dumps(stats.summary()))
    return 0 if stats.nonzero else 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path, help="含 lib/libd2sdk.so 的运行目录")
    parser.add_argument("--seconds", type=int, help="限制检测或预览秒数")
    parser.add_argument("--preview", action="store_true", help="打开 OpenCV 实时深度窗口")
    args = parser.parse_args()
    if args.seconds is not None and args.seconds <= 0:
        parser.error("--seconds 必须是正整数")
    if not args.preview and args.seconds is None:
        args.seconds = 10
    try:
        return run(args)
    except (RuntimeError, OSError, ValueError, ImportError) as error:
        parser.exit(2, f"深度检测失败，{error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
