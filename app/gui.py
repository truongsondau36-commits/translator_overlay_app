"""
Bảng điều khiển chính (control panel) của ứng dụng.

- Menu "Chọn ứng dụng": liệt kê các cửa sổ đang mở, click để chọn ứng dụng
  cần dịch (yêu cầu "chọn app để dịch trong menu").
- Combobox cùng chức năng để chọn nhanh hơn, luôn đồng bộ với menu.
- Toàn bộ việc chụp màn hình / OCR / dịch chạy trên thread nền
  (app/engine.py); GUI chỉ poll hàng đợi kết quả mỗi 150ms bằng
  `root.after()` -> luôn mượt, không bao giờ bị đơ dù OCR/dịch chậm.
"""

import queue
import tkinter as tk
from tkinter import ttk, messagebox

from .config import Settings, CACHE_PATH
from . import window_utils
from .ocr_engine import TesseractOcr
from .translator import Translator, TranslationCache
from .overlay import OverlayWindow
from .engine import TranslationPipeline
from .languages import LANGUAGES, label_to_codes, code_to_label


class MainApp:
    POLL_MS = 150

    def __init__(self):
        self.settings = Settings()

        self.root = tk.Tk()
        self.root.title("Screen Translator Overlay")
        self.root.geometry("480x440")
        self.root.resizable(False, False)

        self.result_queue = queue.Queue()
        self.cache = TranslationCache(CACHE_PATH)
        self.translator = Translator(self.cache)
        self.ocr = None
        self.pipeline = None
        self.overlay = None
        self.windows_list = []

        self._build_menu()
        self._build_ui()
        self._refresh_windows()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(self.POLL_MS, self._poll_queue)

    # ---------------------------------------------------------------- menu
    def _build_menu(self):
        menubar = tk.Menu(self.root)

        self.app_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Chọn ứng dụng", menu=self.app_menu)

        settings_menu = tk.Menu(menubar, tearoff=0)
        settings_menu.add_command(label="Xoá cache dịch", command=self._clear_cache)
        menubar.add_cascade(label="Cài đặt", menu=settings_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Giới thiệu", command=self._show_about)
        menubar.add_cascade(label="Trợ giúp", menu=help_menu)

        self.root.config(menu=menubar)

    def _rebuild_app_menu(self, labels):
        self.app_menu.delete(0, "end")
        self.app_menu.add_command(label="⟳ Làm mới danh sách", command=self._refresh_windows)
        self.app_menu.add_separator()
        if not labels:
            self.app_menu.add_command(label="(không có cửa sổ nào)", state="disabled")
        for idx, label in enumerate(labels):
            self.app_menu.add_command(
                label=label, command=lambda i=idx: self._select_from_menu(i)
            )

    def _select_from_menu(self, idx):
        self.window_combo.current(idx)

    def _show_about(self):
        messagebox.showinfo(
            "Giới thiệu",
            "Screen Translator Overlay\n\n"
            "Dịch văn bản trực tiếp trên màn hình của một ứng dụng/game khác, "
            "hiển thị đè lên đúng vị trí chữ gốc.\n\n"
            "Chọn ứng dụng cần dịch ở menu hoặc danh sách thả xuống, "
            "chọn ngôn ngữ rồi bấm Bắt đầu dịch.",
        )

    # ------------------------------------------------------------ main UI
    def _build_ui(self):
        pad = {"padx": 10, "pady": 6}

        frm_target = ttk.LabelFrame(self.root, text="Chọn ứng dụng cần dịch")
        frm_target.pack(fill="x", **pad)

        self.window_var = tk.StringVar()
        self.window_combo = ttk.Combobox(
            frm_target, textvariable=self.window_var, state="readonly", width=46
        )
        self.window_combo.pack(side="left", padx=6, pady=6, fill="x", expand=True)
        ttk.Button(frm_target, text="Làm mới", command=self._refresh_windows).pack(
            side="left", padx=6
        )

        frm_lang = ttk.LabelFrame(self.root, text="Ngôn ngữ")
        frm_lang.pack(fill="x", **pad)

        ttk.Label(frm_lang, text="Nguồn:").grid(row=0, column=0, padx=6, pady=4, sticky="w")
        self.src_var = tk.StringVar(value=code_to_label(self.settings["source_lang"]))
        ttk.Combobox(
            frm_lang, textvariable=self.src_var, state="readonly",
            values=[l[0] for l in LANGUAGES], width=20,
        ).grid(row=0, column=1, padx=6, pady=4)

        ttk.Label(frm_lang, text="Đích:").grid(row=0, column=2, padx=6, pady=4, sticky="w")
        self.tgt_var = tk.StringVar(value=code_to_label(self.settings["target_lang"]))
        ttk.Combobox(
            frm_lang, textvariable=self.tgt_var, state="readonly",
            values=[l[0] for l in LANGUAGES], width=20,
        ).grid(row=0, column=3, padx=6, pady=4)

        frm_perf = ttk.LabelFrame(self.root, text="Hiệu năng")
        frm_perf.pack(fill="x", **pad)

        ttk.Label(frm_perf, text="Tần suất quét (ms):").grid(row=0, column=0, padx=6, pady=4, sticky="w")
        self.interval_var = tk.IntVar(value=self.settings["scan_interval_ms"])
        ttk.Spinbox(
            frm_perf, from_=200, to=3000, increment=100,
            textvariable=self.interval_var, width=8,
        ).grid(row=0, column=1, padx=6, pady=4)
        ttk.Label(
            frm_perf, text="(lớn hơn = mượt/ít giật hơn, phản hồi chậm hơn)"
        ).grid(row=1, column=0, columnspan=4, padx=6, sticky="w")

        frm_actions = ttk.Frame(self.root)
        frm_actions.pack(fill="x", **pad)

        self.start_btn = ttk.Button(frm_actions, text="▶ Bắt đầu dịch", command=self.start)
        self.start_btn.pack(side="left", padx=6)
        self.stop_btn = ttk.Button(frm_actions, text="■ Dừng", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=6)
        ttk.Button(frm_actions, text="Xoá cache dịch", command=self._clear_cache).pack(
            side="left", padx=6
        )

        self.status_var = tk.StringVar(value="Sẵn sàng.")
        ttk.Label(self.root, textvariable=self.status_var, anchor="w", wraplength=450).pack(
            fill="x", padx=10, pady=(4, 10)
        )

    # --------------------------------------------------------- windows list
    def _refresh_windows(self):
        self.windows_list = window_utils.list_visible_windows()
        values = [f"{w.process_name} — {w.title}" for w in self.windows_list]
        self.window_combo["values"] = values
        if values:
            self.window_combo.current(0)
        self._rebuild_app_menu(values)
        self.status_var.set(f"Tìm thấy {len(values)} cửa sổ đang mở.")

    def _selected_hwnd(self):
        idx = self.window_combo.current()
        if idx < 0 or idx >= len(self.windows_list):
            return None
        return self.windows_list[idx].hwnd

    # ------------------------------------------------------------ start/stop
    def start(self):
        hwnd = self._selected_hwnd()
        if hwnd is None:
            messagebox.showwarning("Thiếu lựa chọn", "Vui lòng chọn một ứng dụng/cửa sổ để dịch.")
            return

        src_code, src_tess = label_to_codes(self.src_var.get())
        tgt_code, _ = label_to_codes(self.tgt_var.get())

        self.settings["source_lang"] = src_code
        self.settings["target_lang"] = tgt_code
        self.settings["source_lang_ocr"] = src_tess
        self.settings["scan_interval_ms"] = int(self.interval_var.get())
        self.settings.save()

        try:
            if self.ocr is None:
                self.ocr = TesseractOcr(
                    tesseract_cmd=self.settings["tesseract_cmd"] or None,
                    lang=src_tess,
                )
            else:
                self.ocr.lang = src_tess
        except Exception as e:
            messagebox.showerror(
                "Lỗi OCR",
                "Không khởi tạo được Tesseract OCR.\n"
                "Hãy cài Tesseract-OCR (kèm gói ngôn ngữ cần dùng) rồi thử lại.\n\n"
                f"Chi tiết: {e}",
            )
            return

        if self.overlay is None:
            self.overlay = OverlayWindow(
                self.root,
                font_family=self.settings["font_family"],
                opacity=self.settings["overlay_opacity"],
                empty_frames_before_clear=self.settings["empty_frames_before_clear"],
            )

        if self.pipeline is None:
            self.pipeline = TranslationPipeline(
                self.settings, self.ocr, self.translator, self.result_queue
            )

        self.pipeline.set_target(hwnd)
        self.pipeline.start()

        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.status_var.set("Đang dịch realtime...")

    def stop(self):
        if self.pipeline:
            self.pipeline.stop()
            self.pipeline = None
        if self.overlay:
            self.overlay.clear()
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.status_var.set("Đã dừng.")

    def _clear_cache(self):
        self.cache.clear()
        self.status_var.set("Đã xoá cache dịch.")

    # ----------------------------------------------------------- queue poll
    def _poll_queue(self):
        try:
            while True:
                msg = self.result_queue.get_nowait()
                self._handle_message(msg)
        except queue.Empty:
            pass
        self.root.after(self.POLL_MS, self._poll_queue)

    def _handle_message(self, msg):
        if msg["type"] == "boxes" and self.overlay:
            left, top, right, bottom = msg["rect"]
            self.overlay.place(left, top, right - left, bottom - top)
            self.overlay.update_boxes(
                msg["boxes"],
                min_font=self.settings["min_font_size"],
                max_font=self.settings["max_font_size"],
            )
            self.status_var.set(
                f"Đang dịch — {len(msg['boxes'])} vùng chữ | cache: {len(self.cache)} mục."
            )
        elif msg["type"] == "target_lost":
            self.status_var.set("Cửa sổ mục tiêu đã đóng hoặc không còn tồn tại.")
            self.stop()

    def on_close(self):
        self.stop()
        if self.overlay:
            self.overlay.destroy()
        self.cache.save()
        self.root.destroy()

    def run(self):
        self.root.mainloop()
