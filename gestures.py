"""Hand-pose features, teaching and time-based gesture recognition."""
import json
import os
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

TIPS = (4, 8, 12, 16, 20)
CHAINS = ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (0, 9, 10, 11, 12),
          (0, 13, 14, 15, 16), (0, 17, 18, 19, 20))
PAIR_A, PAIR_B = np.triu_indices(21, 1)
WEIGHTS = np.where(np.isin(PAIR_A, TIPS) | np.isin(PAIR_B, TIPS), 1.8, 1.0)
THRESHOLDS = {"Precisa": .12, "Normal": .18, "Flexible": .24}
ANCHORS = (0, 5, 9, 8, 12)


def coordinates(points, width=1, height=1):
    return np.array([(p.x * width, p.y * height, p.z * width) for p in points], dtype=float)


def finger_flags(points, width, height, world=None, tolerance="Normal"):
    p = coordinates(world) if world is not None else coordinates(points, width, height)
    wrist = p[0]
    straight_limit, folded_limit = {"Precisa": (-.62, -.55), "Normal": (-.45, -.68),
                                    "Flexible": (-.25, -.78)}.get(tolerance, (-.45, -.68))

    def bend(a, b, c):
        u, v = p[a] - p[b], p[c] - p[b]
        return float(np.dot(u, v) / max(1e-9, np.linalg.norm(u) * np.linalg.norm(v)))

    def extended(mcp, pip, tip):
        return (bend(mcp, pip, tip) < straight_limit
                and np.linalg.norm(p[tip] - wrist) > .98 * np.linalg.norm(p[pip] - wrist))

    def folded(mcp, pip, tip):
        return (bend(mcp, pip, tip) > folded_limit
                or np.linalg.norm(p[tip] - wrist) < 1.12 * np.linalg.norm(p[pip] - wrist))

    return (extended(5, 6, 8), extended(9, 10, 12),
            folded(13, 14, 16), folded(17, 18, 20))


def two_finger_sign(points, width, height, world=None):
    return all(finger_flags(points, width, height, world))


def pose_features(hands, worlds, width, height):
    """Distances remove position, scale and orientation from each hand's shape."""
    if not hands or len(hands) > 2:
        return None
    order = sorted(range(len(hands)), key=lambda i: hands[i][0].x)
    shapes, image_points, scales = [], [], []
    for i in order:
        p = coordinates(worlds[i]) if i < len(worlds) else coordinates(hands[i], width, height)
        scale = (np.linalg.norm(p[0] - p[9]) + np.linalg.norm(p[5] - p[17])) / 2
        if scale < 1e-6:
            return None
        shapes.append(np.linalg.norm(p[PAIR_A] - p[PAIR_B], axis=1) / scale)
        q = coordinates(hands[i], width, height)[:, :2]
        image_points.append(q[list(ANCHORS)])
        scales.append((np.linalg.norm(q[0] - q[9]) + np.linalg.norm(q[5] - q[17])) / 2)
    cross = []
    if len(hands) == 2:
        scale = max(1e-6, float(np.mean(scales)))
        cross = (np.linalg.norm(image_points[0][:, None] - image_points[1][None, :], axis=2) / scale).ravel()
    return np.concatenate([np.asarray(shapes).ravel(), np.asarray(cross).ravel()])


def feature_distance(a, b, count):
    shape_size = count * len(PAIR_A)
    if len(a) != len(b) or len(a) != shape_size + (25 if count == 2 else 0):
        return float("inf")

    def distance(other):
        diff = np.abs(a[:shape_size] - other[:shape_size]).reshape(count, -1)
        shape = float(np.average(diff, weights=np.tile(WEIGHTS, (count, 1))))
        if count == 1:
            return shape
        cross = float(np.mean(np.abs(a[shape_size:] - other[shape_size:])))
        return .72 * shape + .28 * cross

    best = distance(b)
    if count == 2:
        reversed_b = np.concatenate((b[:shape_size].reshape(2, -1)[::-1].ravel(),
                                     b[shape_size:].reshape(5, 5).T.ravel()))
        best = min(best, distance(reversed_b))
    return best


