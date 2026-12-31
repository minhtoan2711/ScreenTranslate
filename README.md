# ScreenTranslate (Windows • EN → VI • Siêu nhẹ & Nhanh)

Ứng dụng dịch màn hình tối giản cho Windows (**chỉ 1 chiều cố định `EN → VI`**):
- **Menu khay hệ thống 4 mục:**
  1. **`Dịch theo vùng cố định (Ctrl+Shift+D)`**: mở thanh nổi → chọn vùng cố định → kết quả hiển thị ngay dưới thanh nổi. Bấm lại `Ctrl+Shift+D` để dịch lại đúng vùng đó (tự trả `0ms` nếu chữ trong vùng chưa đổi).
  2. **`Dịch nhanh (Ctrl+Shift+Q)`**: chụp dịch 1 lần vào thẻ Dark Mode nổi.
  3. **`Cài đặt...`**
  4. **`Thoát`**
- **Thanh công cụ nổi hợp nhất:** `⌖ Vùng (Ctrl+Shift+S)` | `▶ Dịch (Ctrl+Shift+D)` | **`Gốc`** (bật/tắt văn bản gốc) | **`Viền`** (bật/tắt khung nét đứt) | **`Copy`** | **`✕`** (đóng cả thanh nổi lẫn vùng cố định).

## Tốc độ & Độ bền
- **OCR 2 tầng:** mặc định **`Windows.Media.Ocr`** (~20–60 ms, 0 MB), tự động dự phòng **`RapidOCR ONNX`** (`use_cls=False`) khi máy thiếu gói ngôn ngữ Windows OCR hoặc gặp font game cách điệu.
- **Dịch 2 tầng:** ưu tiên **`Microsoft Edge Translator`** (batch 1 request + cache token + keep-alive), tự động dự phòng **`Google Translate`** khi Edge lỗi/429.
- **Gộp dòng thành đoạn** trước khi dịch cho ngữ cảnh tiếng Việt tự nhiên.

## Cài đặt / Tải EXE
- Tải **`ScreenTranslate-Windows.zip`** mới nhất từ trang **Releases** (`latest`), giải nén và chạy **`ScreenTranslate.exe`** (không cần cài Python).
- Hoặc chạy từ mã nguồn: nhấp đúp `run.bat` (Windows) hoặc `./run.sh` (Linux/macOS).

## Kiểm thử đơn vị
```bash
python -m pytest -v
```
