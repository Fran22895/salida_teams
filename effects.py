"""Small, deterministic OpenCV effects. All coordinates are in camera pixels."""
import math
import random

import cv2
import numpy as np


def _polygon(image, points, color):
    cv2.fillPoly(image, [np.asarray(points, dtype=np.int32)], color, cv2.LINE_AA)


def draw_crow(image, x, y, size, flap, direction):
    """Draw a flying silhouette with a moving pair of wings."""
    def p(a, b):
        return (round(x + direction * a * size), round(y + b * size))

    black = (19, 17, 26)
    edge = (54, 43, 62)
    wing = 0.30 + 0.64 * flap
    _polygon(image, [p(-.35, .02), p(-1.03, .32), p(-.79, -.03),
                     p(-1.01, -.16), p(-.35, -.15)], black)
    _polygon(image, [p(-.30, -.03), p(-.65, -wing * .56), p(-.95, -wing),
                     p(-.53, -wing * .83), p(-.14, -.18), p(.15, -.05)], black)
    _polygon(image, [p(-.12, -.12), p(.03, -wing * .57), p(.42, -wing),
                     p(.38, -wing * .55), p(.23, -.05)], edge)
    cv2.ellipse(image, p(0, 0), (max(2, round(size * .44)), max(2, round(size * .21))),
                0, 0, 360, black, -1, cv2.LINE_AA)
    cv2.circle(image, p(.35, -.10), max(2, round(size * .17)), black, -1, cv2.LINE_AA)
    _polygon(image, [p(.46, -.15), p(.73, -.05), p(.46, -.02)], (40, 35, 44))
    if size > 15:
        cv2.circle(image, p(.39, -.13), max(1, round(size * .035)), (95, 100, 177), -1, cv2.LINE_AA)


def draw_crows(image, box, elapsed):
    if elapsed < 0 or elapsed > 2.1:
        return
    x, y, w, h = box
    rng = random.Random(8421)
    for i in range(26):
        delay = rng.uniform(0, .35)
        t = elapsed - delay
        sx, sy = x + rng.uniform(.12, .88) * w, y + rng.uniform(.08, .85) * h
        direction = rng.choice((-1, 1))
        speed = rng.uniform(.55, 1.15) * max(w, h)
        size = rng.uniform(.035, .085) * max(w, h)
        phase = rng.uniform(0, 6.28)
        if t < 0:
            continue
        px = sx + direction * speed * t
        py = sy - speed * .42 * t + math.sin(phase + 7 * t) * h * .045
        draw_crow(image, px, py, size, math.sin(phase + 18 * t), direction)


def draw_log(image, box):
    x, y, w, h = box
    ih, iw = image.shape[:2]
    # Paint the trunk separately, then turn its cut end upwards.
    length = max(16, min(int(ih * .82), int(h * .76)))
    height = max(6, min(int(w * .48), int(length / 3.4)))
    pad = height // 3 + 8
    tile = np.zeros((height + 2 * pad, length + 2 * pad, 3), dtype=np.uint8)
    _paint_log(tile, pad, pad, length, height)
    tile = cv2.rotate(tile, cv2.ROTATE_90_COUNTERCLOCKWISE)
    th, tw = tile.shape[:2]
    cx = int(x + w * .5)
    cy = int(y + h * .54)
    x0 = max(0, min(iw - tw, cx - tw // 2))
    y0 = max(0, min(ih - th, cy - th // 2))
    x1, y1 = min(iw, x0 + tw), min(ih, y0 + th)
    crop = tile[:y1 - y0, :x1 - x0]
    region = image[y0:y1, x0:x1]
    mask = np.any(crop != 0, axis=2)
    region[mask] = crop[mask]


def _paint_log(image, left, top, width, height):
    right, bottom = left + width, top + height
    cx, cy = (left + right) // 2, (top + bottom) // 2
    end = max(7, height // 3)
    _polygon(image, [(left, top), (right, top + 2), (right, bottom), (left, bottom - 2)], (65, 92, 130))
    rng = random.Random(34)
    for _ in range(19):
        yy = rng.randint(top + 2, max(top + 2, bottom - 2))
        a = rng.randint(left, max(left, right - width // 3))
        b = min(right, a + rng.randint(width // 8, max(width // 8, width // 2)))
        cv2.line(image, (a, yy), (b, yy + rng.randint(-2, 2)),
                 rng.choice(((44, 66, 94), (84, 112, 149), (53, 78, 111))), 1, cv2.LINE_AA)
    cv2.ellipse(image, (right, cy), (end, height // 2), 0, 0, 360, (42, 69, 98), -1, cv2.LINE_AA)
    cv2.ellipse(image, (right, cy), (max(3, end - 2), max(3, height // 2 - 3)),
                0, 0, 360, (108, 166, 207), -1, cv2.LINE_AA)
    for scale in (.72, .46, .22):
        cv2.ellipse(image, (right, cy), (max(1, int(end * scale)), max(1, int(height * .47 * scale))),
                    0, 0, 360, (65, 113, 156), 1, cv2.LINE_AA)
    _polygon(image, [(cx - width // 5, top + 3), (cx - width // 4, top - height // 3),
                     (cx - width // 7, top - height // 4), (cx - width // 10, top + 3)], (55, 80, 115))


def draw_smoke(image, box, elapsed):
    if not 0 <= elapsed <= 1.15:
        return
    x, y, w, h = box
    rng = random.Random(52)
    layer = image.copy()
    for _ in range(22):
        angle = rng.uniform(0, 2 * math.pi)
        distance = rng.uniform(.15, .55) * elapsed
        px = int(x + w * (.5 + math.cos(angle) * distance))
        py = int(y + h * (.55 + math.sin(angle) * distance * .65) - elapsed * h * .12)
        radius = max(1, int(rng.uniform(.06, .16) * w * (1 - elapsed / 1.2)))
        cv2.circle(layer, (px, py), radius, (225, 228, 230), -1, cv2.LINE_AA)
        cv2.circle(layer, (px - radius // 3, py - radius // 3), max(1, radius // 2),
                   (244, 245, 246), -1, cv2.LINE_AA)
    opacity = max(0, 1 - elapsed / 1.15) * .85
    cv2.addWeighted(layer, opacity, image, 1 - opacity, 0, dst=image)
