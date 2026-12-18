"""
Chụp nhanh một vùng màn hình (dùng thư viện `mss`, nhanh hơn nhiều so với
PIL.ImageGrab) + hàm tính "chữ ký" khung hình để bỏ qua OCR/dịch khi
màn hình chưa đổi gì đáng kể -> tối ưu hiệu năng, giảm giật lag.
"""

import mss
import numpy as np


class ScreenCapture:
    def __init__(self):
        self._sct = mss.mss()

    def grab(self, rect):
        """rect = (left, top, right, bottom). Trả về numpy array BGRA hoặc None."""
        left, top, right, bottom = rect
        width = right - left
        height = bottom - top
        if width <= 0 or height <= 0:
            return None
        monitor = {"left": left, "top": top, "width": width, "height": height}
        try:
            shot = self._sct.grab(monitor)
        except Exception:
            return None
        return np.array(shot)  # shape (H, W, 4) BGRA

    def close(self):
        try:
            self._sct.close()
        except Exception:
            pass


def frame_signature(img, grid=16):
    """Tính một "chữ ký" rẻ tiền cho khung hình bằng cách lấy mẫu thưa
    (strided sampling) rồi lượng tử hoá độ xám. Hai khung có chữ ký giống
    nhau được coi là "không đổi" -> bỏ qua vòng OCR + dịch cho khung đó.

    Lấy mẫu thưa TRƯỚC khi tính trung bình giúp thao tác này rất rẻ, ngay
    cả với vùng chụp lớn.
    """
    if img is None:
        return None
    h, w = img.shape[0], img.shape[1]
    step_y = max(h // grid, 1)
    step_x = max(w // grid, 1)
    small = img[::step_y, ::step_x, :3]          # giảm mẫu trước (view, rẻ)
    gray = small.astype(np.int32).mean(axis=2)    # rồi mới tính độ xám
    quant = (gray / 16).astype(np.uint8)          # lượng tử hoá giảm nhiễu
    return quant.tobytes()
