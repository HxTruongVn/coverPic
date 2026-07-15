import os
import sys
import json
import ctypes
import tkinter as tk
from tkinter import filedialog, messagebox
import subprocess

CONFIG_FILE = "config_cuc_bo.json"

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def run_as_admin():
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, " ".join(sys.argv), None, 1)
    sys.exit()

def install_dependencies(shared_path):
    """Tự động cài thư viện nếu có file requirements.txt"""
    req_file = os.path.join(shared_path, "requirements.txt")
    if os.path.exists(req_file):
        print("Đang kiểm tra thư viện...")
        # Cài đặt bằng pip thông qua subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", req_file])
    else:
        print("Không tìm thấy requirements.txt, bỏ qua cài đặt.")

def setup_ui():
    root = tk.Tk()
    root.title("Cấu hình dự án")
    
    tk.Label(root, text="Chọn thư mục dự án trên LAN:").pack(pady=10)
    entry = tk.Entry(root, width=50)
    entry.pack(padx=20)
    tk.Button(root, text="Duyệt...", command=lambda: entry.insert(0, filedialog.askdirectory())).pack(pady=5)

    def save_and_close():
        path = entry.get()
        if os.path.exists(os.path.join(path, "main.py")):
            with open(CONFIG_FILE, "w") as f:
                json.dump({"shared_path": path}, f)
            root.destroy()
        else:
            messagebox.showerror("Lỗi", "Thư mục này không chứa file main.py!")

    tk.Button(root, text="Lưu và Bắt đầu", command=save_and_close, bg="green", fg="white").pack(pady=20)
    root.mainloop()

if __name__ == "__main__":
    if not is_admin():
        run_as_admin()
    
    if not os.path.exists(CONFIG_FILE):
        setup_ui()
    
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            config = json.load(f)
        
        shared_path = config["shared_path"]
        
        # Tự động cài thư viện trước khi chạy
        try:
            install_dependencies(shared_path)
            
            # Chạy dự án chính
            main_script = os.path.join(shared_path, "main.py")
            subprocess.run([sys.executable, main_script, "--data_path", shared_path])
        except Exception as e:
            print(f"Có lỗi xảy ra: {e}")
            input("Nhấn Enter để thoát...")