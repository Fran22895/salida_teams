"""Offline checks for packaged models and effect rendering, without opening the camera."""
import json
import time
import traceback
from pathlib import Path
from types import SimpleNamespace

import mediapipe as mp
import numpy as np

from engine import CameraEngine, two_finger_sign
from effects import draw_crows, draw_log, draw_smoke


def run(path):
    result = {"ok": False}
    engine = CameraEngine()
    try:
        engine.init_models()
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame)
        mask = engine.segmenter.segment_for_video(image, 1).confidence_masks[0].numpy_view()
        hands = engine.hands.detect_for_video(image, 1)
        assert mask.shape[:2] == (480, 640)
        assert len(hands.hand_landmarks) == 0
        points = [SimpleNamespace(x=0.0, y=0.0, z=0.0) for _ in range(21)]
        for base in (5, 9):
            points[base] = SimpleNamespace(x=base / 50, y=.35, z=0)
            points[base + 1] = SimpleNamespace(x=base / 50, y=.22, z=0)
            points[base + 3] = SimpleNamespace(x=base / 50, y=.02, z=0)
        points[0] = SimpleNamespace(x=.1, y=.75, z=0)
        for base in (13, 17):
            points[base] = SimpleNamespace(x=.4, y=.4, z=0)
            points[base + 1] = SimpleNamespace(x=.4, y=.3, z=0)
            points[base + 3] = SimpleNamespace(x=.4, y=.42, z=0)
        assert two_finger_sign(points, 640, 480)
        draw_crows(frame, (120, 45, 390, 420), .4)
        draw_log(frame, (120, 45, 390, 420))
        draw_smoke(frame, (120, 45, 390, 420), .3)
        assert frame.any()
        result = {"ok": True, "mask_shape": list(mask.shape), "effects": "ok", "gesture": "ok"}
    except Exception:
        result["error"] = traceback.format_exc()
    finally:
        for model in (engine.hands, engine.segmenter):
            if model is not None:
                model.close()
        Path(path).write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result["ok"]
