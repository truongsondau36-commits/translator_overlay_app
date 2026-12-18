"""
Pipeline xử lý chạy trên 1 thread nền riêng (không đụng tới Tkinter trực
tiếp -> không có vấn đề thread-safety với GUI). Kết quả được đẩy qua
`queue.Queue`, luồng GUI chính sẽ `after()` định kỳ để lấy ra và vẽ overlay.

Tối ưu hiệu năng áp dụng ở đây:
  1) Bỏ qua OCR + dịch hoàn toàn khi khung hình không đổi (frame_signature).
  2) Dịch song song (ThreadPoolExecutor) các đoạn chữ CHƯA có trong cache,
     để không bị chặn tuần tự bởi độ trễ mạng của từng request dịch.
  3) Chỉ chụp đúng vùng cửa sổ mục tiêu, không chụp toàn màn hình.
"""

import threading
import queue
import time
from concurrent.futures import ThreadPoolExecutor

from . import window_utils
from .capture import ScreenCapture, frame_signature


def _sample_bg_color(img, box):
    """Lấy màu nền gần đúng ngay phía trên vùng chữ (thường là nền thật,
    không dính chữ) để khi vẽ đè lên, hộp nền hoà hợp với xung quanh hơn
    là một màu đen cứng nhắc."""
    h, w = img.shape[0], img.shape[1]
    y0 = max(0, box.top - 3)
    y1 = max(0, box.top - 1)
    x0 = max(0, box.left)
    x1 = min(w, box.left + box.width)

    if y1 <= y0 or x1 <= x0:
        y0, y1 = box.top, min(h, box.top + box.height)
        x0, x1 = box.left, min(w, box.left + box.width)

    patch = img[y0:y1, x0:x1, :3]  # BGR
    if patch.size == 0:
        return (30, 30, 30)
    mean_bgr = patch.reshape(-1, 3).mean(axis=0)
    b, g, r = mean_bgr
    return (int(r), int(g), int(b))


def _contrast_fg(rgb):
    r, g, b = rgb
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return "#000000" if luminance > 150 else "#ffffff"


class TranslationPipeline:
    def __init__(self, settings, ocr, translator, result_queue: "queue.Queue"):
        self.settings = settings
        self.ocr = ocr
        self.translator = translator
        self.result_queue = result_queue

        self._capture = ScreenCapture()
        self._executor = ThreadPoolExecutor(max_workers=4)
        self._hwnd = None
        self._running = False
        self._thread = None
        self._last_sig = None

    def set_target(self, hwnd):
        self._hwnd = hwnd
        self._last_sig = None  # buộc quét lại ngay lần kế tiếp

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)
        self._capture.close()
        self._executor.shutdown(wait=False)

    def _loop(self):
        while self._running:
            interval = self.settings["scan_interval_ms"] / 1000.0
            t0 = time.time()

            if self._hwnd is None or window_utils.is_window_minimized(self._hwnd):
                time.sleep(interval)
                continue

            rect = window_utils.get_window_rect(self._hwnd)
            if rect is None:
                self.result_queue.put({"type": "target_lost"})
                time.sleep(interval)
                continue

            img = self._capture.grab(rect)
            if img is None:
                time.sleep(interval)
                continue

            sig = frame_signature(img)
            if sig == self._last_sig:
                # Màn hình chưa đổi gì đáng kể -> bỏ qua OCR/dịch (tiết kiệm CPU/mạng)
                self._sleep_remaining(t0, interval)
                continue
            self._last_sig = sig

            boxes = self.ocr.recognize(img, min_conf=self.settings["min_ocr_confidence"])
            translated_boxes = self._translate_boxes(img, boxes)

            self.result_queue.put({
                "type": "boxes",
                "rect": rect,
                "boxes": translated_boxes,
            })

            self._sleep_remaining(t0, interval)

    def _translate_boxes(self, img, boxes):
        src = self.settings["source_lang"]
        tgt = self.settings["target_lang"]

        translations = [None] * len(boxes)
        pending = {}

        for i, b in enumerate(boxes):
            cached = self.translator.cache.get(src, tgt, b.text)
            if cached is not None:
                translations[i] = cached
            else:
                pending[i] = self._executor.submit(self.translator.translate, src, tgt, b.text)

        for i, fut in pending.items():
            try:
                translations[i] = fut.result(timeout=5)
            except Exception:
                translations[i] = boxes[i].text  # timeout/lỗi -> tạm hiện văn bản gốc

        result = []
        for b, translated in zip(boxes, translations):
            if not translated:
                continue
            bg = _sample_bg_color(img, b)
            fg = _contrast_fg(bg)
            result.append({
                "key": f"{b.left}:{b.top}:{b.width}:{b.height}",
                "left": b.left, "top": b.top,
                "width": b.width, "height": b.height,
                "text": translated,
                "bg_color": "#%02x%02x%02x" % bg,
                "fg_color": fg,
            })
        return result

    @staticmethod
    def _sleep_remaining(t0, interval):
        elapsed = time.time() - t0
        remaining = interval - elapsed
        if remaining > 0:
            time.sleep(remaining)
