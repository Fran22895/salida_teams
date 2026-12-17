"""Nube Ninja — local Windows webcam effects preview."""
import logging
import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import cv2
from PIL import Image, ImageTk

os.environ.setdefault("MPLBACKEND", "Agg")
from engine import CameraEngine
from guide import gesture_card


def resource(name):
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / name


def configure_logging():
    folder = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "NubeNinja"
    folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=folder / "nube-ninja.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")


class Preview(tk.Canvas):
    def __init__(self, parent, mirror=False, **kwargs):
        super().__init__(parent, background="#0b1018", highlightthickness=0, **kwargs)
        self.mirror = mirror
        self.source = None
        self.photo = None
        self.guide_photo = None
        self.guide_key = None
        self.guide_mode = "Dos dedos"
        self.guide_sketch = None
        self.show_guide = mirror
        self.item = self.create_image(0, 0, anchor="center")
        self.guide_item = self.create_image(0, 0, anchor="ne", state="hidden")
        self.placeholder = self.create_text(0, 0, fill="#93a4b7", text="Esperando cámara…",
                                            font=("Segoe UI", 13))
        self.bind("<Configure>", lambda _: self.redraw())

    def update_frame(self, frame):
        self.source = frame
        self.redraw()

    def set_guide(self, mode, sketch, visible):
        self.guide_mode, self.guide_sketch, self.show_guide = mode, sketch, visible

    def redraw(self):
        w, h = self.winfo_width(), self.winfo_height()
        self.coords(self.item, w / 2, h / 2)
        self.coords(self.placeholder, w / 2, h / 2)
        if self.source is None or w < 2 or h < 2:
            return
        frame = cv2.flip(self.source, 1) if self.mirror else self.source
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        ih, iw = rgb.shape[:2]
        scale = min(w / iw, h / ih)
        image = Image.fromarray(rgb).resize((max(1, round(iw * scale)), max(1, round(ih * scale))),
                                             Image.Resampling.BILINEAR)
        self.photo = ImageTk.PhotoImage(image)
        self.itemconfigure(self.item, image=self.photo)
        self.itemconfigure(self.placeholder, text="")
        if self.show_guide and w >= 220 and h >= 170:
            card_width = max(90, min(150, round(iw * scale * .24), round(ih * scale * .35)))
            key = (self.guide_mode, id(self.guide_sketch), card_width)
            if key != self.guide_key:
                card = gesture_card(self.guide_mode, self.guide_sketch)
                card = card.resize((card_width, round(card_width * 168 / 180)), Image.Resampling.LANCZOS)
                self.guide_photo = ImageTk.PhotoImage(card)
                self.itemconfigure(self.guide_item, image=self.guide_photo)
                self.guide_key = key
            self.coords(self.guide_item, (w + iw * scale) / 2 - 8, (h - ih * scale) / 2 + 8)
            self.itemconfigure(self.guide_item, state="normal")
        else:
            self.itemconfigure(self.guide_item, state="hidden")


