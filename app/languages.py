"""
Danh sách ngôn ngữ hỗ trợ: (Tên hiển thị, mã dịch Google, mã ngôn ngữ Tesseract).

Lưu ý: muốn OCR nhận diện tốt một ngôn ngữ, Tesseract cần có file
<mã>.traineddata tương ứng trong thư mục tessdata (xem README.md).
"""

LANGUAGES = [
    ("Tiếng Anh", "en", "eng"),
    ("Tiếng Việt", "vi", "vie"),
    ("Tiếng Nhật", "ja", "jpn"),
    ("Tiếng Hàn", "ko", "kor"),
    ("Tiếng Trung (giản thể)", "zh-CN", "chi_sim"),
    ("Tiếng Trung (phồn thể)", "zh-TW", "chi_tra"),
    ("Tiếng Pháp", "fr", "fra"),
    ("Tiếng Đức", "de", "deu"),
    ("Tiếng Nga", "ru", "rus"),
    ("Tiếng Tây Ban Nha", "es", "spa"),
    ("Tiếng Bồ Đào Nha", "pt", "por"),
    ("Tiếng Ý", "it", "ita"),
    ("Tiếng Thái", "th", "tha"),
    ("Tiếng Indonesia", "id", "ind"),
]


def label_to_codes(label):
    for display, g_code, t_code in LANGUAGES:
        if display == label:
            return g_code, t_code
    return LANGUAGES[0][1], LANGUAGES[0][2]


def code_to_label(g_code):
    for display, g, _ in LANGUAGES:
        if g == g_code:
            return display
    return LANGUAGES[0][0]
