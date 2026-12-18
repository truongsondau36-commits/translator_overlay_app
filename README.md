# Screen Translator Overlay

Ứng dụng Windows dịch văn bản trực tiếp trên màn hình của một ứng dụng/game
khác, hiển thị bản dịch **đè ngay tại vị trí chữ gốc** (in-place overlay),
có GUI để chọn ứng dụng cần dịch, ngôn ngữ, và các tuỳ chỉnh hiệu năng.

> ⚠️ **Quan trọng**: đây là mã nguồn Python đầy đủ, kèm script để bạn tự
> đóng gói thành file `.exe`. Việc đóng gói **bắt buộc phải thực hiện trên
> một máy Windows thật** (không build được từ môi trường hiện tại), vì ứng
> dụng dùng các API chụp màn hình / overlay cửa sổ / click-through đặc thù
> của Windows (`pywin32`, `ctypes.windll.user32`...) — những thứ không tồn
> tại trên Linux/macOS nên không thể tạo ra một file .exe "chạy thật" từ nơi
> khác ngoài Windows.

---

## 1. Cấu trúc dự án

```
translator_overlay_app/
├── main.py                 # điểm khởi chạy
├── requirements.txt        # thư viện cần cài
├── build.bat                # script đóng gói .exe (chạy trên Windows)
├── app/
│   ├── config.py            # quản lý settings.json
│   ├── languages.py         # danh sách ngôn ngữ hỗ trợ
│   ├── window_utils.py       # liệt kê / theo dõi cửa sổ đang mở
│   ├── capture.py            # chụp màn hình vùng cửa sổ + phát hiện đổi khung hình
│   ├── ocr_engine.py          # OCR bằng Tesseract
│   ├── translator.py          # dịch thuật + cache
│   ├── overlay.py              # cửa sổ overlay trong suốt, click-through
│   ├── engine.py                # pipeline chạy nền: capture -> OCR -> dịch
│   └── gui.py                    # bảng điều khiển (Tkinter) + menu chọn app
└── tesseract/                     # (tuỳ chọn) đặt Tesseract portable ở đây để
                                     # đóng gói kèm theo exe, xem mục 4
```

---

## 2. Cách các yêu cầu kỹ thuật được đáp ứng

| Yêu cầu | Cách triển khai |
|---|---|
| **Tối ưu hiệu năng & chống giật lag** | Chỉ chụp đúng vùng cửa sổ mục tiêu (không chụp toàn màn hình); so sánh "chữ ký" khung hình (`frame_signature`) để **bỏ qua hoàn toàn OCR + dịch** khi màn hình chưa đổi gì; dịch các vùng chữ mới **song song** bằng `ThreadPoolExecutor`; toàn bộ capture/OCR/dịch chạy trên **thread nền**, GUI chính chỉ `poll` hàng đợi mỗi 150ms nên không bao giờ bị đơ. |
| **Chống mất chữ khi chuyển cảnh** | Một vùng chữ không biến mất ngay khi khung hình hiện tại không thấy nó nữa — nó chỉ bị xoá sau khi "vắng mặt" liên tục N khung (`empty_frames_before_clear`, mặc định 3), nhờ vậy các khung hình chuyển cảnh/hiệu ứng chớp nhoáng không làm chữ dịch nháy tắt-bật. |
| **Chống nhấp nháy** | Overlay chỉ vẽ lại một vùng chữ khi nội dung **hoặc** vị trí của nó thực sự thay đổi; nếu không đổi gì thì bỏ qua thao tác vẽ hoàn toàn (xem `OverlayWindow.update_boxes`). |
| **In-place Overlay (xoá chữ cũ – đè chữ mới)** | Với mỗi vùng chữ, lấy mẫu màu nền thật ngay phía trên vùng chữ để vẽ hình chữ nhật "xoá" gần đúng với nền gốc, sau đó vẽ chữ đã dịch đè lên đúng toạ độ đó, tự động co giãn cỡ chữ vừa khung. |
| **Hệ thống dịch thuật & Cache** | `TranslationCache` lưu cache trong RAM + file `translation_cache.json`, khoá theo (ngôn ngữ nguồn, đích, văn bản gốc) — chữ lặp lại (menu, hội thoại cũ...) được dịch **tức thì** mà không cần gọi mạng lại. |
| **GUI** | Bảng điều khiển Tkinter: chọn ứng dụng, ngôn ngữ, tần suất quét, nút Bắt đầu/Dừng, trạng thái realtime. |
| **Chọn app để dịch trong menu** | Có menu **"Chọn ứng dụng"** trên thanh menu, liệt kê động các cửa sổ đang mở để bấm chọn trực tiếp, đồng bộ với ô danh sách thả xuống (combobox) bên dưới. |