class App:
    BG = "#141c27"
    PANEL = "#202c3b"
    TEXT = "#edf3fa"
    MUTED = "#a9b8cb"
    ACCENT = "#64dfc5"

    def __init__(self, root):
        self.root = root
        self.root.title("Nube Ninja · Cámara")
        self.root.geometry("780x850")
        self.root.minsize(630, 720)
        self.root.configure(bg=self.BG)
        try:
            self.root.iconbitmap(str(resource("icon.ico")))
        except tk.TclError:
            pass
        self.engine = CameraEngine()
        self.last_frame = None
        self.last_preview = None
        self.output = None
        self.output_preview = None
        self.closing = False
        self.setup_styles()
        self.build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.report_callback_exception = self.report_error
        self.root.bind("<space>", lambda _: self.send("toggle"))
        self.root.bind("b", lambda _: self.send("calibrate"))
        self.engine.start()
        self.poll()

    def setup_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background=self.BG)
        style.configure("Panel.TFrame", background=self.PANEL)
        style.configure("TLabel", background=self.BG, foreground=self.TEXT, font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=self.BG, foreground=self.MUTED)
        style.configure("Title.TLabel", font=("Segoe UI Semibold", 24), foreground=self.TEXT)
        style.configure("Accent.TLabel", foreground=self.ACCENT, font=("Segoe UI Semibold", 10))
        style.configure("TButton", background="#2c3b4e", foreground=self.TEXT, padding=(12, 8),
                        font=("Segoe UI Semibold", 10), borderwidth=0)
        style.map("TButton", background=[("active", "#40546a"), ("disabled", "#263341")],
                  foreground=[("disabled", "#738297")])
        style.configure("Accent.TButton", background=self.ACCENT, foreground="#10231f")
        style.map("Accent.TButton", background=[("active", "#94efdd"), ("disabled", "#39534f")],
                  foreground=[("disabled", "#8eaaa5")])
        style.configure("TCombobox", fieldbackground="#283648", background="#283648", foreground=self.TEXT,
                        arrowcolor=self.TEXT, padding=5)
        style.map("TCombobox", fieldbackground=[("readonly", "#283648")], foreground=[("readonly", self.TEXT)])
        style.configure("TCheckbutton", background=self.BG, foreground=self.TEXT, font=("Segoe UI", 10))
        style.map("TCheckbutton", background=[("active", self.BG)], foreground=[("active", self.TEXT)])

    def build_ui(self):
        outer = ttk.Frame(self.root, padding=(20, 15, 20, 14))
        outer.pack(fill="both", expand=True)
        heading = ttk.Frame(outer)
        heading.pack(fill="x")
        ttk.Label(heading, text="Nube Ninja", style="Title.TLabel").pack(side="left")
        self.fps = ttk.Label(heading, text="CÁMARA LOCAL", style="Accent.TLabel")
        self.fps.pack(side="right", anchor="e")
        ttk.Label(outer, text="Efectos de desaparición para tu webcam", style="Muted.TLabel").pack(
            anchor="w", pady=(0, 12))
        self.preview = Preview(outer, mirror=True, height=380)
        self.preview.pack(fill="both", expand=True)
        self.status = ttk.Label(outer, text="Iniciando…", style="Accent.TLabel", wraplength=680)
        self.status.pack(anchor="w", fill="x", pady=(10, 4))
        ttk.Label(outer, text="Calibra el fondo con la cámara fija y sal del plano hasta que termine.",
                  style="Muted.TLabel", wraplength=680).pack(anchor="w", pady=(0, 10))
        row = ttk.Frame(outer)
        row.pack(fill="x", pady=(0, 7))
        self.calibrate = ttk.Button(row, text="Calibrar fondo", command=lambda: self.send("calibrate"))
        self.calibrate.pack(side="left", padx=(0, 8))
        self.toggle = ttk.Button(row, text="Desaparecer", style="Accent.TButton", command=lambda: self.send("toggle"))
        self.toggle.pack(side="left", padx=(0, 8))
        self.force_capture = ttk.Button(row, text="Captura manual", command=lambda: self.send("calibrate_force"))
        self.mode = tk.StringVar(value="Cuervos")
        ttk.Combobox(row, textvariable=self.mode, values=("Cuervos", "Tronco"), width=10,
                     state="readonly").pack(side="right")
        self.mode.trace_add("write", lambda *_: self.engine.send("mode", self.mode.get()))
        row2 = ttk.Frame(outer)
        row2.pack(fill="x", pady=(0, 7))
        self.gestures = tk.BooleanVar(value=True)
        ttk.Checkbutton(row2, text="Activar gesto", variable=self.gestures,
                        command=lambda: self.engine.send("gestures", self.gestures.get())).pack(side="left")
        self.show_points = tk.BooleanVar(value=True)
        ttk.Checkbutton(row2, text="Ver puntos", variable=self.show_points).pack(side="left", padx=(8, 0))
        self.show_guide = tk.BooleanVar(value=True)
        ttk.Checkbutton(row2, text="Ver guía", variable=self.show_guide).pack(side="left", padx=(8, 0))
        ttk.Button(row2, text="Salida limpia", command=self.open_output).pack(side="right")
        row_gesture = ttk.Frame(outer)
        row_gesture.pack(fill="x", pady=(0, 7))
        ttk.Label(row_gesture, text="Gesto", style="Muted.TLabel").pack(side="left", padx=(0, 7))
        self.gesture_mode = tk.StringVar(value=self.engine.gesture_mode)
        self.gesture_box = ttk.Combobox(row_gesture, textvariable=self.gesture_mode, state="readonly",
                                       values=("Dos dedos",), width=15)
        self.gesture_box.pack(side="left", padx=(0, 8))
        self.gesture_box.bind("<<ComboboxSelected>>", lambda _: self.engine.send("gesture_mode", self.gesture_mode.get()))
        self.teach = ttk.Button(row_gesture, text="Enseñar gesto", command=lambda: self.send("teach"))
        self.teach.pack(side="left", padx=(0, 8))
        self.tolerance = tk.StringVar(value=self.engine.tolerance)
        self.tolerance_box = ttk.Combobox(row_gesture, textvariable=self.tolerance, state="readonly",
                                          values=("Precisa", "Normal", "Flexible"), width=9)
        self.tolerance_box.pack(side="right")
        self.tolerance_box.bind("<<ComboboxSelected>>", lambda _: self.engine.send("tolerance", self.tolerance.get()))
        ttk.Label(row_gesture, text="Tolerancia", style="Muted.TLabel").pack(side="right", padx=(0, 6))
        feedback = ttk.Frame(outer)
        feedback.pack(fill="x", pady=(0, 7))
        self.detail = ttk.Label(feedback, text="Manos: 0", style="Muted.TLabel", wraplength=510)
        self.detail.pack(side="left", fill="x", expand=True)
        self.strength = ttk.Progressbar(feedback, maximum=1, length=100)
        self.strength.pack(side="right")
        row3 = ttk.Frame(outer)
        row3.pack(fill="x")
        ttk.Label(row3, text="Cámara", style="Muted.TLabel").pack(side="left", padx=(0, 7))
        self.camera = tk.StringVar(value="0")
        camera_box = ttk.Combobox(row3, textvariable=self.camera, values=("0", "1", "2", "3"),
                                  state="readonly", width=3)
        camera_box.pack(side="left", padx=(0, 8))
        camera_box.bind("<<ComboboxSelected>>", lambda _: self.engine.send("camera", self.camera.get()))
        ttk.Button(row3, text="Reintentar", command=lambda: self.engine.send("retry")).pack(side="left")
        ttk.Label(row3, text="B: calibrar   ·   Espacio: alternar", style="Muted.TLabel").pack(side="right")

    def send(self, command):
        self.engine.send(command)

    def open_output(self):
        if self.output is not None and self.output.winfo_exists():
            self.output.lift()
            return
        self.output = tk.Toplevel(self.root)
        self.output.title("Nube Ninja - Salida limpia")
        self.output.geometry("640x480")
        self.output_preview = Preview(self.output)
        self.output_preview.pack(fill="both", expand=True)
        if self.last_frame is not None:
            self.output_preview.update_frame(self.last_frame)
        self.output.protocol("WM_DELETE_WINDOW", self.close_output)

    def close_output(self):
        if self.output is not None:
            self.output.destroy()
        self.output = self.output_preview = None

    def poll(self):
        if self.closing:
            return
        frame, preview, state = self.engine.preview_snapshot()
        if frame is not None and frame is not self.last_frame:
            self.last_frame = frame
            self.preview.set_guide(state.get("gesture_mode", self.engine.gesture_mode), state.get("sketch"),
                                   self.show_guide.get())
            shown = preview if self.show_points.get() else frame
            self.preview.update_frame(shown)
            if self.output_preview is not None:
                self.output_preview.update_frame(frame)
        self.status.configure(text=state["status"])
        self.fps.configure(text=(f'{state["fps"]} FPS' + ("  ·  GESTO" if state["sign"] else ""))
                           if state["ready"] else "CÁMARA LOCAL")
        self.calibrate.configure(state="normal" if state["ready"] else "disabled")
        self.calibrate.configure(text="Cancelar" if state["calibrating"] else "Calibrar fondo")
        if state["calibration_failed"] and not state["calibrating"]:
            self.force_capture.pack(side="left", padx=(0, 8))
        else:
            self.force_capture.pack_forget()
        self.toggle.configure(text="Volver" if state["hidden"] else "Desaparecer",
                              state="normal" if state["calibrated"] else "disabled")
        self.teach.configure(text="Cancelar gesto" if state["teaching"] else "Enseñar gesto",
                             state="normal" if state["ready"] and not state["calibrating"] else "disabled")
        self.gesture_box.configure(values=("Dos dedos", "Personalizado") if state.get("has_template") else ("Dos dedos",))
        if state.get("gesture_mode"):
            self.gesture_mode.set(state["gesture_mode"])
        if "gestures_enabled" in state:
            self.gestures.set(state["gestures_enabled"])
        self.detail.configure(text=state.get("detail", "Manos detectadas: 0"))
        self.strength.configure(value=state.get("strength", 0))
        self.root.after(40, self.poll)

    def report_error(self, exc, value, traceback):
        logging.getLogger("nube").error("Error de interfaz", exc_info=(exc, value, traceback))
        self.status.configure(text=f"Error de interfaz: {value}. Consulta el registro.")

    def close(self):
        self.closing = True
        self.engine.send("stop")
        self.root.destroy()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        from self_test import run
        sys.exit(0 if run(sys.argv[2]) else 1)
    else:
        configure_logging()
        root = tk.Tk()
        App(root)
        root.mainloop()
