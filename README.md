# ScreenTranslate (Siêu nhẹ • PP-OCR ONNX • Dịch Game)

Ứng dụng desktop (Python / PyQt6) dịch văn bản bằng **chụp ảnh màn hình** và **dịch game bằng vùng cố định**, sử dụng **RapidOCR (PP-OCR chạy trên ONNX Runtime, ~20 MB)** — **không cần `PyTorch` hay `PaddlePaddle`**, kèm **dịch online miễn phí (`Google Translate`, 0 MB)**.

## Tính năng chính
- **Siêu nhẹ & không lỗi `torch/shm.dll`:**
  - OCR: **RapidOCR ONNX** (`PP-OCR` dạng `.onnx` ~20 MB, chạy CPU nhanh, giữ tọa độ `bbox` để vẽ Overlay).
  - Dịch thuật mặc định: **Google Translate online** (0 MB, không cần API key, kèm cache LRU).
  - Tùy chọn nâng cao trong Cài đặt: kết nối server `ReadInvoice-Offline` (`http://127.0.0.1:8765`), hoặc cài `requirements-offline.txt` nếu muốn dùng **Argos Translate** offline.
- **Chế độ Dịch Game (Thanh công cụ nổi + Vùng dịch cố định):**
  - Thanh công cụ nổi (`⋮⋮ ST`): **`Chọn vùng`**, **`Dịch ngay`**, **`Khung`** (hiện/ẩn viền nét đứt xuyên chuột), **`EN → VI / VI → EN`**, **`⚙ Cài đặt`**.
  - Chọn vùng phụ đề game **1 lần**, sau đó bấm **`Ctrl+Shift+D`** để dịch ngay — **không cần chọn lại vùng**.
- **Phím tắt toàn cục:**
  - `Ctrl+Shift+D`: dịch nhanh **vùng đã lưu** (chế độ game).
  - `Ctrl+Shift+Q`: kéo chọn chụp 1 vùng mới bất kỳ.
  - `Ctrl+Shift+S`: đảo nhanh hướng dịch **`EN → VI`** ↔ **`VI → EN`**.
- **Hai chế độ hiển thị:** **Overlay** (dịch đè lên ảnh, hover xem bản gốc) và **Popup song song** (`Gốc | Bản dịch`).

## Cách chạy nhanh
- **Windows:** nhấp đúp `run.bat` *(yêu cầu Python 3.9–3.11 đã tick `Add Python to PATH`)*.
- **Linux / macOS:**
  ```bash
  chmod +x run.sh
  ./run.sh
  ```

## Chạy kiểm thử đơn vị (Unit Tests)
```bash
pytest -v
```
