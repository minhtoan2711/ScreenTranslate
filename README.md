# ScreenTranslate (Offline EN ↔ VI)

Ứng dụng desktop (Python / PyQt6) dịch văn bản bằng **chụp ảnh màn hình**, tái sử dụng nền tảng lấy text (**PaddleOCR + VietOCR**) từ `ReadInvoice-Offline` và dịch **Anh ↔ Việt hoàn toàn offline** bằng **Argos Translate**.

## Tính năng chính
- **Phím tắt toàn cục:**
  - `Ctrl+Shift+Q`: kéo chọn vùng màn hình cần dịch (`Esc` hoặc chuột phải để hủy).
  - `Ctrl+Shift+S`: đảo nhanh hướng dịch **`EN → VI`** ↔ **`VI → EN`**.
- **OCR kế thừa từ `ReadInvoice-Offline`:**
  - Phát hiện vùng chữ: **PaddleOCR** (`det=True, rec=False`).
  - Nhận diện tiếng Việt (`VI → EN`): **VietOCR (`vgg_transformer`)**.
  - Nhận diện tiếng Anh (`EN → VI`): **PaddleOCR (`lang="en"`)** giúp đọc nhanh và không bị ảo giác dấu tiếng Việt.
  - Tự động **scale ngược tọa độ `bbox`** về kích thước ảnh gốc sau khi upscale ảnh nhỏ (`< 1400px`).
  - Có tùy chọn kết nối trực tiếp server nội bộ `ReadInvoice-Offline` tại `http://127.0.0.1:8765`.
- **Dịch Offline 100%:** dùng **Argos Translate** (`en→vi` & `vi→en`) kèm bộ nhớ đệm LRU và bỏ qua chuỗi chỉ chứa số/URL.
- **Hai chế độ hiển thị:**
  - **Overlay:** vẽ bản dịch đè lên đúng vị trí dòng chữ trong ảnh chụp, di chuột (hover) để xem lại bản gốc.
  - **Popup song song:** khung **Gốc (chỉnh sửa được) | Bản dịch**, nút `Copy`, `Dịch lại`, `Đổi EN ↔ VI`.
- **System Tray:** hỗ trợ dịch ảnh từ Clipboard và mở file ảnh trực tiếp.

## Yêu cầu
- Python **3.9 – 3.11** (khuyên dùng Python **3.10** trên Windows để cài `paddlepaddle<3.0.0` ổn định nhất).
- Lần chạy đầu cần Internet để tải thư viện và model (`PaddleOCR`, `VietOCR`, `Argos EN↔VI`). Sau đó chạy **100% offline**.

## Cách chạy nhanh
- **Windows:** nhấp đúp `run.bat`.
- **Linux / macOS:**
  ```bash
  chmod +x run.sh
  ./run.sh
  ```

## Chạy kiểm thử đơn vị (Unit Tests)
```bash
pytest -v
```
