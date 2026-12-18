"""
Cửa sổ overlay trong suốt, luôn nổi trên cùng (always-on-top), click-through
(chuột xuyên qua để không cản thao tác với app bên dưới).

Cơ chế "In-place Overlay":
  - Với mỗi vùng chữ OCR phát hiện được, vẽ một hình chữ nhật với màu nền được
    lấy mẫu gần đúng từ nền thật phía sau chữ (hàm sample_bg_color trong
    engine.py) để "xoá" chữ gốc một cách tự nhiên, sau đó vẽ chữ đã dịch đè
    lên đúng vị trí đó.

Chống nhấp nháy (anti-flicker):
  - Overlay chỉ vẽ lại (xoá + tạo mới) một vùng chữ khi nội dung HOẶC vị trí
    của vùng đó thực sự thay đổi. Nếu không đổi gì, bỏ qua hoàn toàn thao
    tác vẽ -> không có hiện tượng chớp/giật khi overlay refresh liên tục.

Chống mất chữ khi chuyển cảnh (anti text-loss):
  - Một vùng chữ không bị xoá ngay khi khung hình hiện tại không phát hiện
    thấy nó nữa. Nó chỉ bị xoá sau khi "vắng mặt" liên tục N khung
    (xem `empty_frames_before_clear` trong settings) -> những khung hình
    chuyển cảnh/hiệu ứng chớp nhoáng không làm chữ dịch biến mất rồi hiện
    lại liên tục.
"""

import sys
import tkinter as tk
import tkinter.font as tkfont

IS_WINDOWS = sys.platform.startswith("win")

if IS_WINDOWS:
    import ctypes

    GWL_EXSTYLE = -20
    WS_EX_LAYERED = 0x00080000
    WS_EX_TRANSPARENT = 0x00000020
    WS_EX_TOOLWINDOW = 0x00000080


def make_click_through(hwnd):
    """Đặt cờ cửa sổ để chuột xuyên qua overlay, không chặn thao tác của
    người dùng với ứng dụng bên dưới."""
    if not IS_WINDOWS:
        return
    try:
        user32 = ctypes.windll.user32
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        style |= WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
    except Exception:
        pass


class OverlayWindow:
    # Màu "ma thuật": mọi pixel có màu này sẽ trong suốt hoàn toàn (Windows).
    TRANSPARENT_COLOR = "#FE00FE"

    def __init__(self, root, font_family="Segoe UI", opacity=0.92,
                 empty_frames_before_clear=3):
        self.empty_frames_before_clear = empty_frames_before_clear

        self.top = tk.Toplevel(root)
        self.top.overrideredirect(True)      # bỏ viền/thanh tiêu đề
        self.top.attributes("-topmost", True)
        try:
            self.top.attributes("-alpha", opacity)
        except tk.TclError:
            pass
        try:
            self.top.attributes("-transparentcolor", self.TRANSPARENT_COLOR)
        except tk.TclError:
            pass  # bản Tk không hỗ trợ (ví dụ trên Linux/macOS)

        self.canvas = tk.Canvas(
            self.top, highlightthickness=0, bg=self.TRANSPARENT_COLOR
        )
        self.canvas.pack(fill="both", expand=True)
        self.font_family = font_family

        # key -> {rect_id, text_id, miss_count, text, bbox}
        self._items = {}
        self._hwnd = None
        self._current_geo = None

    def place(self, left, top, width, height):
        """Di chuyển/đổi kích thước overlay để khớp đúng với cửa sổ mục
        tiêu (gọi mỗi khung hình để bám theo khi app di chuyển/resize)."""
        geo = (left, top, width, height)
        if geo != self._current_geo:
            self.top.geometry(f"{width}x{height}+{left}+{top}")
            self._current_geo = geo
        if IS_WINDOWS and self._hwnd is None:
            self.top.update_idletasks()
            self._hwnd = self.top.winfo_id()
            make_click_through(self._hwnd)

    def _fit_font_size(self, text, box_w, box_h, min_size, max_size):
        size = max_size
        while size > min_size:
            f = tkfont.Font(family=self.font_family, size=size)
            if f.measure(text) <= box_w and f.metrics("linespace") <= box_h + 4:
                break
            size -= 1
        return size

    def update_boxes(self, boxes, min_font=12, max_font=28):
        """boxes: list[dict] với các khoá:
           key, left, top, width, height, text, bg_color, fg_color

        Chỉ vẽ lại phần tử có text/vị trí thay đổi (chống nhấp nháy).
        Giữ lại phần tử vắng mặt dưới `empty_frames_before_clear` khung
        liên tiếp (chống mất chữ khi chuyển cảnh)."""
        seen_keys = set()
        for b in boxes:
            key = b["key"]
            seen_keys.add(key)
            bbox = (b["left"], b["top"], b["width"], b["height"])
            existing = self._items.get(key)

            if existing and existing["text"] == b["text"] and existing["bbox"] == bbox:
                existing["miss_count"] = 0
                continue  # không đổi gì -> bỏ qua vẽ lại

            if existing:
                self.canvas.delete(existing["rect_id"])
                self.canvas.delete(existing["text_id"])

            size = self._fit_font_size(b["text"], b["width"], b["height"], min_font, max_font)

            # 1) "Xoá chữ cũ": vẽ hình chữ nhật nền tại đúng vị trí chữ gốc
            rect_id = self.canvas.create_rectangle(
                b["left"], b["top"],
                b["left"] + b["width"], b["top"] + b["height"],
                fill=b.get("bg_color", "#1e1e1e"), outline="",
            )
            # 2) "Đè chữ mới": vẽ văn bản đã dịch lên trên, canh giữa theo chiều dọc
            text_id = self.canvas.create_text(
                b["left"] + 2, b["top"] + b["height"] / 2,
                text=b["text"], anchor="w",
                fill=b.get("fg_color", "#ffffff"),
                font=(self.font_family, size),
            )

            self._items[key] = {
                "rect_id": rect_id,
                "text_id": text_id,
                "miss_count": 0,
                "text": b["text"],
                "bbox": bbox,
            }

        # Những phần tử cũ không xuất hiện trong khung này: tăng bộ đếm
        # vắng mặt, chỉ thật sự xoá sau N khung liên tiếp không thấy lại.
        for key, item in list(self._items.items()):
            if key in seen_keys:
                continue
            item["miss_count"] += 1
            if item["miss_count"] >= self.empty_frames_before_clear:
                self.canvas.delete(item["rect_id"])
                self.canvas.delete(item["text_id"])
                del self._items[key]

    def clear(self):
        self.canvas.delete("all")
        self._items = {}

    def destroy(self):
        try:
            self.top.destroy()
        except Exception:
            pass
