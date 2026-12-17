import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from calibration import BackgroundCapture
from gestures import (GestureLatch, feature_distance, learn_template, pose_features,
                      pose_sketch, two_finger_sign)
from guide import gesture_card
from engine import CameraEngine
from effects import draw_log


def hand(dx=0, scale=1):
    p = [(0.0, .8, 0)] * 21
    for base in (5, 9):
        p[base] = (base / 50, .35, 0)
        p[base + 1] = (base / 50, .22, 0)
        p[base + 3] = (base / 50, .02, 0)
    for base in (13, 17):
        p[base] = (.4, .4, 0)
        p[base + 1] = (.4, .3, 0)
        p[base + 3] = (.4, .42, 0)
    return [SimpleNamespace(x=dx + x * scale, y=y * scale, z=z * scale) for x, y, z in p]


class RecognitionTest(unittest.TestCase):
    def test_default_and_personal_pose(self):
        a, b = hand(), hand(.2, .8)
        self.assertTrue(two_finger_sign(a, 640, 480))
        fa = pose_features([a], [a], 640, 480)
        fb = pose_features([b], [b], 640, 480)
        self.assertLess(feature_distance(fa, fb, 1), .00001)
        count, template = learn_template([(1, fa)] * 10)
        self.assertEqual(count, 1)
        self.assertEqual(feature_distance(fa, template, 1), 0)
        self.assertEqual(pose_sketch([a], 640, 480).shape, (1, 21, 2))
        self.assertEqual(gesture_card().size, (360, 336))

    def test_latch_tolerates_brief_gaps_and_requires_release(self):
        latch = GestureLatch()
        triggers = []
        for i in range(60):
            match = i not in (4, 20) and i < 40
            if latch.update(match, i * .05):
                triggers.append(i)
        self.assertEqual(len(triggers), 1)
        for i in range(60, 85):
            if latch.update(True, i * .05):
                triggers.append(i)
        self.assertEqual(len(triggers), 2)

    def test_teach_two_hands(self):
        a, b = hand(), hand(.3)
        result = SimpleNamespace(hand_landmarks=[a, b], hand_world_landmarks=[a, b])
        engine = CameraEngine()
        engine.hands = SimpleNamespace(detect_for_video=lambda *_: result)
        engine.teach_started = 0
        with patch("engine.save_config"):
            for i in range(20):
                engine.update_hands(None, 640, 480, 3 + i * .09)
            engine.update_hands(None, 640, 480, 5.1)
        self.assertEqual(engine.gesture_mode, "Personalizado")
        self.assertEqual(engine.template[0], 2)
        self.assertEqual(engine.sketch.shape, (2, 21, 2))
        _, match, _, _ = engine.update_hands(None, 640, 480, 5.2)
        self.assertTrue(match)

    def test_background_auto_and_manual(self):
        frame = np.full((20, 30, 3), 80, np.uint8)
        full = np.ones((20, 30), np.float32)
        empty = np.zeros_like(full)
        capture = BackgroundCapture(now=0)
        for i in range(20):
            capture.update(frame, empty, 5 + i * .1)
        done, plate = capture.update(frame, empty, 7.1)
        self.assertTrue(done)
        self.assertTrue(np.array_equal(plate, frame))
        capture = BackgroundCapture(now=0)
        for i in range(20):
            capture.update(frame, full, 5 + i * .1)
        self.assertIsNone(capture.update(frame, full, 7.1)[1])
        capture = BackgroundCapture(force=True, now=0)
        for i in range(20):
            capture.update(frame, full, 5 + i * .1)
        self.assertTrue(np.array_equal(capture.update(frame, full, 7.1)[1], frame))

    def test_log_is_vertical(self):
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        draw_log(frame, (230, 50, 160, 410))
        ys, xs = np.where(np.any(frame != 0, axis=2))
        self.assertGreater(ys.max() - ys.min(), 2.5 * (xs.max() - xs.min()))


if __name__ == "__main__":
    unittest.main()