---

## 3. Chạy thử trực tiếp bằng Python (trước khi đóng gói)

Yêu cầu: Windows 10/11, Python 3.10+, đã cài **Tesseract-OCR** (xem mục 4),
có kết nối Internet (để gọi Google Translate miễn phí qua `deep-translator`).

```bat
pip install -r requirements.txt
python main.py
```

Trong app:
1. Vào menu **"Chọn ứng dụng"** (hoặc ô danh sách thả xuống) để chọn cửa sổ
   ứng dụng/game cần dịch.
2. Chọn ngôn ngữ nguồn/đích.
3. (Tuỳ chọn) chỉnh "Tần suất quét" — giá trị càng lớn càng mượt/ít tốn tài
   nguyên, nhưng phản hồi chậm hơn một chút. Mặc định 600ms là cân bằng tốt.
4. Bấm **▶ Bắt đầu dịch**. Một lớp overlay trong suốt sẽ phủ lên đúng vùng
   cửa sổ đã chọn và tự động bám theo khi cửa sổ đó di chuyển/resize.
5. Bấm **■ Dừng** khi xong.

---

## 4. Cài đặt Tesseract-OCR (bắt buộc cho OCR)

Ứng dụng dùng Tesseract để nhận diện chữ trên màn hình. Có 2 cách:

**Cách A — Cài đặt sẵn trên máy (đơn giản nhất khi tự chạy `python main.py`)**
1. Tải bản cài Windows tại: https://github.com/UB-Mannheim/tesseract/wiki
2. Khi cài, nhớ tích chọn thêm gói ngôn ngữ cần dùng (ví dụ `Vietnamese`,
   `Japanese`...) ở bước "Additional language data".
3. Nếu Tesseract không nằm trong PATH, mở `settings.json` (tự sinh ra sau
   lần chạy đầu) và điền đường dẫn vào `"tesseract_cmd"`, ví dụ:
   `"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"`.

**Cách B — Đóng gói Tesseract kèm theo file .exe (để người dùng cuối không
phải tự cài gì thêm)**
1. Tải bản Tesseract "portable"/giải nén tay (không cần installer) hoặc copy
   toàn bộ thư mục cài đặt từ Cách A.
2. Đặt vào thư mục `tesseract/` ngay cạnh `main.py`, đảm bảo có:
   ```
   tesseract/tesseract.exe
   tesseract/tessdata/eng.traineddata
   tesseract/tessdata/vie.traineddata
   ... (các ngôn ngữ khác nếu cần)
   ```
3. Chạy `build.bat` — script sẽ tự phát hiện và đóng gói thư mục này kèm
   theo file .exe (dùng `--add-data`).

---

## 5. Đóng gói thành file .exe — Cách 1: build trên máy Windows của bạn

**Phải thực hiện trên một máy Windows**, không build được từ môi trường
không phải Windows.

```bat
build.bat
```

Script sẽ:
1. Cài các thư viện trong `requirements.txt` (bao gồm `pyinstaller`).
2. Dọn các bản build cũ.
3. Chạy PyInstaller đóng gói thành 1 file `.exe` duy nhất (`--onefile`,
   `--windowed` tức không hiện cửa sổ console đen).

Kết quả: `dist\ScreenTranslatorOverlay.exe`.

---

## 5b. Đóng gói thành file .exe — Cách 2: build bằng GitHub Actions (nhẹ đầu, không cần cài gì)

