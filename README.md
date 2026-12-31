# ScreenTranslate (Offline EN ↔ VI • Nhẹ • Hỗ trợ Dịch Game)

Ứng dụng desktop (Python / PyQt6) dịch văn bản bằng **chụp ảnh màn hình** và **dịch game bằng vùng cố định**, sử dụng **PaddleOCR thuần** (đã bỏ `VietOCR / PyTorch` để giảm ~400–500 MB) và dịch **Anh ↔ Việt hoàn toàn offline** bằng **Argos Translate**.

## Tính năng chính
- **Chế độ Dịch Game (Thanh công cụ nổi + Vùng dịch cố định):**
  - Thanh công cụ nổi (`⋮⋮ ST`) luôn nằm trên cùng: **`Chọn vùng`**, **`Dịch ngay`**, **`Khung`** (hiện/ẩn viền nét đứt đánh dấu vùng đã lưu), **`EN → VI / VI → EN`**, **`Cài đặt`**.
  - Chỉ cần kéo chọn vùng phụ đề game **1 lần**, sau đó bấm **`Ctrl+Shift+D`** để dịch tức thì mỗi khi thoại đổi — **không cần chọn lại vùng**.
  - Khi chụp vùng đã lưu, khung nét đứt tự ẩn tạm thời để không dính vào ảnh OCR.
- **Phím tắt toàn cục:**
  - `Ctrl+Shift+D`: dịch nhanh **vùng đã lưu** (chế độ game).
  - `Ctrl+Shift+Q`: kéo chọn chụp 1 vùng mới bất kỳ.
  - `Ctrl+Shift+S`: đảo nhanh hướng dịch **`EN → VI`** ↔ **`VI → EN`**.
- **OCR gọn nhẹ:**
  - Dùng **PaddleOCR** (`lang="en"` và `lang="vi"`), giữ tọa độ `bbox` để vẽ Overlay đè đúng dòng chữ.
  - Không còn phụ thuộc `VietOCR` / `PyTorch`.
  - Vẫn giữ tùy chọn kết nối server nội bộ `ReadInvoice-Offline` tại `http://127.0.0.1:8765` trong Cài đặt.
- **Dịch Offline 100%:** dùng **Argos Translate** (`en→vi` & `vi→en`) kèm cache LRU.
- **Hai chế độ hiển thị:** **Overlay** (dịch đè lên ảnh, hover xem bản gốc) và **Popup song song** (`Gốc | Bản dịch`).

## Yêu cầu
- Python **3.9 – 3.11** (khuyên dùng Python **3.10** trên Windows).
- Lần chạy đầu cần mạng để tải thư viện và model (`PaddleOCR`, `Argos EN↔VI`). Sau đó chạy **100% offline**.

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
