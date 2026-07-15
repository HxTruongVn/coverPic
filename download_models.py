"""
download_models.py – Tải model weights về thư mục ./models/
Chạy 1 lần trước khi khởi động server hoặc build Docker.

    python download_models.py
"""

import os
import urllib.request
from pathlib import Path

MODEL_DIR = Path(os.environ.get("MODEL_DIR", "./models"))
MODEL_DIR.mkdir(parents=True, exist_ok=True)

MODELS = {
    "GFPGANv1.4.pth": (
        "https://github.com/TencentARC/GFPGAN/releases/download/v1.3.4/GFPGANv1.4.pth",
        "247MB"
    ),
    "RealESRGAN_x2plus.pth": (
        "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth",
        "64MB"
    ),
    "RealESRGAN_x4plus.pth": (
        "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth",
        "64MB"
    ),
    "codeformer.pth": (
        "https://github.com/sczhou/CodeFormer/releases/download/v0.1.0/codeformer.pth",
        "375MB"
    ),
}


def download(filename: str, url: str, size: str):
    dest = MODEL_DIR / filename
    if dest.exists():
        print(f"  ✓ {filename} ({size}) – đã có")
        return
    print(f"  ↓ {filename} ({size})...")
    try:
        urllib.request.urlretrieve(url, dest)
        print(f"  ✓ {filename} xong")
    except Exception as e:
        print(f"  ✗ {filename} lỗi: {e}")


if __name__ == "__main__":
    print(f"Tải models vào: {MODEL_DIR.resolve()}\n")
    for name, (url, size) in MODELS.items():
        download(name, url, size)

    # rembg tự tải khi gọi lần đầu
    print("\n  rembg model (u2net_human_seg) sẽ tự tải khi chạy lần đầu.")
    print("\nHoàn tất.")
