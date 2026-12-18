"""
OCR engine dựa trên Tesseract (qua pytesseract).

Tesseract cần được cài đặt sẵn, hoặc được đóng gói kèm theo exe trong
thư mục `tesseract/` (xem README.md và build.bat). Mỗi ngôn ngữ cần một
file <mã>.traineddata tương ứng trong thư mục tessdata.
"""

import os
import sys

import numpy as np
from PIL import Image

try:
    import pytesseract
except ImportError:
    pytesseract = None


class OcrBox:
    __slots__ = ("text", "left", "top", "width", "height", "conf")

    def __init__(self, text, left, top, width, height, conf):
        self.text = text
        self.left = left
        self.top = top
        self.width = width
        self.height = height
        self.conf = conf


class TesseractOcr:
    def __init__(self, tesseract_cmd=None, lang="eng"):
        if pytesseract is None:
            raise RuntimeError(
                "Chưa cài pytesseract. Chạy: pip install pytesseract"
            )

        self.lang = lang
        cmd = tesseract_cmd or self._find_bundled_tesseract()
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd

    @staticmethod
    def _find_bundled_tesseract():
        """Tìm tesseract.exe được đóng gói kèm (PyInstaller --add-data),
        hoặc nằm cạnh source code trong thư mục tesseract/."""
        base = getattr(sys, "_MEIPASS", None)
        candidates = []
        if base:
            candidates.append(os.path.join(base, "tesseract", "tesseract.exe"))
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidates.append(os.path.join(here, "tesseract", "tesseract.exe"))

        for c in candidates:
            if os.path.exists(c):
                return c
        return None

    def recognize(self, bgra_array, min_conf=40):
        """bgra_array: numpy HxWx4 (từ mss). Trả về list[OcrBox] đã lọc
        theo độ tin cậy và loại bỏ chuỗi rỗng."""
        if bgra_array is None or pytesseract is None:
            return []

        rgb = bgra_array[:, :, [2, 1, 0]]  # BGRA -> RGB
        image = Image.fromarray(rgb.astype(np.uint8))

        try:
            data = pytesseract.image_to_data(
                image, lang=self.lang, output_type=pytesseract.Output.DICT
            )
        except Exception:
            return []

        boxes = []
        n = len(data.get("text", []))
        for i in range(n):
            text = (data["text"][i] or "").strip()
            if not text:
                continue
            try:
                conf = float(data["conf"][i])
            except (ValueError, TypeError):
                conf = -1.0
            if conf < min_conf:
                continue
            boxes.append(
                OcrBox(
                    text=text,
                    left=int(data["left"][i]),
                    top=int(data["top"][i]),
                    width=int(data["width"][i]),
                    height=int(data["height"][i]),
                    conf=conf,
                )
            )
        return boxes