Nếu không muốn tự cài Python/PyInstaller/Tesseract trên máy, có thể để
**GitHub build giúp bạn trên máy chủ của họ**, rồi tải file `.exe` thành
phẩm về. File workflow đã có sẵn tại
`.github/workflows/build-windows.yml` — tự động:
cài Python, cài Tesseract-OCR (qua Chocolatey), tải sẵn các gói ngôn ngữ
`tessdata_fast` (bản nhẹ/nhanh, hợp với overlay realtime), rồi đóng gói
thành `.exe` kèm Tesseract bên trong — người dùng cuối không cần cài gì
thêm.

**Các bước:**

1. Tạo một repository mới trên GitHub (có thể để **Private**), rồi đẩy
   (push) toàn bộ thư mục `translator_overlay_app/` lên:
   ```bash
   cd translator_overlay_app
   git init
   git add .
   git commit -m "Initial commit"
   git branch -M main
   git remote add origin https://github.com/<ten-cua-ban>/<ten-repo>.git
   git push -u origin main
   ```
2. Vào repo đó trên GitHub → tab **Actions** → chọn workflow
   **"Build Windows EXE"** → bấm nút **"Run workflow"** để chạy thủ công
   (hoặc chỉ cần push code lên nhánh `main` là nó tự chạy).
3. Đợi khoảng 5–10 phút cho đến khi chạy xong (dấu tick xanh ✅).
4. Mở trang kết quả của lần chạy đó, kéo xuống mục **"Artifacts"**, tải
   file `ScreenTranslatorOverlay-windows-exe.zip` về — bên trong là file
   `.exe` dùng được ngay, **đã có sẵn Tesseract + các gói ngôn ngữ**, không
   cần cài thêm gì trên máy người dùng cuối.

**Mẹo:** nếu muốn có hẳn một trang "Release" với link tải cố định, chỉ
cần tạo và đẩy thêm một tag dạng `vX.Y.Z`:
```bash
git tag v1.0.0
git push origin v1.0.0
```
Workflow sẽ tự tạo một GitHub Release và đính kèm sẵn file `.exe` vào đó.

> Lưu ý: file `.exe` build theo cách này sẽ nặng hơn bản build cục bộ một
> chút vì có kèm theo Tesseract + 14 gói ngôn ngữ. Muốn giảm dung lượng,
> mở `.github/workflows/build-windows.yml` và bớt số ngôn ngữ trong danh
> sách `$langs` xuống chỉ còn những ngôn ngữ bạn thực sự cần.

---

## 6. Giới hạn & lưu ý

- **Chỉ chạy trên Windows** vì phụ thuộc trực tiếp vào Windows API để liệt
  kê cửa sổ, lấy toạ độ, và tạo overlay click-through.
- **Cần Internet** để dịch (dùng Google Translate không chính thức qua thư
  viện `deep-translator`, miễn phí nhưng có thể bị giới hạn tốc độ nếu gọi
  quá nhiều trong thời gian ngắn — đây là lý do cơ chế cache rất quan trọng).
  Muốn ổn định hơn cho mục đích thương mại, có thể thay bằng Microsoft
  Translator API hoặc DeepL API (có API key) trong `app/translator.py`.
- Độ chính xác OCR phụ thuộc vào Tesseract — chữ nghệ thuật, chữ nghiêng,
  nền tương phản thấp, hoặc font rất nhỏ có thể nhận sai hoặc bị bỏ sót.
- Ứng dụng chạy song song với cửa sổ mục tiêu bằng cách **chụp lại** vùng
  màn hình đó theo chu kỳ (không "hook" trực tiếp vào renderer của ứng dụng
  khác) — đây là cách tiếp cận an toàn, không cần can thiệp vào tiến trình
  khác, nhưng có độ trễ tối thiểu bằng đúng "Tần suất quét" đã đặt.

## 7. Hướng phát triển thêm (gợi ý)

- Icon khay hệ thống (system tray) để thu nhỏ gọn, dùng `pystray`.
- Dùng Windows.Media.Ocr (qua gói `winsdk`) để không cần cài Tesseract.
- Thêm nút "Ẩn/hiện overlay" bằng phím tắt toàn cục.
- Lưu/khôi phục vị trí & kích thước overlay riêng theo từng ứng dụng.
