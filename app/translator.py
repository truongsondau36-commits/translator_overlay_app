"""
Hệ thống dịch thuật + cache.

- TranslationCache: cache trong RAM (dict) + lưu xuống đĩa dưới dạng JSON,
  khoá theo (ngôn ngữ nguồn, ngôn ngữ đích, văn bản gốc). Vì rất nhiều chữ
  trong game/app lặp lại (menu, hội thoại cũ, HUD...), cache giúp:
    1) Tránh gọi dịch lặp lại  -> giảm độ trễ gần như về 0 cho văn bản đã gặp.
    2) Giảm số request mạng    -> tránh bị giới hạn tốc độ (rate limit).
    3) Overlay phản hồi mượt hơn, bớt giật khi cùng một đoạn chữ xuất hiện lại.

- Translator: lớp mỏng bọc quanh deep-translator (Google Translate, miễn phí,
  không cần API key). Có thể thay engine khác bằng cách viết class tương tự.
"""

import json
import os
import threading

try:
    from deep_translator import GoogleTranslator
except ImportError:
    GoogleTranslator = None


class TranslationCache:
    def __init__(self, path):
        self.path = path
        self._lock = threading.Lock()
        self._data = {}
        self.load()

    @staticmethod
    def _key(src, tgt, text):
        return f"{src}|{tgt}|{text}"

    def get(self, src, tgt, text):
        with self._lock:
            return self._data.get(self._key(src, tgt, text))

    def set(self, src, tgt, text, translated):
        with self._lock:
            self._data[self._key(src, tgt, text)] = translated

    def load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except Exception:
                self._data = {}

    def save(self):
        with self._lock:
            data_copy = dict(self._data)
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(data_copy, f, ensure_ascii=False)
        except Exception:
            pass

    def clear(self):
        with self._lock:
            self._data = {}
        self.save()

    def __len__(self):
        with self._lock:
            return len(self._data)


class Translator:
    def __init__(self, cache: TranslationCache):
        self.cache = cache
        self._engine_cache = {}  # (src, tgt) -> instance engine
        self._engine_lock = threading.Lock()

    def _get_engine(self, src, tgt):
        key = (src, tgt)
        with self._engine_lock:
            if key not in self._engine_cache:
                if GoogleTranslator is None:
                    raise RuntimeError(
                        "Chưa cài deep-translator. Chạy: pip install deep-translator"
                    )
                self._engine_cache[key] = GoogleTranslator(source=src, target=tgt)
            return self._engine_cache[key]

    def translate(self, src, tgt, text):
        """Dịch có cache. An toàn khi gọi từ nhiều thread (dùng cho
        ThreadPoolExecutor trong engine.py để dịch song song nhiều vùng chữ)."""
        if not text or not text.strip():
            return ""

        cached = self.cache.get(src, tgt, text)
        if cached is not None:
            return cached

        try:
            engine = self._get_engine(src, tgt)
            result = engine.translate(text)
            if not result:
                result = text
        except Exception:
            result = text  # lỗi mạng/dịch -> hiển thị tạm văn bản gốc thay vì để trống

        self.cache.set(src, tgt, text, result)
        return result
