"""Collect a clean background plate over several frames."""
import time

import numpy as np


class BackgroundCapture:
    WAIT = 5.0
    COLLECT = 2.0

    def __init__(self, force=False, now=None):
        now = time.monotonic() if now is None else now
        self.collect_at = now + self.WAIT
        self.finish_at = self.collect_at + self.COLLECT
        self.force = force
        self.frames = []
        self.last_sample = -float("inf")

    def update(self, frame, mask, now):
        if self.collect_at <= now <= self.finish_at and now - self.last_sample >= .10:
            score = float(np.mean(mask > .55)) if mask is not None else float("inf")
            self.frames.append((score, frame.copy()))
            self.last_sample = now
        if now < self.finish_at:
            return False, None
        usable = self.frames if self.force else [item for item in self.frames if item[0] <= .065]
        if len(usable) < 5:
            return True, None
        # Prefer recent clear frames. The median reduces camera noise.
        return True, np.median(np.stack([frame for _, frame in usable[-12:]]), axis=0).astype(np.uint8)
