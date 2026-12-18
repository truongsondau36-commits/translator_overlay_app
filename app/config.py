"""
Quản lý cấu hình (settings) cho ứng dụng.
Cấu hình được lưu dưới dạng JSON cạnh file .exe / main.py để người dùng
có thể chỉnh sửa thủ công nếu cần (ví dụ: đường dẫn tesseract.exe).
"""

import json
import os
import sys


def get_base_dir():
    """Thư mục gốc của ứng dụng: thư mục chứa .exe khi đã đóng gói,
    hoặc thư mục gốc của source code khi chạy bằng `python main.py`."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


BASE_DIR = get_base_dir()
CONFIG_PATH = os.path.join(BASE_DIR, "settings.json")
CACHE_PATH = os.path.join(BASE_DIR, "translation_cache.json")

DEFAULT_SETTINGS = {
    # Ngôn ngữ dùng cho dịch (mã Google) và OCR (mã Tesseract)
    "source_lang": "en",
    "target_lang": "vi",
    "source_lang_ocr": "eng",

    # Hiệu năng / chống giật lag
    "scan_interval_ms": 600,       # chu kỳ quét màn hình (ms)
    "empty_frames_before_clear": 3,  # số khung "rỗng" liên tiếp trước khi xoá overlay
                                      # -> chống mất chữ khi chuyển cảnh (flash frame)

    # Hiển thị overlay
    "overlay_opacity": 0.92,
    "font_family": "Segoe UI",
    "min_font_size": 12,
    "max_font_size": 28,

    # OCR
    "ocr_engine": "tesseract",
    "tesseract_cmd": "",            # để trống -> tự dò trong thư mục tesseract/ cạnh exe
    "min_ocr_confidence": 40,

    "show_original_debug": False,
}


class Settings:
    def __init__(self):
        self.data = DEFAULT_SETTINGS.copy()
        self.load()

    def load(self):
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                self.data.update(saved)
            except Exception:
                pass

    def save(self):
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    def get(self, key, default=None):
        return self.data.get(key, default)
