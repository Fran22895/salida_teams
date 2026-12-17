"""Camera, MediaPipe inference, background calibration and effect state."""
from __future__ import annotations

import logging
import math
import queue
import sys
import threading
import time
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision

from calibration import BackgroundCapture
from effects import draw_crows, draw_log, draw_smoke
from gestures import (GestureLatch, THRESHOLDS, draw_hands, feature_distance, finger_flags,
                      learn_template, load_config, pose_features, pose_sketch, save_config,
                      two_finger_sign)

LOG = logging.getLogger("nube")


def asset(name):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return str(base / "models" / name)


def person_box(mask):
    h, w = mask.shape
    binary = (mask > .48).astype(np.uint8)
    count, _, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
    if count > 1:
        i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        x, y, bw, bh, area = stats[i]
        if area > w * h * .008:
            return (int(x), int(y), int(bw), int(bh))
    return (int(w * .25), int(h * .13), int(w * .5), int(h * .82))


class CameraEngine(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True, name="camera-engine")
        self.commands = queue.Queue()
        self.lock = threading.Lock()
        self.closed = threading.Event()
        self.frame = None
        self.preview_frame = None
        self.state = {"status": "Iniciando cámara y modelos…", "ready": False,
                      "calibrated": False, "hidden": False, "fps": 0, "sign": False,
                      "hand_count": 0, "strength": 0, "detail": "", "teaching": False,
                      "calibrating": False, "calibration_failed": False}
        self.camera_index = 0
        self.mode = "Cuervos"
        self.gestures = True
        self.background = None
        self.amount = 0.0
        self.hidden = False
        self.transition_at = 0.0
        self.box = None
        self.calibration = None
        self.calibration_failed = False
        self.template, self.gesture_mode, self.tolerance, self.sketch = load_config()
        self.teach_started = None
        self.teach_samples = []
        self.latch = GestureLatch()
        self.last_trigger = -100.0
        self.notice = ""
        self.notice_until = 0.0
        self.cap = None
        self.segmenter = None
        self.hands = None
        self.last_timestamp = 0

    def send(self, command, value=None):
        self.commands.put((command, value))

    def snapshot(self):
        with self.lock:
            return self.frame, self.state.copy()

    def preview_snapshot(self):
        with self.lock:
            return self.frame, self.preview_frame, self.state.copy()

    def publish(self, frame=None, preview=None, **state):
        with self.lock:
            if frame is not None:
                self.frame = frame
                self.preview_frame = preview if preview is not None else frame
            self.state.update(state)

    def persist_gesture(self):
        try:
            save_config(self.template, self.gesture_mode, self.tolerance, self.sketch)
        except OSError:
            LOG.exception("No se pudo guardar el gesto")
            self.message("No se pudo guardar el gesto en el equipo.", 5)

    def message(self, message, seconds=3):
        self.notice, self.notice_until = message, time.monotonic() + seconds

    def open_camera(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        self.background = None
        self.hidden = False
        self.amount = 0
        self.calibration = None
        self.calibration_failed = False
        self.teach_started = None
        self.teach_samples.clear()
        self.box = None
        self.latch.reset()
        self.publish(ready=False, calibrated=False, hidden=False, status="Abriendo cámara…")
        backends = (cv2.CAP_DSHOW, cv2.CAP_MSMF) if sys.platform == "win32" else (cv2.CAP_ANY,)
        for backend in backends:
            cap = cv2.VideoCapture(self.camera_index, backend)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                cap.set(cv2.CAP_PROP_FPS, 30)
                ok, frame = cap.read()
                if ok and frame is not None:
                    self.cap = cap
                    return
            cap.release()
        self.publish(status="No se pudo abrir la cámara. Revisa los permisos o elige otro índice.")

    def toggle(self):
        if self.background is None:
            self.message("Primero calibra el fondo vacío.")
            return
        if self.calibration is not None:
            return
        self.hidden = not self.hidden
        self.transition_at = time.monotonic()
        self.last_trigger = self.transition_at
        self.notice_until = 0

    def process_commands(self):
        while True:
            try:
                command, value = self.commands.get_nowait()
            except queue.Empty:
                return
            if command == "stop":
                self.closed.set()
            elif command == "camera":
                self.camera_index = int(value)
                self.open_camera()
            elif command == "retry":
                self.open_camera()
            elif command in ("calibrate", "calibrate_force") and self.cap is not None:
                if self.calibration is not None and command == "calibrate":
                    self.calibration = None
                    self.message("Calibración cancelada.")
                    continue
                self.hidden = False
                self.amount = 0
                self.background = None
                self.calibration = BackgroundCapture(force=command == "calibrate_force")
                self.calibration_failed = False
                self.teach_started = None
                self.latch.reset()
                self.notice_until = 0
            elif command == "toggle" and self.cap is not None:
                self.toggle()
            elif command == "mode":
                self.mode = value
            elif command == "gestures":
                self.gestures = bool(value)
                self.latch.reset()
            elif command == "gesture_mode" and value in ("Dos dedos", "Personalizado"):
                if value == "Dos dedos" or self.template is not None:
                    self.gesture_mode = value
                    self.latch.reset()
                    self.persist_gesture()
            elif command == "tolerance" and value in THRESHOLDS:
                self.tolerance = value
                self.latch.reset()
                self.persist_gesture()
            elif command == "teach" and self.cap is not None and self.calibration is None:
                if self.teach_started is not None:
                    self.teach_started = None
                    self.teach_samples.clear()
                    self.message("Captura de gesto cancelada.")
                else:
                    self.teach_started = time.monotonic()
                    self.teach_samples.clear()
                    self.hidden = False
                    self.transition_at = time.monotonic()
                self.latch.reset()

    def init_models(self):
        self.segmenter = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
            base_options=BaseOptions(model_asset_path=asset("selfie_segmenter.tflite")),
            running_mode=vision.RunningMode.VIDEO, output_confidence_masks=True))
        self.hands = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=asset("hand_landmarker.task")),
            running_mode=vision.RunningMode.VIDEO, num_hands=2,
            min_hand_detection_confidence=.45, min_hand_presence_confidence=.45,
            min_tracking_confidence=.45))

    def update_hands(self, image, w, h, now):
        result = self.hands.detect_for_video(image, self.last_timestamp)
        hands = result.hand_landmarks
        worlds = getattr(result, "hand_world_landmarks", [])
        count = len(hands)
        match = False
        detail = f"Manos detectadas: {count}"
        if self.teach_started is not None:
            elapsed = now - self.teach_started
            if 3 <= elapsed < 5:
                features = pose_features(hands, worlds, w, h)
                sketch = pose_sketch(hands, w, h) if features is not None else None
                self.teach_samples.append((count, features, sketch))
            if elapsed >= 5:
                try:
                    number, template = learn_template([(n, f) for n, f, _ in self.teach_samples])
                    sketches = [s for n, f, s in self.teach_samples if n == number and s is not None]
                    self.sketch = np.median(np.stack(sketches), axis=0) if sketches else None
                    self.template = (number, template)
                    self.gesture_mode = "Personalizado"
                    self.gestures = True
                    self.message("Gesto aprendido y activado.", 4)
                    self.persist_gesture()
                except ValueError as exc:
                    self.message(str(exc), 6)
                self.teach_started = None
                self.teach_samples.clear()
                self.latch.reset()
        elif self.gesture_mode == "Personalizado" and self.template is not None:
            expected, template = self.template
            features = pose_features(hands, worlds, w, h)
            if count == expected and features is not None:
                distance = feature_distance(features, template, expected)
                match = distance <= THRESHOLDS[self.tolerance]
                detail += " · Coincide" if match else " · Ajusta la postura"
            else:
                detail += f" · Se esperan {expected}"
        elif hands:
            flags = [finger_flags(hand, w, h, worlds[i] if i < len(worlds) else None, self.tolerance)
                     for i, hand in enumerate(hands)]
            best = max(flags, key=sum)
            match = all(best)
            labels = ("índice", "medio", "anular recogido", "meñique recogido")
            detail += " · " + " · ".join(f"{label} {'✓' if ok else '—'}" for label, ok in zip(labels, best))
        if self.gestures and self.calibration is None and self.teach_started is None:
            if self.latch.update(match, now) and now - self.last_trigger > 1.2:
                self.toggle()
        else:
            self.latch.reset()
        return hands, match, count, detail

    def run(self):
        try:
            self.init_models()
            self.open_camera()
            previous = time.monotonic()
            fps = 0.0
            failures = 0
            while not self.closed.is_set():
                self.process_commands()
                if self.closed.is_set():
                    break
                if self.cap is None:
                    self.closed.wait(.1)
                    continue
                ok, frame = self.cap.read()
                if not ok or frame is None:
                    failures += 1
                    if failures >= 15:
                        self.cap.release()
                        self.cap = None
                        self.publish(ready=False, status="La cámara dejó de responder. Pulsa Reintentar.")
                    self.closed.wait(.03)
                    continue
                failures = 0
                now = time.monotonic()
                fps = .9 * fps + .1 / max(.001, now - previous)
                previous = now
                h, w = frame.shape[:2]
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                self.last_timestamp = max(self.last_timestamp + 1, int(now * 1000))
                timestamp = self.last_timestamp
                mask = None
                if self.calibration is not None or self.hidden or self.amount > 0:
                    masks = self.segmenter.segment_for_video(image, timestamp).confidence_masks
                    if masks:
                        mask = np.squeeze(masks[1 if len(masks) > 1 else 0].numpy_view()).copy()
                hands, sign, hand_count, detail = self.update_hands(image, w, h, now)
                if self.calibration is not None:
                    done, plate = self.calibration.update(frame, mask, now)
                    if done:
                        self.background = plate
                        self.calibration_failed = plate is None
                        self.calibration = None
                        self.message("Fondo guardado. Ya puedes usar el gesto." if plate is not None else
                                     "No se pudo validar el fondo. Repite o usa Captura manual.", 6)
                if self.hidden and self.box is None and mask is not None:
                    self.box = person_box(mask)
                target = 1.0 if self.hidden else 0.0
                step = min(1.0, max(0.0, now - getattr(self, "_last_step", now)) / .52)
                self._last_step = now
                if self.amount < target:
                    self.amount = min(target, self.amount + step)
                elif self.amount > target:
                    self.amount = max(target, self.amount - step)
                output = frame.copy()
                if self.background is not None and self.background.shape == frame.shape and self.amount > 0:
                    if self.amount >= .999:
                        output = self.background.copy()
                    elif mask is not None:
                        soft = cv2.dilate(mask, np.ones((5, 5), np.uint8))
                        soft = cv2.GaussianBlur(soft, (9, 9), 0)
                        alpha = np.clip(soft * self.amount, 0, 1)[..., None]
                        output = (frame * (1 - alpha) + self.background * alpha).astype(np.uint8)
                    if self.mode == "Tronco" and self.box is not None:
                        layer = output.copy()
                        draw_log(layer, self.box)
                        cv2.addWeighted(layer, self.amount, output, 1 - self.amount, 0, dst=output)
                if self.hidden and self.box is not None:
                    elapsed = now - self.transition_at
                    if self.mode == "Cuervos":
                        draw_crows(output, self.box, elapsed)
                    else:
                        draw_smoke(output, self.box, elapsed)
                if not self.hidden and self.amount <= 0:
                    self.box = None
                if self.calibration is not None:
                    if now < self.calibration.collect_at:
                        remaining = max(1, math.ceil(self.calibration.collect_at - now))
                        status = f"Sal del encuadre. La captura empieza en {remaining}…"
                    else:
                        status = "Capturando fondo. Mantente fuera del encuadre…"
                elif self.teach_started is not None:
                    elapsed = now - self.teach_started
                    status = (f"Prepara el gesto. Captura en {max(1, math.ceil(3 - elapsed))}…" if elapsed < 3
                              else "Mantén el gesto quieto. Capturando…")
                elif now < self.notice_until:
                    status = self.notice
                elif self.hidden:
                    status = "Desaparecido. Repite el gesto o pulsa Volver."
                elif self.background is not None:
                    status = "Fondo listo. Mantén el gesto hasta completar el indicador."
                else:
                    status = "Primero calibra el fondo con la cámara fija."
                preview = draw_hands(output, hands) if hands else output
                self.publish(output, preview=preview, ready=True, calibrated=self.background is not None,
                             hidden=self.hidden, fps=round(fps), sign=sign, status=status,
                             hand_count=hand_count, detail=detail, strength=self.latch.strength,
                             teaching=self.teach_started is not None, calibrating=self.calibration is not None,
                             calibration_failed=self.calibration_failed, gesture_mode=self.gesture_mode,
                             tolerance=self.tolerance, gestures_enabled=self.gestures,
                             has_template=self.template is not None, sketch=self.sketch)
        except Exception as exc:
            LOG.exception("Error del motor de cámara")
            self.publish(ready=False, status=f"Error del motor: {exc}. Consulta el registro.")
        finally:
            if self.cap is not None:
                self.cap.release()
            for model in (self.hands, self.segmenter):
                if model is not None:
                    model.close()