def learn_template(samples):
    """Each sample is (number of hands, feature vector or None)."""
    counts = Counter(n for n, f in samples if n in (1, 2) and f is not None)
    if not counts:
        raise ValueError("No se detectaron manos. Inténtalo con más luz.")
    count, seen = counts.most_common(1)[0]
    if seen < 8 or seen < .70 * len(samples):
        raise ValueError("La detección fue inestable. Mantén las manos visibles y repite.")
    values = np.stack([f for n, f in samples if n == count and f is not None])
    template = np.median(values, axis=0)
    if np.median([feature_distance(v, template, count) for v in values]) > .18:
        raise ValueError("El gesto cambió durante la captura. Mantenlo quieto y repite.")
    return count, template


def config_path():
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "NubeNinja" / "gesture.json"


def pose_sketch(hands, width, height):
    order = sorted(range(len(hands)), key=lambda i: hands[i][0].x)
    points = np.array([coordinates(hands[i], width, height)[:, :2] for i in order])
    low, high = points.min(axis=(0, 1)), points.max(axis=(0, 1))
    scale = max(1.0, float(np.max(high - low)))
    return (points - (low + high) / 2) / scale


def save_config(template, mode, tolerance, sketch=None):
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"version": 1, "mode": mode, "tolerance": tolerance,
            "hands": int(template[0]) if template else 0,
            "features": template[1].tolist() if template else [],
            "sketch": sketch.tolist() if sketch is not None else None}
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data), encoding="utf-8")
    temp.replace(path)


def load_config():
    try:
        data = json.loads(config_path().read_text(encoding="utf-8"))
        n = data.get("hands", 0)
        features = np.array(data.get("features", []), dtype=float)
        valid = (data.get("version") == 1 and n in (1, 2)
                 and features.shape == (n * len(PAIR_A) + (25 if n == 2 else 0),)
                 and np.isfinite(features).all())
        template = (n, features) if valid else None
        mode = "Personalizado" if template and data.get("mode") == "Personalizado" else "Dos dedos"
        tolerance = data.get("tolerance", "Normal")
        sketch = np.array(data["sketch"], dtype=float) if data.get("sketch") is not None else None
        if sketch is not None and (sketch.shape != (n, 21, 2) or not np.isfinite(sketch).all()):
            sketch = None
        return template, mode, tolerance if tolerance in THRESHOLDS else "Normal", sketch
    except (OSError, ValueError, TypeError):
        return None, "Dos dedos", "Normal", None


class GestureLatch:
    """Allow brief tracking gaps and require a release before the next trigger."""
    def __init__(self):
        self.strength = 0.0
        self.armed = True
        self.release_time = 0.0
        self.last = None

    def reset(self):
        self.__init__()

    def update(self, match, now):
        dt = min(.15, max(0, now - self.last)) if self.last is not None else 0
        self.last = now
        self.strength = min(1.0, max(0.0, self.strength + (dt / .65 if match else -dt / .32)))
        if not self.armed:
            self.release_time = self.release_time + dt if not match else 0
            if self.release_time >= .4:
                self.armed = True
                self.strength = 0
                self.release_time = 0
            return False
        if self.strength >= .98:
            self.armed = False
            return True
        return False


def draw_hands(frame, hands):
    out = frame.copy()
    h, w = out.shape[:2]
    colors = ((170, 170, 170), (110, 225, 160), (110, 225, 160), (70, 165, 255), (70, 165, 255))
    for hand in hands:
        pts = [(round(p.x * w), round(p.y * h)) for p in hand]
        for chain, color in zip(CHAINS, colors):
            for a, b in zip(chain, chain[1:]):
                cv2.line(out, pts[a], pts[b], color, 2, cv2.LINE_AA)
            for i in chain[1:]:
                cv2.circle(out, pts[i], 3, color, -1, cv2.LINE_AA)
    return out
