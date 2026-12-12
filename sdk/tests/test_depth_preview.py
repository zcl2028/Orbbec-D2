import ctypes as c
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path]):
    from examples import depth_preview as preview


class DepthPreviewTest(unittest.TestCase):
    def setUp(self):
        self.depth = np.zeros((400, 640), dtype=np.uint16)
        self.frame = preview.Frame(data=self.depth.ctypes.data, bytes=self.depth.nbytes,
                                   sensor=3, format=100, width=640, height=400, stride=1280)

    def test_reject_bad_buffer(self):
        self.frame.bytes -= 2
        with self.assertRaises(ValueError):
            preview.depth_view(self.frame)

    def test_center_and_range(self):
        stats = preview.Stats()
        self.depth[0, :8] = 800
        self.depth[200, 320:324] = [182, 300, 1300, 1500]
        self.assertEqual(stats.add(preview.depth_view(self.frame), self.frame), 800)
        self.depth.fill(0)
        self.frame.host_received_ns = 40_000_000
        self.frame.flags = 8
        self.assertIsNone(stats.add(self.depth, self.frame))
        info = stats.summary()
        self.assertEqual(info["center_median_mm"], 800)
        self.assertEqual(info["center_nonzero_frames"], 1)
        self.assertEqual(info["center_in_range_frames"], 1)
        self.assertEqual(info["center_status"], "in_nominal_range")
        self.assertEqual(info["nonzero_ratio"], 4 / (2 * (640 * 400 - 8)))
        self.assertEqual(info["in_300_1300_mm_ratio"], 2 / (2 * (640 * 400 - 8)))
        self.assertEqual(info["host_fps"], 25)
        self.assertEqual(info["gap_events"], 1)

    def test_nonzero_out_of_range(self):
        stats = preview.Stats()
        self.depth.fill(193)
        stats.add(self.depth, self.frame)
        info = stats.summary()
        self.assertEqual(info["center_status"], "out_of_range")
        self.assertEqual(info["center_in_range_frames"], 0)
        self.assertEqual(info["in_300_1300_mm_ratio"], 0)

    def test_gtk_window_visibility(self):
        cv2 = Mock()
        cv2.applyColorMap.return_value = np.zeros((400, 640, 3), dtype=np.uint8)
        cv2.waitKey.return_value = -1
        cv2.getWindowProperty.side_effect = [-1, 0, -1, -1]
        self.assertTrue(preview.show(cv2, self.depth, None))
        self.assertFalse(preview.show(cv2, self.depth, None))
        cv2.waitKey.return_value = ord("q")
        self.assertFalse(preview.show(cv2, self.depth, None))

    def test_all_zero_fails_and_closes(self):
        def fake_open(ptr):
            c.cast(ptr, c.POINTER(c.c_void_p))[0] = 1
            return 0

        def fake_read(device, timeout, ptr):
            c.memmove(ptr, c.byref(self.frame), c.sizeof(self.frame))
            return 0

        with patch.object(preview, "load_sdk") as load, \
             patch.object(preview.time, "monotonic", side_effect=[0, 0, 10]), \
             patch.object(sys, "argv", ["depth_preview.py", "fake"]), \
             patch.object(sys, "stdout", new_callable=io.StringIO) as output:
            sdk = load.return_value
            sdk.d2_open.side_effect = fake_open
            sdk.d2_read.side_effect = fake_read
            sdk.d2_configure.return_value = sdk.d2_start.return_value = 0
            self.assertEqual(preview.main(), 3)
            self.assertIsNone(json.loads(output.getvalue())["center_median_mm"])
            sdk.d2_close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
