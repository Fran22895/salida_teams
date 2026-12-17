"""Exercise the camera loop with synthetic frames. No webcam is opened."""
import time
import unittest
from types import SimpleNamespace

import numpy as np

from engine import CameraEngine


class FakeCamera:
    def __init__(self):
        self.person = False

    def read(self):
        time.sleep(.025)
        frame = np.full((120, 160, 3), 35, dtype=np.uint8)
        if self.person:
            frame[15:115, 48:112] = 190
        return True, frame

    def release(self):
        pass


class FakeSegmenter:
    def segment_for_video(self, image, timestamp):
        frame = image.numpy_view()
        mask = (frame[:, :, 0] > 100).astype(np.float32)[..., None]
        return SimpleNamespace(confidence_masks=[SimpleNamespace(numpy_view=lambda: mask)])

    def close(self):
        pass


class FakeHands:
    def detect_for_video(self, image, timestamp):
        return SimpleNamespace(hand_landmarks=[])

    def close(self):
        pass


class TestEngine(CameraEngine):
    def init_models(self):
        self.segmenter = FakeSegmenter()
        self.hands = FakeHands()

    def open_camera(self):
        self.cap = FakeCamera()


def wait_for(predicate, timeout=12):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        if predicate():
            return
        time.sleep(.04)
    raise AssertionError("Tiempo de espera agotado")


class PipelineTest(unittest.TestCase):
    def test_calibrate_vanish_and_return(self):
        engine = TestEngine()
        engine.start()
        try:
            wait_for(lambda: engine.snapshot()[1]["ready"])
            engine.send("calibrate")
            wait_for(lambda: engine.snapshot()[1]["calibrated"])
            engine.cap.person = True
            wait_for(lambda: engine.snapshot()[0][60, 80, 0] == 190)
            engine.send("toggle")
            wait_for(lambda: engine.snapshot()[1]["hidden"])
            wait_for(lambda: engine.snapshot()[0][60, 80, 0] == 35)
            engine.send("mode", "Tronco")
            wait_for(lambda: engine.snapshot()[0][80, 80, 0] != 35)
            engine.send("toggle")
            wait_for(lambda: not engine.snapshot()[1]["hidden"])
            wait_for(lambda: engine.snapshot()[0][60, 80, 0] == 190)
        finally:
            engine.send("stop")
            engine.join(timeout=3)
        self.assertFalse(engine.is_alive())


if __name__ == "__main__":
    unittest.main()
