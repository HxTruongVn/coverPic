# coverPic

## Chạy giao diện trên Windows

1. Mở thư mục chứa `pipeline_app.py`.
2. Chạy `setup.bat` để chuẩn bị thư viện cho lần đầu.
3. Chạy `run.bat` để mở `pipeline_app.py`.

## Các tệp liên quan

- `patch_pipeline_app.py` sửa trực tiếp mã nguồn và tạo bản sao cục bộ `pipeline_app.py.bak`. Hãy lưu riêng các chỉnh sửa cần giữ trước khi chạy lại vì bản sao có thể bị ghi đè.
- `launcher.py` dùng cấu hình riêng của máy trong `config_cuc_bo.json`.
- `main.py` là điểm vào FastAPI. Tệp này nhập `shared.engine_ai_enhance`, hiện còn thiếu trên nhánh `main`.
