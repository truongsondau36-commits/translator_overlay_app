"""
Liệt kê và theo dõi các cửa sổ ứng dụng đang mở trên Windows.
Dùng pywin32 (win32gui/win32process) + psutil để lấy tên tiến trình.

File này được import an toàn trên các hệ điều hành khác (không raise lỗi
khi import), nhưng chức năng thật sự CHỈ hoạt động trên Windows vì phụ
thuộc Windows API.
"""

import sys

IS_WINDOWS = sys.platform.startswith("win")

if IS_WINDOWS:
    import win32gui
    import win32process

    try:
        import psutil
    except ImportError:
        psutil = None
else:
    win32gui = None
    win32process = None
    psutil = None


class WindowInfo:
    def __init__(self, hwnd, title, process_name):
        self.hwnd = hwnd
        self.title = title
        self.process_name = process_name

    def __repr__(self):
        return f"[{self.process_name}] {self.title}"


def list_visible_windows():
    """Trả về danh sách WindowInfo cho các cửa sổ cấp cao đang hiển thị,
    có tiêu đề khác rỗng và có kích thước hợp lệ."""
    windows = []
    if not IS_WINDOWS:
        return windows

    def callback(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        title = win32gui.GetWindowText(hwnd)
        if not title or not title.strip():
            return
        try:
            rect = win32gui.GetWindowRect(hwnd)
        except Exception:
            return
        if rect[2] - rect[0] <= 0 or rect[3] - rect[1] <= 0:
            return

        process_name = "unknown"
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            if psutil is not None:
                process_name = psutil.Process(pid).name()
        except Exception:
            pass

        windows.append(WindowInfo(hwnd, title.strip(), process_name))

    win32gui.EnumWindows(callback, None)
    windows.sort(key=lambda w: (w.process_name.lower(), w.title.lower()))
    return windows


def get_window_rect(hwnd):
    """Trả về (left, top, right, bottom), hoặc None nếu cửa sổ không còn hợp lệ."""
    if not IS_WINDOWS:
        return None
    try:
        if not win32gui.IsWindow(hwnd):
            return None
        return win32gui.GetWindowRect(hwnd)
    except Exception:
        return None


def is_window_minimized(hwnd):
    if not IS_WINDOWS:
        return False
    try:
        return win32gui.IsIconic(hwnd)
    except Exception:
        return False
