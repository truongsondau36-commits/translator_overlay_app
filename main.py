"""
Điểm khởi chạy của ứng dụng Screen Translator Overlay.

Chạy thử (chưa đóng gói):
    pip install -r requirements.txt
    python main.py

Đóng gói thành .exe: chạy build.bat trên máy Windows (xem README.md).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.gui import MainApp  # noqa: E402


def main():
    if not sys.platform.startswith("win"):
        print(
            "Ứng dụng này chỉ chạy được trên Windows, vì cần các API chụp "
            "và overlay cửa sổ đặc thù của Windows (pywin32)."
        )
        sys.exit(1)

    app = MainApp()
    app.run()


if __name__ == "__main__":
    main()
