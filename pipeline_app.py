# -*- coding: utf-8 -*-
"""
ANH_THE_PIPELINE_SINGLE_FILE.PY
=================================
Gop toan bo cac module cua he thong xu ly anh the thanh 1 file duy nhat.
Cac module gop: config, core, adapters, engines, UI.
"""

import os
import sys
import abc
import json
import math
import time
import shutil
import threading
import platform
import tempfile
import string
import ctypes
import io
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image, ImageOps, ImageTk, ImageCms
import numpy as np
import cv2

try:
    import mediapipe as mp
except Exception:
    mp = None

try:
    import rembg
except Exception:
    rembg = None
try:
    import sys as _sys
    import os as _os
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from shared.ai_enhance_adapter import (
        GFPGANAdapter, RealESRGANAdapter, CodeFormerAdapter,
        DeOldifyAdapter, ImageUtilsAdapter,
        get_adapter, pick_face_restorer,
    )
    _HAS_AI_ADAPTERS = True
except Exception as _e:
    _HAS_AI_ADAPTERS = False
    print("CẢNH BÁO: shared/ai_enhance_adapter.py chưa có hoặc thiếu thư viện:", _e)


# ============================================================
# CONFIG / UTILITIES
# ============================================================

"""Hằng số và tiện ích dùng chung cho toàn bộ UI."""

# ------------------------------------------------------------------
# Đường dẫn cấu hình
# ------------------------------------------------------------------
PORTRAIT_CONFIG_FILE = os.path.join(os.path.expanduser("~"), "chinh_anh_config.json")
DEFAULT_SAVE_DIR = os.path.join(os.path.expanduser("~"), "ANHTHE")
DEFAULT_BACKUP_DIR = os.path.join(os.path.expanduser("~"), "ANHTHE_Backup")
LAYOUT_CONFIG_FILE = os.path.join(os.path.expanduser("~"), "xepanhthe_config.json")


# ------------------------------------------------------------------
# Cấu hình chân dung
# ------------------------------------------------------------------
def load_portrait_config():
    cfg = {"save_dir": DEFAULT_SAVE_DIR, "backup_dir": DEFAULT_BACKUP_DIR}
    if os.path.exists(PORTRAIT_CONFIG_FILE):
        try:
            with open(PORTRAIT_CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg


def save_portrait_config(cfg):
    try:
        with open(PORTRAIT_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ------------------------------------------------------------------
# Cấu hình xếp ảnh
# ------------------------------------------------------------------
def load_layout_config():
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(LAYOUT_CONFIG_FILE):
        try:
            with open(LAYOUT_CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg


def save_layout_config(cfg):
    try:
        with open(LAYOUT_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ------------------------------------------------------------------
# Tiện ích OS / Backup
# ------------------------------------------------------------------
def get_drives():
    import string
    drives = []
    if os.name == "nt":
        try:
            import ctypes
            bitmask = ctypes.windll.kernel32.GetLogicalDrives()
            for letter in string.ascii_uppercase:
                if bitmask & 1:
                    drives.append("%s:/" % letter)
                bitmask >>= 1
        except Exception:
            drives = ["C:/"]
    else:
        drives = ["/"]
    return drives


def list_backups(backup_dir):
    if not os.path.isdir(backup_dir):
        return []
    exts = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp")
    files = [f for f in os.listdir(backup_dir) if f.lower().endswith(exts)]
    files.sort(key=lambda f: os.path.getmtime(os.path.join(backup_dir, f)), reverse=True)
    return files


def backup_original_file(src_path, backup_dir):
    os.makedirs(backup_dir, exist_ok=True)
    base = os.path.basename(src_path)
    name, ext = os.path.splitext(base)
    dest = os.path.join(backup_dir, base)
    i = 1
    while os.path.exists(dest):
        dest = os.path.join(backup_dir, "%s_%d%s" % (name, i, ext))
        i += 1
    shutil.copy2(src_path, dest)
    return dest


def backup_image_object(pil_image, filename, backup_dir):
    os.makedirs(backup_dir, exist_ok=True)
    name, ext = os.path.splitext(filename)
    if not ext:
        ext = ".jpg"
    dest = os.path.join(backup_dir, name + ext)
    i = 1
    while os.path.exists(dest):
        dest = os.path.join(backup_dir, "%s_%d%s" % (name, i, ext))
        i += 1
    kwargs = {"quality": 95}
    if _SRGB_ICC_BYTES:
        kwargs["icc_profile"] = _SRGB_ICC_BYTES
    pil_image.convert("RGB").save(dest, **kwargs)
    return dest

# ============================================================
# CORE PORTS (INTERFACES)
# ============================================================

# -*- coding: utf-8 -*-
"""
CORE_PORTS.PY - Cac "cong" (interface) ma Engine DINH NGHIA nhung KHONG
tu trien khai. Adapter cam vao cong nay TU BEN NGOAI.

Day la co che DUY NHAT cho phep cac Adapter tham gia vao buoc xu ly ma
KHONG vi pham nguyen tac "Engine khong biet Adapter cu the" (muc 7): Engine
chi biet HINH DANG BackgroundRemovalPort, khong biet AI dang trien khai
no (rembg? AI khac trong tuong lai?). Dispatcher la noi QUYET
DINH gan Adapter nao vao cong nay cho tung Request - Engine khong tu
quyet dinh, khong tu import adapter nao ca.
"""

from abc import ABC, abstractmethod


class BackgroundRemovalPort(ABC):
    """Hop dong tach nen. Bat ky Adapter nao (rembg, hay 1 AI
    khac sau nay) muon tham gia buoc tach nen deu phai trien khai DUNG
    interface nay - khong hon khong kem. Portrait Engine chi biet toi
    day, khong import bat ky adapter cu the nao."""

    @abstractmethod
    def remove_background(self, pil_image):
        """Nhan PIL Image RGB, tra ve PIL Image RGBA (nen da trong suot)."""
        raise NotImplementedError

    @abstractmethod
    def is_available(self):
        """Tra ve True/False - Dispatcher dung de tu chon Adapter kha
        dung, KHONG lien quan gi den Engine."""
        raise NotImplementedError

# ============================================================
# CORE CONTEXT
# ============================================================

# -*- coding: utf-8 -*-
"""
CORE_CONTEXT.PY - Cac doi tuong du lieu dung xuyen suot he thong
====================================================================
Day la tang DUY NHAT dinh nghia HINH DANG du lieu di qua toan bo he
thong. Khong Engine nao duoc nhan UI Object /
Window - CHI duoc nhan Context (muc 10 cua ban dac ta muctieu.md).

    Request/Response = hinh dang du lieu ADAPTER <-> DISPATCHER (muc 4,5)
    Context           = hinh dang du lieu DISPATCHER <-> PIPELINE <-> ENGINE (muc 10)

File nay KHONG import bat ky thu vien UI/rembg nao - chi la
dataclass thuan tuy, dung duoc o moi tang.
"""

from dataclasses import dataclass, field
from typing import Any, Optional, Dict, List


@dataclass
class Request:
    """Adapter tao 1 Request va gui cho Dispatcher.dispatch(). Day la
    DIEM VAO DUY NHAT hop le de mot Host tuong tac voi Platform."""
    action: str                              # vd "portrait.process", "portrait.layout.export"
    image: Optional[Any] = None              # PIL.Image hoac None
    options: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Response:
    """Dispatcher tra ve Response cho Adapter. Adapter CHI duoc doc du
    lieu tu Response, khong duoc suy dien them nghiep vu tu no."""
    success: bool
    output: Optional[Any] = None             # PortraitImage / Canvas / ExportResult / list
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Context:
    """Doi tuong DUY NHAT duoc truyen giua cac buoc trong 1 Pipeline
    (muc 10). Moi Engine CHI nhan/tra ve Context - khong nhan gi khac."""
    image: Optional[Any] = None              # PIL.Image dang duoc xu ly
    preset: Optional[Dict[str, Any]] = None
    paper: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    project: Optional[str] = None
    session: Optional[str] = None
    options: Dict[str, Any] = field(default_factory=dict)
    cache: Dict[str, Any] = field(default_factory=dict)
    temp_result: Optional[Any] = None        # ket qua Engine truoc de lai cho Engine sau


# ---------------------------------------------------------------------
# Cac kieu OUTPUT ma Engine duoc phep tra ve (muc 11) - CHI LA DU LIEU,
# khong phai file. Chi Export Engine moi duoc bien chung thanh file that.
# ---------------------------------------------------------------------

@dataclass
class PortraitImage:
    """Output cua Portrait Engine."""
    image: Any                               # PIL.Image RGB da xu ly xong
    eyes: Optional[tuple] = None             # (lx,ly,rx,ry) ti le 0..1 - de debug/audit
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Canvas:
    """Output cua Layout Engine."""
    image: Any                               # PIL.Image RGB (to in da xep)
    last_y: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ExportResult:
    """Output cua Export Engine - noi DUY NHAT tra ve duong dan file that
    da duoc ghi ra dia."""
    path: str
    format: str = "jpg"
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BatchItemResult:
    """1 phan tu trong ket qua xu ly hang loat (list[BatchItemResult])."""
    source: str                              # ten file / dinh danh nguon
    success: bool
    output: Optional[Any] = None
    error: Optional[str] = None

# ============================================================
# IMAGE NORMALIZER
# ============================================================


def apply_icc_profile(image):
    """Chuyển đổi ICC profile về sRGB để màu hiển thị chuẩn.
    Nếu ảnh có embedded ICC profile (Adobe RGB, ProPhoto...), chuyển
    về sRGB để toàn bộ pipeline + Tkinter preview không bị lệch màu.
    """
    try:
        from PIL import ImageCms
        if "icc_profile" in image.info:
            icc = image.info["icc_profile"]
            src_profile = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            srgb_profile = ImageCms.createProfile("sRGB")
            image = ImageCms.profileToProfile(image, src_profile, srgb_profile, outputMode="RGB")
    except Exception:
        pass
    return image


def normalize(image):
    """
    Chuẩn hóa ảnh đầu vào cho toàn bộ pipeline.
    """
    if image is None:
        return None

    if not isinstance(image, Image.Image):
        raise TypeError("Context.image phải là PIL.Image.Image")

    image = ImageOps.exif_transpose(image)
    image = apply_icc_profile(image)

    return image

# -*- coding: utf-8 -*-
# ============================================================
# ADAPTER - REMBG
# ============================================================

# -*- coding: utf-8 -*-
"""
ADAPTER_REMBG.PY
===================
Trien khai BackgroundRemovalPort (core_ports.py) bang thu vien rembg
(AI mo, chay hoan toan tren may).

Day la 1 ADAPTER, KHONG PHAI Engine - no nam NGOAI engine_portrait.py.
Portrait Engine khong he biet class nay ton tai; no chi biet interface
BackgroundRemovalPort. Dispatcher la noi duy nhat import va khoi tao
class nay.
"""



class RembgAdapter(BackgroundRemovalPort):
    name = "rembg"
    _session = None

    def is_available(self):
        try:
            import rembg  # noqa: F401
            return True
        except Exception:
            return False

    def remove_background(self, pil_image):
        from rembg import remove, new_session
        if RembgAdapter._session is None:
            RembgAdapter._session = new_session("u2net")
        out = remove(pil_image.convert("RGB"), session=RembgAdapter._session)
        return out.convert("RGBA")


# ============================================================
# ADAPTER - PHOTOSHOP JSX (khong can pywin32, chi can Windows Script Host)
# ============================================================
"""
ADAPTER_PHOTOSHOP_JSX.PY
=========================
Trien khai BackgroundRemovalPort bang cach goi Photoshop qua JSX
thong qua VBScript (WScript.Shell + COM). Khong can cai pywin32,
khong can pythoncom - chi can Windows co san WScript.

Cach hoat dong:
1. Tao file PNG input tam
2. Tao file JSX tam chua lenh tach nen (removeBackground / autoCutout)
3. Tao file VBS tam goi CreateObject("Photoshop.Application").DoJavaScriptFile
4. Chay VBS qua cscript.exe (khong hien console)
5. Doi file output xuat hien (polling, timeout 120s)
6. Doc ket qua, tra ve PIL Image RGBA
"""

class PhotoshopJsxAdapter(BackgroundRemovalPort):
    name = "photoshop_jsx"

    def is_available(self):
        return self._find_photoshop_exe() is not None

    def _find_photoshop_exe(self):
        import glob
        for base in [os.environ.get("ProgramFiles", "C:/Program Files"),
                     os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")]:
            for path in glob.glob(base + "/Adobe/Adobe Photoshop */Photoshop.exe"):
                return path
        return None

    def remove_background(self, pil_image):
        import tempfile
        import subprocess
        import time

        ps_exe = self._find_photoshop_exe()
        if not ps_exe:
            raise RuntimeError("Khong tim thay Photoshop.exe. Hay chac chan Photoshop da duoc cai dat.")

        tmp_in = tempfile.mktemp(suffix=".png")
        tmp_out = tempfile.mktemp(suffix=".png")
        tmp_jsx = tempfile.mktemp(suffix=".jsx")
        tmp_vbs = tempfile.mktemp(suffix=".vbs")

        pil_image.convert("RGB").save(tmp_in)

        jsx = (
            '#target photoshop\n'
            'var doc = app.open(new File("%s"));\n'
            'if (doc.activeLayer.isBackgroundLayer) doc.activeLayer.name = "Layer 0";\n'
            'try {\n'
            '    executeAction(stringIDToTypeID("removeBackground"), undefined, DialogModes.NO);\n'
            '} catch(e) {\n'
            '    try {\n'
            '        executeAction(stringIDToTypeID("autoCutout"), undefined, DialogModes.NO);\n'
            '        doc.selection.invert(); doc.selection.clear(); doc.selection.deselect();\n'
            '    } catch(err) {}\n'
            '}\n'
            'var f = new File("%s");\n'
            'var opt = new PNGSaveOptions();\n'
            'doc.saveAs(f, opt, true);\n'
            'doc.close(SaveOptions.DONOTSAVECHANGES);\n'
        ) % (tmp_in.replace("\\", "/"), tmp_out.replace("\\", "/"))

        with open(tmp_jsx, "w", encoding="utf-8-sig") as fjsx:
            fjsx.write(jsx)

        vbs = (
            'Set app = CreateObject("Photoshop.Application")\n'
            'app.DoJavaScriptFile "%s"\n'
        ) % tmp_jsx.replace("\\", "/")

        with open(tmp_vbs, "w", encoding="utf-8") as fvbs:
            fvbs.write(vbs)

        # Chay VBS qua cscript (khong hien console)
        subprocess.Popen(
            ["cscript.exe", "//B", "//Nologo", tmp_vbs],
            shell=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        # Doi file output xuat hien
        timeout = 120
        waited = 0
        while not os.path.exists(tmp_out) and waited < timeout:
            time.sleep(0.5)
            waited += 0.5

        if not os.path.exists(tmp_out):
            raise RuntimeError("Photoshop khong xuat duoc file ket qua (timeout %ds). Hay chac chan Photoshop dang mo va khong bi treo." % timeout)

        result = normalize(Image.open(tmp_out)).convert("RGBA")

        for p in (tmp_in, tmp_out, tmp_jsx, tmp_vbs):
            try:
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass

        return result

def open_in_photoshop(path):
    """Mo file anh trong Photoshop, khong phu thuoc Python COM."""
    import tempfile
    import subprocess
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    ps_exe = None
    import glob
    for base in [os.environ.get("ProgramFiles", "C:/Program Files"),
                 os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")]:
        for p in glob.glob(base + "/Adobe/Adobe Photoshop */Photoshop.exe"):
            ps_exe = p
            break
        if ps_exe:
            break
    if not ps_exe:
        raise RuntimeError("Khong tim thay Photoshop.exe")
    tmp_jsx = tempfile.mktemp(suffix=".jsx")
    with open(tmp_jsx, "w", encoding="utf-8-sig") as f:
        f.write('var f = new File("%s"); app.open(f);' % path.replace("\\", "/"))
    subprocess.Popen(
        [ps_exe, tmp_jsx],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )


class PhotoshopHostAdapter(BackgroundRemovalPort):
    """
    Trien khai Photoshop host thong qua COM (pythoncom). Yeu cau pywin32.
    """
    name = "photoshop_host"

    def is_available(self):
        try:
            import pythoncom
            import win32com.client
            ps = win32com.client.Dispatch("Photoshop.Application")
            return ps is not None
        except Exception:
            return False

    def _get_active_doc(self):
        import win32com.client
        ps = win32com.client.Dispatch("Photoshop.Application")
        if ps.Documents.Count == 0:
            return None
        return ps.ActiveDocument

    def capture_active_document(self, path=None):
        """
        Chup anh document dang mo trong Photoshop va tra ve PIL Image.
        Neu path duoc cung cap, luu anh tam vao do truoc khi doc.
        """
        import tempfile
        doc = self._get_active_doc()
        if doc is None:
            raise RuntimeError("Khong co document nao dang mo trong Photoshop.")
        tmp = path or tempfile.mktemp(suffix=".png")
        doc.SaveAs(tmp)
        return Image.open(tmp).convert("RGB")

    def remove_background(self, pil_image):
        """
        Khong ho tro remove background tu PIL image. Chi ho tro chup tu Photoshop.
        Tra ve PIL Image RGBA.
        """
        import win32com.client
        doc = self._get_active_doc()
        if doc is None:
            raise RuntimeError("Khong co document nao dang mo trong Photoshop.")
        try:
            doc.ActiveLayer.ApplyAutoCutout()
        except Exception:
            pass
        tmp = tempfile.mktemp(suffix=".png")
        doc.SaveAs(tmp)
        return Image.open(tmp).convert("RGBA")

    def open_result(self, pil_image):
        """
        Mo ket qua (PIL Image) trong Photoshop nhu document moi.
        """
        import tempfile
        import subprocess
        import glob
        tmp = tempfile.mktemp(suffix=".png")
        pil_image.save(tmp)
        ps_exe = None
        for base in [os.environ.get("ProgramFiles", "C:/Program Files"),
                     os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")]:
            for p in glob.glob(base + "/Adobe/Adobe Photoshop */Photoshop.exe"):
                ps_exe = p
                break
            if ps_exe:
                break
        if not ps_exe:
            raise RuntimeError("Khong tim thay Photoshop.exe")
        subprocess.Popen([ps_exe, tmp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ============================================================
# JSX MODULE SYSTEM
# ============================================================

class JsxAction(object):
    """Dai dien cho 1 hanh dong JSX cu the trong thu muc chung."""
    def __init__(self, name, path, description="", input_type="from_system",
                 output_type="to_system", ps_version_hint=""):
        self.name = name
        self.path = path
        self.description = description
        self.input_type = input_type      # "from_system" | "from_ps" | "none"
        self.output_type = output_type    # "to_system" | "to_ps" | "none"
        self.ps_version_hint = ps_version_hint
        self._available = None

    @property
    def available(self):
        if self._available is None:
            self._available = os.path.exists(self.path)
        return self._available


class JsxRegistry(object):
    """Quan ly cac JSX file tu dong quet tu thu muc Presets/Scripts
    cua Photoshop (va cac thu muc con). Ho tro cache de khoi dong nhanh."""

    CACHE_FILE_NAME = "jsx_registry_cache.json"

    def __init__(self, extra_dirs=None):
        self._actions = {}
        self._script_dirs = []  # Danh sach thu muc Scripts da tim thay
        self._extra_dirs = extra_dirs or []
        self._cache_path = os.path.join(
            os.path.expanduser("~"), ".photo_anh_hong", self.CACHE_FILE_NAME
        )
        self._load_from_cache()
        self.refresh()  # Quet lai ngay khi khoi tao

    # ------------------------------------------------------------------
    # Discovery
    # ------------------------------------------------------------------
    def _discover_photoshop_scripts_dirs(self):
        """Tim tat ca thu muc Presets/Scripts cua cac ban Photoshop da cai."""
        import glob
        found = []
        for base in [os.environ.get("ProgramFiles", "C:/Program Files"),
                     os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")]:
            for ps_path in glob.glob(base + "/Adobe/Adobe Photoshop *"):
                scripts_dir = os.path.join(ps_path, "Presets", "Scripts")
                if os.path.isdir(scripts_dir):
                    found.append(scripts_dir)
        return found

    # ------------------------------------------------------------------
    # Scanning
    # ------------------------------------------------------------------
    def refresh(self):
        """Quet lai toan bo thu muc Scripts (de quy) va cap nhat danh sach."""
        self._actions.clear()
        self._script_dirs = self._discover_photoshop_scripts_dirs()

        # Quet tung thu muc Scripts + thu muc con ben trong
        for d in self._script_dirs + self._extra_dirs:
            if os.path.isdir(d):
                self._scan_dir_recursive(d)

        # Luu cache
        self._save_to_cache()

    def _scan_dir_recursive(self, root_dir):
        """De quy quet JSX trong thu muc va cac thu muc con."""
        for dirpath, _dirnames, filenames in os.walk(root_dir):
            for fname in filenames:
                if fname.lower().endswith(".jsx"):
                    path = os.path.join(dirpath, fname)
                    # Ten duy nhat: dung ten file + thu muc cha ngan
                    name = self._make_unique_name(path, root_dir)
                    desc, in_type, out_type, ver_hint = self._parse_meta(path)
                    self._actions[name] = JsxAction(
                        name, path, desc, in_type, out_type, ver_hint
                    )

    def _make_unique_name(self, path, root_dir):
        """Tao ten duy nhat tu duong dan: vi du 'Effects/StarGlow.jsx' -> 'Effects_StarGlow'."""
        rel = os.path.relpath(path, root_dir)
        no_ext = os.path.splitext(rel)[0]
        return no_ext.replace(os.sep, "_").replace(" ", "_")

    def _parse_meta(self, path):
        """Doc metadata tu comment dau file JSX."""
        description = ""
        input_type = "from_system"
        output_type = "to_system"
        ps_hint = ""
        try:
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("// @name "):
                        description = line[9:].strip()
                    elif line.startswith("// @input "):
                        input_type = line[10:].strip()
                    elif line.startswith("// @output "):
                        output_type = line[11:].strip()
                    elif line.startswith("// @ps "):
                        ps_hint = line[7:].strip()
                    elif not line.startswith("//"):
                        break
        except Exception:
            pass
        return description, input_type, output_type, ps_hint

    # ------------------------------------------------------------------
    # Cache (JSON)
    # ------------------------------------------------------------------
    def _load_from_cache(self):
        if not os.path.exists(self._cache_path):
            return
        try:
            with open(self._cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for name, info in data.get("actions", {}).items():
                self._actions[name] = JsxAction(
                    name=name,
                    path=info.get("path", ""),
                    description=info.get("description", ""),
                    input_type=info.get("input_type", "from_system"),
                    output_type=info.get("output_type", "to_system"),
                    ps_version_hint=info.get("ps_version_hint", ""),
                )
            self._script_dirs = data.get("script_dirs", [])
        except Exception:
            pass

    def _save_to_cache(self):
        try:
            os.makedirs(os.path.dirname(self._cache_path), exist_ok=True)
            data = {
                "actions": {},
                "script_dirs": self._script_dirs,
            }
            for name, act in self._actions.items():
                data["actions"][name] = {
                    "path": act.path,
                    "description": act.description,
                    "input_type": act.input_type,
                    "output_type": act.output_type,
                    "ps_version_hint": act.ps_version_hint,
                }
            with open(self._cache_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def get(self, name):
        return self._actions.get(name)

    def list_actions(self):
        return list(self._actions.values())

    def list_names(self):
        return list(self._actions.keys())

    def find_by_path_keyword(self, keyword):
        """Tim action co duong dan chua keyword (vi du 'TachNen')."""
        keyword = keyword.lower()
        return [a for a in self._actions.values() if keyword in a.path.lower()]

    @property
    def script_dirs(self):
        return list(self._script_dirs)


class JsxExecutor(object):
    """Thuc thi cac JSX, quan ly vong doi Photoshop."""

    def __init__(self, registry=None):
        self.registry = registry or JsxRegistry()
        self._ps_exe = None
        self._find_photoshop()

    def _find_photoshop(self):
        import glob
        for base in [os.environ.get("ProgramFiles", "C:/Program Files"),
                     os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")]:
            for path in glob.glob(base + "/Adobe/Adobe Photoshop */Photoshop.exe"):
                self._ps_exe = path
                return
        self._ps_exe = None

    def is_photoshop_running(self):
        try:
            import win32com.client
            ps = win32com.client.Dispatch("Photoshop.Application")
            return ps is not None
        except Exception:
            return False

    def ensure_photoshop(self, timeout=30):
        """Dam bao Photoshop da mo. Neu chua, tu dong khoi dong."""
        if self.is_photoshop_running():
            return True
        if not self._ps_exe:
            raise RuntimeError("Khong tim thay Photoshop.exe.")
        subprocess.Popen(
            [self._ps_exe],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        # Doi Photoshop khoi dong
        waited = 0
        while not self.is_photoshop_running() and waited < timeout:
            time.sleep(1)
            waited += 1
        return self.is_photoshop_running()

    def execute(self, action_name, input_image=None, output_path=None, params=None):
        """
        Thuc thi 1 JSX action.

        - Neu action.input_type == "from_system": luu input_image ra file temp,
          truyen duong dan vao JSX qua bien PIPELINE_INPUT.
        - Neu action.input_type == "from_ps": dung document dang mo trong Photoshop.
        - Neu action.output_type == "to_system": doi file PIPELINE_OUTPUT xuat hien
          va tra ve PIL Image.
        - Neu action.output_type == "to_ps": khong doi file, chi chay JSX trong PS.
        - Neu action.output_type == "none": khong doi file, khong tra ve anh.

        params: dict tham so bo sung, duoc truyen vao JSX qua cac bien
        PIPELINE_<KEY_UPPER>.
        """
        action = self.registry.get(action_name)
        if not action:
            raise RuntimeError("Khong tim thay JSX action: '%s'" % action_name)
        if not action.available:
            raise RuntimeError("JSX file khong ton tai: %s" % action.path)

        if not self.ensure_photoshop():
            raise RuntimeError("Khong the mo Photoshop.")

        tmp_in = None
        tmp_out = None
        tmp_wrapper = None

        try:
            # Chuan bi input
            if action.input_type == "from_system" and input_image is not None:
                tmp_in = tempfile.mktemp(suffix=".png")
                input_image.save(tmp_in)

            # Chuan bi output
            if action.output_type == "to_system":
                if output_path:
                    tmp_out = output_path
                else:
                    tmp_out = tempfile.mktemp(suffix=".png")

            # Tao wrapper JSX
            wrapper = self._build_wrapper(action, tmp_in, tmp_out, params)
            tmp_wrapper = tempfile.mktemp(suffix=".jsx")
            with open(tmp_wrapper, "w", encoding="utf-8-sig") as f:
                f.write(wrapper)

            # Thuc thi
            self._run_jsx_in_photoshop(tmp_wrapper)

            # Doi ket qua
            if action.output_type == "to_system" and tmp_out:
                waited = 0
                timeout = 120
                while not os.path.exists(tmp_out) and waited < timeout:
                    time.sleep(0.5)
                    waited += 0.5
                if os.path.exists(tmp_out):
                    result = Image.open(tmp_out).convert("RGBA")
                    return result
                raise RuntimeError(
                    "JSX action '%s' khong xuat duoc file ket qua (timeout %ds)."
                    % (action_name, timeout)
                )

        finally:
            # Cleanup temp files (tru output_path duoc truyen ro rang)
            for p in (tmp_wrapper, tmp_in):
                try:
                    if p and os.path.exists(p) and p != output_path:
                        os.remove(p)
                except Exception:
                    pass

        return None

    def execute_chain(self, action_names, input_image=None, params=None):
        """Chay nhieu JSX action lien tiep, ket qua cua action truoc
        lam input cho action sau."""
        if isinstance(action_names, str):
            action_names = [action_names]
        result = input_image
        for name in action_names:
            result = self.execute(name, input_image=result, params=params)
        return result

    def _build_wrapper(self, action, tmp_in, tmp_out, params):
        """Tao wrapper JSX dat bien moi truong roi goi action chinh."""
        lines = ["#target photoshop", ""]

        if tmp_in:
            lines.append('var PIPELINE_INPUT = "%s";' % tmp_in.replace("\\", "/"))
        else:
            lines.append('var PIPELINE_INPUT = null;')

        if tmp_out:
            lines.append('var PIPELINE_OUTPUT = "%s";' % tmp_out.replace("\\", "/"))
        else:
            lines.append('var PIPELINE_OUTPUT = null;')

        if params:
            for k, v in params.items():
                key = k.upper()
                if isinstance(v, str):
                    lines.append('var PIPELINE_%s = "%s";'
                                 % (key, str(v).replace("\\", "/")))
                elif isinstance(v, bool):
                    lines.append('var PIPELINE_%s = %s;'
                                 % (key, "true" if v else "false"))
                elif isinstance(v, (int, float)):
                    lines.append('var PIPELINE_%s = %s;' % (key, v))
                else:
                    lines.append('var PIPELINE_%s = "%s";'
                                 % (key, str(v).replace("\\", "/")))

        lines.append('')
        # Goi action chinh
        lines.append('$.evalFile(new File("%s"));'
                     % action.path.replace("\\", "/"))

        return '\n'.join(lines)

    def _run_jsx_in_photoshop(self, jsx_path):
        """Chay JSX trong Photoshop bang VBS wrapper."""
        tmp_vbs = tempfile.mktemp(suffix=".vbs")
        vbs = (
            'Set app = CreateObject("Photoshop.Application")\n'
            'app.DoJavaScriptFile "%s"\n'
        ) % jsx_path.replace("\\", "/")
        with open(tmp_vbs, "w", encoding="utf-8") as fvbs:
            fvbs.write(vbs)

        subprocess.Popen(
            ["cscript.exe", "//B", "//Nologo", tmp_vbs],
            shell=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        # Xoa VBS sau 15s (du thoi gian cho cscript doc no)
        def _cleanup_vbs(path):
            try:
                if os.path.exists(path):
                    os.remove(path)
            except Exception:
                pass
        threading.Timer(15.0, _cleanup_vbs, args=(tmp_vbs,)).start()


# ============================================================
# ADAPTER - FILESYSTEM
# ============================================================


# ------------------------------------------------------------------
# FileSystem Adapter (inline - missing from uploads)
# ------------------------------------------------------------------
class FileSystemAdapter(object):
    """Adapter to process image folders through the dispatcher."""
    def __init__(self, dispatcher):
        self.dispatcher = dispatcher

    def process_folder(self, folder, action, options, progress_cb=None):
        exts = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp")
        files = [f for f in os.listdir(folder) if f.lower().endswith(exts)]
        files.sort()
        results = []
        for i, fname in enumerate(files):
            path = os.path.join(folder, fname)
            try:
                img = Image.open(path)
                img = normalize(img).convert("RGB")
            except Exception as e:
                results.append(Response(success=False, error=str(e), output=None, source=fname))
                continue
            req = Request(action=action, image=img, options=dict(options, source_name=fname))
            resp = self.dispatcher.dispatch(req)
            results.append(resp)
            if progress_cb:
                progress_cb(i, len(files), fname)
        return results


# ============================================================
# ENGINE - PORTRAIT
# ============================================================

# -*- coding: utf-8 -*-
"""
ENGINE_PORTRAIT.PY - PORTRAIT ENGINE
=======================================
Engine boundary (muc 8 cua muctieu.md):
    DUOC PHEP  : detect face, detect eye, align, rotate, crop, resize,
                 remove background, fill, replace background
    KHONG DUOC : save PSD, hien thi GUI, chon file

File nay TUYET DOI KHONG import tkinter, khong
doc file tu duong dan nguoi dung chon - CHI nhan Context.image (da la
PIL.Image co san trong bo nho) va tra ve Context moi voi
Context.temp_result = PortraitImage.

Viec tach nen KHONG duoc thuc hien truc tiep o day
- Engine chi goi qua BackgroundRemovalPort (core_ports.py) duoc Dispatcher
bom vao qua tham so bg_remover. Engine khong biet adapter nao dang dung.
"""



try:
    import numpy as np
    HAS_NUMPY = True
except Exception:
    HAS_NUMPY = False

try:
    import cv2
    HAS_CV2 = True
except Exception:
    HAS_CV2 = False


# ---------------------------------------------------------------------
# 1. KHO ANH THE MAC DINH
# ---------------------------------------------------------------------

SPEC_DEFAULT = {
    "13x18":              {"w": 1500, "h": 2126, "dist": 0.20, "y": 0.67},
    "(4x6) pho thong":    {"w": 472,  "h": 709,  "dist": 0.20, "y": 0.67},
    "VN Passport (4x6)":  {"w": 1200, "h": 1800, "dist": 0.25, "y": 0.62},
    "MY (5x5)":           {"w": 1200, "h": 1200, "dist": 0.25, "y": 0.48},
    "CHAU AU (3.5x4.5)":  {"w": 1050, "h": 1350, "dist": 0.25, "y": 0.55},
    "China Visa":         {"w": 990,  "h": 1440, "dist": 0.25, "y": 0.60},
    "Korea Visa":         {"w": 1050, "h": 1350, "dist": 0.25, "y": 0.58},
    "Taiwan Visa":        {"w": 1050, "h": 1350, "dist": 0.25, "y": 0.65},
    "AN DO Visa (5x5)":   {"w": 1500, "h": 1500, "dist": 0.25, "y": 0.50},
    "Canada Visa (5x7)":  {"w": 1500, "h": 2100, "dist": 0.25, "y": 0.58},
}

def try_parse_size(text, dpi):
    try:
        text = text.lower().strip()
        if "x" in text:
            w, h = text.split("x")
            w_px = int((float(w) / 2.54) * dpi)
            h_px = int((float(h) / 2.54) * dpi)
            return {"w": w_px, "h": h_px}
    except Exception:
        pass
    return None

# ---------------------------------------------------------------------
# 2. DO TIM MAT (MediaPipe) - thuan thuat toan, khong UI
# ---------------------------------------------------------------------

_face_mesh_ns = None

def _get_face_mesh_ns():
    """
    CANH BAO TUONG THICH: mediapipe tu ~0.10.20 tro len da bo API
    "solutions" cu. Da test: mediapipe==0.10.14 con dung duoc, 0.10.33 thi
    KHONG. Ghim dung "mediapipe==0.10.14" khi cai dat.
    """
    global _face_mesh_ns
    if _face_mesh_ns is None:
        import mediapipe as mp
        if not hasattr(mp, "solutions"):
            raise RuntimeError(
                "Ban mediapipe dang cai (%s) da bo API 'solutions' cu. Hay "
                'cai: pip install "mediapipe==0.10.14"'
                % getattr(mp, "__version__", "?")
            )
        _face_mesh_ns = mp.solutions.face_mesh
    return _face_mesh_ns

def detect_eyes(pil_image):
    """Tra ve (lx,ly,rx,ry) ti le 0..1, hoac None neu khong thay mat."""
    if not HAS_NUMPY:
        raise RuntimeError("Can cai numpy: pip install numpy")
    face_mesh_ns = _get_face_mesh_ns()
    frame = np.array(pil_image.convert("RGB"))
    with face_mesh_ns.FaceMesh(static_image_mode=True, refine_landmarks=True) as det:
        res = det.process(frame)
        if not res.multi_face_landmarks:
            return None
        land = res.multi_face_landmarks[0].landmark
        return (land[468].x, land[468].y, land[473].x, land[473].y)

# ---------------------------------------------------------------------
# 3. CANH MAT + XOAY + SCALE + CROP (thuan Pillow)
# ---------------------------------------------------------------------

def align_crop_by_eyes(pil_image, eyes_ratio, target_w, target_h, eye_dist_pc, eye_top_pc):
    lx, ly, rx, ry = eyes_ratio
    w, h = pil_image.size
    x1, y1 = lx * w, ly * h
    x2, y2 = rx * w, ry * h

    mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    cur_dist = math.hypot(x2 - x1, y2 - y1)
    if cur_dist <= 0:
        raise RuntimeError("Khoang cach 2 mat = 0, du lieu diem mat khong hop le.")
    angle_deg = math.degrees(math.atan2(y2 - y1, x2 - x1))

    target_w = int(round(target_w))
    target_h = int(round(target_h))
    target_dist = target_w * eye_dist_pc
    target_mx = target_w / 2.0
    target_my = target_h * eye_top_pc
    scale = target_dist / cur_dist

    theta = math.radians(angle_deg)
    inv_scale = 1.0 / scale
    cos_t, sin_t = math.cos(theta), math.sin(theta)

    a = inv_scale * cos_t
    b = -inv_scale * sin_t
    d = inv_scale * sin_t
    e = inv_scale * cos_t
    c = mx - a * target_mx - b * target_my
    f = my - d * target_mx - e * target_my

    src_rgba = pil_image.convert("RGBA")
    return src_rgba.transform(
        (target_w, target_h), Image.AFFINE, (a, b, c, d, e, f),
        resample=Image.BICUBIC, fillcolor=(0, 0, 0, 0)
    )

def fill_transparent_regions(rgba_img):
    if not HAS_NUMPY:
        return rgba_img.convert("RGB")

    alpha = np.array(rgba_img.split()[-1])
    if (alpha == 0).sum() == 0:
        return rgba_img.convert("RGB")

    orig_rgb = rgba_img.convert("RGB")
    valid_mask_img = Image.fromarray((alpha > 0).astype("uint8") * 255)

    if HAS_CV2:
        rgb_arr = np.array(orig_rgb)
        fill_mask = np.where(alpha == 0, 255, 0).astype("uint8")
        bgr = cv2.cvtColor(rgb_arr, cv2.COLOR_RGB2BGR)
        filled_bgr = cv2.inpaint(bgr, fill_mask, 5, cv2.INPAINT_TELEA)
        filled_rgb = cv2.cvtColor(filled_bgr, cv2.COLOR_BGR2RGB)
        filled_img = Image.fromarray(filled_rgb, "RGB")
    else:
        rgb_arr = np.array(orig_rgb)
        valid = alpha > 0
        avg = tuple(rgb_arr[valid].mean(axis=0).astype(int)) if valid.any() else (128, 128, 128)
        filled_img = Image.new("RGB", rgba_img.size, avg)

    return Image.composite(orig_rgb, filled_img, valid_mask_img)

def composite_background(rgba_cutout, bg_type=0, hex_color="2772D0"):
    if bg_type == 0:
        color = (255, 255, 255)
    elif bg_type == 1:
        color = (39, 114, 208)
    else:
        hexs = hex_color.replace("#", "")
        try:
            color = tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))
        except Exception:
            color = (39, 114, 208)
    bg = Image.new("RGB", rgba_cutout.size, color)
    bg.paste(rgba_cutout, (0, 0), rgba_cutout)
    return bg

# ---------------------------------------------------------------------
# 4. ENTRYPOINT CUA ENGINE - CHU KY CHUAN cho moi Engine trong he thong:
#       run(context: Context, **kwargs) -> Context
#    Dispatcher goi ham nay, khong ai khac duoc goi truc tiep (muc 5, 14).
# ---------------------------------------------------------------------

def portrait_engine_run(context: Context, bg_remover=None, **kwargs) -> Context:
    """
    Doc tu context.image + context.options, ghi ket qua vao
    context.temp_result = PortraitImage(...).

    context.options can co:
        spec (dict {"w","h"}), eye_dist_pc, eye_top_pc,
        do_cutout (bool), bg_type (int), hex_color (str)

    bg_remover: 1 doi tuong tuan thu BackgroundRemovalPort, DO DISPATCHER
    BOM VAO - Engine khong tu tao, khong tu chon.
    """
    if context.image is None:
        raise RuntimeError("Portrait Engine: context.image rong - khong co anh de xu ly.")

    opts = context.options
    spec = opts.get("spec") or SPEC_DEFAULT["VN Passport (4x6)"]
    eye_dist_pc = opts.get("eye_dist_pc", 0.25)
    eye_top_pc = opts.get("eye_top_pc", 0.33)
    do_cutout = opts.get("do_cutout", True)
    bg_type = opts.get("bg_type", 0)
    hex_color = opts.get("hex_color", "2772D0")

    img = context.image.convert("RGB")

    eyes = detect_eyes(img)
    if eyes is None:
        raise RuntimeError("AI khong tim thay khuon mat trong anh.")

    cropped_rgba = align_crop_by_eyes(img, eyes, spec["w"], spec["h"], eye_dist_pc, eye_top_pc)
    cropped_rgb = fill_transparent_regions(cropped_rgba)

    if do_cutout:
        if bg_remover is None:
            raise RuntimeError(
                "do_cutout=True nhung khong co bg_remover nao duoc Dispatcher "
                "cung cap (kiem tra options['need_bg_removal'] trong Request)."
            )
        cutout_rgba = bg_remover.remove_background(cropped_rgb)
        final_img = composite_background(cutout_rgba, bg_type, hex_color)
    else:
        final_img = cropped_rgb

    context.temp_result = PortraitImage(image=final_img, eyes=eyes, metadata={"spec": spec})
    context.image = final_img
    return context

# ============================================================
# ENGINE - LAYOUT
# ============================================================

# -*- coding: utf-8 -*-
"""
ENGINE_LAYOUT.PY - LAYOUT ENGINE
===================================
Engine boundary (muc 8 cua muctieu.md):
    DUOC PHEP  : tinh canvas, packing, spacing, duplicate, rotate, render
    KHONG DUOC : detect face, AI, GUI

File nay khong lien quan gi den nhan dien khuon mat/AI - chi nhan 1 anh
(context.image, co the la ket qua tu Portrait Engine hoac anh bat ky) va
mot cong thuc bo cuc, tra ve 1 to in da xep. Khong doc file, khong ghi
file - CHI Context vao, Context ra.
"""

import re

from PIL import ImageDraw

try:
    import cv2
    import numpy as np
    HAS_CV2 = True
except Exception:
    HAS_CV2 = False


# ---------------------------------------------------------------------
# 1. PRESET CONG THUC MAC DINH
# ---------------------------------------------------------------------

DEFAULT_CONFIG = {
    "vungInW": 12.4, "vungInH": 30.5,
    "res": 300,
    "gapY": 0.1974,
    "marginLeft": 0, "marginRight": 0,
    "marginTop": 0, "marginBottom": 0,
}

RAW_PRESETS = {
    "p46D":   {"label": "4x6 3Doc",              "formula": "4*6 | C1L3"},
    "p46":    {"label": "4x6 2Ngang",             "formula": "4*6 | C1G1; C1G3"},
    "p46D34": {"label": "4x6 2Doc + 3x4 2Ngang",  "formula": "4*6; 3*4 | C1L2; C2G3S2"},
    "p4634D": {"label": "4x6 1Ngang + 3x4 2Doc",  "formula": "4*6; 3*4 | C1G1; C2L2"},
    "p3423D": {"label": "3x4 2Ngang + 2x3 2Doc",  "formula": "3*4; 2*3 | C1G1; C2L2; C1G3"},
    "p34D":   {"label": "3x4 4Doc",               "formula": "3*4 | C1L4"},
    "p34":    {"label": "3x4 3Ngang",             "formula": "3*4 | C1G1L2; C1G3"},
    "p23":    {"label": "2x3 4Ngang",             "formula": "2*3 | C1G1L2; C1G3L2"},
    "p23D":   {"label": "2x3 6Doc",               "formula": "2*3 | C1L6"},
    "custom": {"label": "Tuy chinh", "formula": ""},
}

# ---------------------------------------------------------------------
# 2. TRINH DICH CONG THUC
# ---------------------------------------------------------------------

def get_margin_val(s, key):
    m = re.search(key + r"(\d+(?:\.\d+)?)", s)
    return float(m.group(1)) if m else 0.0

def cong_thuc(formula):
    result = {
        "struct": [],
        "extras": {"hasN": False, "hasL": False, "cp": None, "mL": 0, "mR": 0, "mT": 0, "mB": 0},
        "finalW": None, "finalH": None, "pureW": None, "pureH": None,
    }
    if not formula:
        return result

    raw = formula.upper().replace("|", ";")
    raw = re.sub(r"\s+", ";", raw)
    segments = [s for s in raw.split(";") if s]

    size_map = {}
    star_count = 0
    g_map = [0, 90, 180, 270]

    result["extras"]["hasN"] = "N" in raw
    result["extras"]["hasL"] = "L" in raw
    cp_match = re.search(r"CP\d+", raw)
    if cp_match:
        result["extras"]["cp"] = cp_match.group(0)
    result["extras"]["mL"] = get_margin_val(raw, "ML")
    result["extras"]["mR"] = get_margin_val(raw, "MR")
    result["extras"]["mT"] = get_margin_val(raw, "MT")
    result["extras"]["mB"] = get_margin_val(raw, "MB")

    for p in segments:
        v_match = re.match(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", p)
        if v_match:
            result["finalW"] = float(v_match.group(1))
            result["finalH"] = float(v_match.group(2))
            continue
        s_match = re.match(r"(\d+(?:\.\d+)?)\*(\d+(?:\.\d+)?)", p)
        if s_match and "C" not in p:
            star_count += 1
            size_map["C%d" % star_count] = {"w": float(s_match.group(1)), "h": float(s_match.group(2))}
            continue
        c_match = re.search(r"C(\d+)", p)
        if c_match:
            c_id = "C" + c_match.group(1)
            g_m = re.search(r"G(\d+)", p)
            l_m = re.search(r"L(\d+)", p)
            s_m = re.search(r"S(\d+)", p)
            result["struct"].append({
                "cRef": c_id,
                "ang": g_map[int(g_m.group(1))] if g_m and int(g_m.group(1)) < 4 else 0,
                "cols": int(l_m.group(1)) if l_m else 1,
                "split": int(s_m.group(1)) if s_m else 1,
            })

    for itm in result["struct"]:
        ref = itm["cRef"]
        if ref in size_map:
            itm["w"] = size_map[ref]["w"]
            itm["h"] = size_map[ref]["h"]

    if result["finalW"] and result["finalH"]:
        if result["extras"]["hasN"]:
            result["finalW"], result["finalH"] = result["finalH"], result["finalW"]
        if result["extras"]["hasL"]:
            result["finalH"] = 30.5
        result["pureW"] = result["finalW"]
        result["pureH"] = result["finalH"]
        result["finalW"] = result["pureW"] + result["extras"]["mL"] + result["extras"]["mR"]
        result["finalH"] = result["pureH"] + result["extras"]["mT"] + result["extras"]["mB"]

    return result

# ---------------------------------------------------------------------
# 3. HINH HOC & MO PHONG BO CUC
# ---------------------------------------------------------------------

def get_bounding_box(w, h, angle):
    rad = abs(angle) * math.pi / 180
    box_w = w * abs(math.cos(rad)) + h * abs(math.sin(rad))
    box_h = w * abs(math.sin(rad)) + h * abs(math.cos(rad))
    return box_w, box_h

class Monitor(object):
    def __init__(self):
        self.blueprints = {}

    def inspect_layout(self, struct, gap_y, usable_w):
        fp = "|".join("%s-%s-%s-%s-%s" % (i["w"], i["h"], i["ang"], i["cols"], i["split"]) for i in struct)
        fp += "_%s_%s" % (gap_y, usable_w)
        if fp in self.blueprints:
            return self.blueprints[fp]
        data = self.simulate_geometry(struct, gap_y, usable_w)
        self.blueprints[fp] = data
        return data

    def simulate_geometry(self, struct, gap_y, usable_w):
        max_h = 0.0
        offsets = []
        cur_x = 0.0
        total_slots, total_w = 0, 0.0
        boxes = []
        for itm in struct:
            box = get_bounding_box(itm["w"], itm["h"], itm["ang"])
            boxes.append(box)
            total_w += box[0] * itm["cols"]
            total_slots += itm["cols"]
        auto_gap_x = (usable_w - total_w) / (total_slots - 1) if total_slots > 1 else 0
        if auto_gap_x < 0:
            auto_gap_x = 0.1

        for idx, itm in enumerate(struct):
            box_w, box_h = boxes[idx]
            col_h = box_h * itm["split"] + gap_y * (itm["split"] - 1)
            max_h = max(max_h, col_h)
            for c in range(itm["cols"]):
                for r in range(itm["split"]):
                    offsets.append({
                        "dx": cur_x, "dy": r * (box_h + gap_y),
                        "w": itm["w"], "h": itm["h"], "ang": itm["ang"],
                    })
                cur_x += box_w + auto_gap_x
        return {"totalHeight": max_h, "items": offsets}

# ---------------------------------------------------------------------
# 4. XU LY VIEN (xap xi CAF) - CHI dung Pillow/OpenCV
# ---------------------------------------------------------------------

def cm_to_px(cm, res):
    return cm * res / 2.54

def edge_extend_pil(img, new_w, new_h):
    w, h = img.size
    left = (new_w - w) // 2
    right = new_w - w - left
    top = (new_h - h) // 2
    bottom = new_h - h - top

    canvas = Image.new("RGBA", (new_w, new_h))
    canvas.paste(img, (left, top))

    if left > 0:
        strip = img.crop((0, 0, 1, h)).resize((left, h), Image.NEAREST)
        canvas.paste(strip, (0, top))
    if right > 0:
        strip = img.crop((w - 1, 0, w, h)).resize((right, h), Image.NEAREST)
        canvas.paste(strip, (left + w, top))
    if top > 0:
        row = canvas.crop((0, top, new_w, top + 1)).resize((new_w, top), Image.NEAREST)
        canvas.paste(row, (0, 0))
    if bottom > 0:
        row = canvas.crop((0, top + h - 1, new_w, top + h)).resize((new_w, bottom), Image.NEAREST)
        canvas.paste(row, (0, top + h))
    return canvas

def inpaint_extend_cv2(img, new_w, new_h):
    w, h = img.size
    left = (new_w - w) // 2
    top = (new_h - h) // 2

    seeded = edge_extend_pil(img, new_w, new_h)
    seeded_rgb = seeded.convert("RGB")
    arr = np.array(seeded_rgb)

    mask = np.full((new_h, new_w), 255, dtype=np.uint8)
    mask[top:top + h, left:left + w] = 0

    arr_bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
    result_bgr = cv2.inpaint(arr_bgr, mask, 5, cv2.INPAINT_TELEA)
    result_rgb = cv2.cvtColor(result_bgr, cv2.COLOR_BGR2RGB)

    out = Image.fromarray(result_rgb, "RGB").convert("RGBA")
    out.paste(img, (left, top))
    return out

def caf_process(img, tw_cm, th_cm, mode, res):
    w, h = img.size
    if mode == 1:
        side = max(w, h)
        new_w, new_h = side, side
    else:
        tw_px = cm_to_px(tw_cm, res)
        th_px = cm_to_px(th_cm, res)
        r_dst = max(tw_px, th_px) / min(tw_px, th_px)
        is_src_landscape = w > h
        r_dst = r_dst if is_src_landscape else 1 / r_dst
        r_src = w / h
        if r_src > r_dst:
            new_w, new_h = w, int(w / r_dst)
        else:
            new_w, new_h = int(h * r_dst), h
        if mode == 2:
            grown_w = w + (new_w - w) * 0.5
            scale = grown_w / w
            new_w2, new_h2 = int(w * scale), int(h * scale)
            new_w, new_h = max(new_w, new_w2), max(new_h, new_h2)

    if HAS_CV2:
        try:
            return inpaint_extend_cv2(img, new_w, new_h)
        except Exception:
            pass
    return edge_extend_pil(img, new_w, new_h)

def apply_stroke(img, stroke_px, hex_color):
    if stroke_px <= 0:
        return img
    img = img.copy()
    draw = ImageDraw.Draw(img)
    w, h = img.size
    r = int(hex_color[0:2], 16)
    g = int(hex_color[2:4], 16)
    b = int(hex_color[4:6], 16)
    s = min(stroke_px, w // 2, h // 2)
    for i in range(s):
        draw.rectangle([i, i, w - 1 - i, h - 1 - i], outline=(r, g, b, 255))
    return img

def generate_source_id(file_name):
    import os
    name = re.sub(r"\s+", "", os.path.splitext(file_name)[0])
    n = len(name)
    if n >= 5:
        p = n // 4
        res = name[0] + name[p] + name[p * 2] + name[p * 3] + name[n - 1]
    elif n == 4:
        res = name + name[-1]
    elif n == 3:
        res = name[0] + name + name[-1]
    else:
        res = name
        while len(res) < 5:
            res += name[-1] if name else "X"
    return res.upper()

# ---------------------------------------------------------------------
# 5. KHO_PHOI + PUT
# ---------------------------------------------------------------------

class Xepper(object):
    def __init__(self, src_img, source_id, res):
        self.src_img = src_img.convert("RGBA")
        self.source_id = source_id
        self.res = res
        self.kho_phoi = {}
        self.final_cache = {}

    def get_smart_phoi(self, s1, s2, caf_mode):
        t_long, t_short = max(s1, s2), min(s1, s2)
        ratio = round(t_long / t_short, 3)
        key = "M%s_R_%s" % (caf_mode, ratio)
        if key in self.kho_phoi:
            return self.kho_phoi[key]
        w, h = self.src_img.size
        s_ratio = round(max(w, h) / min(w, h), 3)
        if s_ratio == ratio:
            phoi = self.src_img.copy()
        else:
            phoi = caf_process(self.src_img, t_long, t_short, caf_mode, self.res)
        self.kho_phoi[key] = phoi
        return phoi

    def build_final(self, s1, s2, angle, caf_mode, ui):
        identity = "%sx%s_G%s_M%s" % (s1, s2, angle, caf_mode)
        if identity in self.final_cache:
            return self.final_cache[identity]
        phoi = self.get_smart_phoi(s1, s2, caf_mode)
        pw, ph = phoi.size
        is_phoi_landscape = pw > ph
        is_target_landscape = s1 > s2
        img = phoi
        if is_phoi_landscape != is_target_landscape:
            img = img.rotate(90, expand=True)
        target_w_px = int(round(cm_to_px(s1, self.res)))
        target_h_px = int(round(cm_to_px(s2, self.res)))
        img = img.resize((target_w_px, target_h_px), Image.LANCZOS)
        if ui.get("chkStroke"):
            base_side = max(s1, s2)
            img_w_px = base_side * self.res / 2.54
            stroke_px = max(1, round(img_w_px * (ui["strokeW"] / 100.0)))
            img = apply_stroke(img, int(stroke_px), ui["strokeColor"])
        if angle != 0:
            img = img.rotate(-angle, expand=True, resample=Image.BICUBIC)
        self.final_cache[identity] = img
        return img

    def put(self, canvas, s1, s2, angle, caf_mode, target_x_cm, target_y_cm, ui):
        final_img = self.build_final(s1, s2, angle, caf_mode, ui)
        x_px = int(round(cm_to_px(target_x_cm, self.res)))
        y_px = int(round(cm_to_px(target_y_cm, self.res)))
        canvas.paste(final_img, (x_px, y_px), final_img)

# ---------------------------------------------------------------------
# 6. ENTRYPOINT CUA ENGINE - chu ky chuan: run(context, **kwargs) -> context
# ---------------------------------------------------------------------

def layout_engine_run(context: Context, **kwargs) -> Context:
    """
    Doc tu context.image (anh nguon 1 tam, vd ket qua tu Portrait Engine)
    + context.options (bo cuc), ghi ket qua vao
    context.temp_result = Canvas(...).

    context.options can co:
        presets (dict), stroke settings, margins, gapY, res, cafMode,
        base_canvas (PIL.Image co san de "xep tiep vao" - Adapter phai
        TU DOC FILE nay truoc va truyen vao day, Engine KHONG duoc doc
        file), base_last_y (float, vi tri Y da xep truoc do).

    Bo qua bg_remover neu Dispatcher co truyen vao (Layout Engine khong
    can cong tach nen).
    """
    if context.image is None:
        raise RuntimeError("Layout Engine: context.image rong - khong co anh de xep.")

    opts = context.options
    cfg = dict(DEFAULT_CONFIG)
    cfg["vungInW"] = opts.get("vungInW", cfg["vungInW"])
    cfg["vungInH"] = opts.get("vungInH", cfg["vungInH"])
    cfg["marginLeft"] = opts.get("marginLeft", 0)
    cfg["marginRight"] = opts.get("marginRight", 0)
    cfg["marginTop"] = opts.get("marginTop", 0)
    cfg["marginBottom"] = opts.get("marginBottom", 0)
    cfg["gapY"] = opts.get("gapY", cfg["gapY"])
    res = opts.get("res", 300)
    presets = opts.get("presets", {})

    first_preset = None
    for k, item in presets.items():
        if item.get("count", 0) > 0 and item.get("formula"):
            first_preset = item
            break
    if first_preset:
        ct = cong_thuc(first_preset["formula"])
        if ct["pureW"]:
            cfg["vungInW"] = ct["pureW"]
            cfg["vungInH"] = ct["pureH"]
            ex = ct["extras"]
            cfg["marginLeft"] = ex["mL"] or cfg["marginLeft"]
            cfg["marginRight"] = ex["mR"] or cfg["marginRight"]
            cfg["marginTop"] = ex["mT"] or cfg["marginTop"]
            cfg["marginBottom"] = ex["mB"] or cfg["marginBottom"]

    canvas_w_cm = cfg["vungInW"] + cfg["marginLeft"] + cfg["marginRight"]
    canvas_h_cm = cfg["vungInH"] + cfg["marginTop"] + cfg["marginBottom"]
    canvas_w_px = int(round(cm_to_px(canvas_w_cm, res)))
    canvas_h_px = int(round(cm_to_px(canvas_h_cm, res)))

    base_canvas = opts.get("base_canvas")  # PIL.Image, do ADAPTER doc san
    last_y = opts.get("base_last_y", 0.0)
    if base_canvas is not None:
        canvas = base_canvas.convert("RGB")
        if canvas.size != (canvas_w_px, canvas_h_px):
            raise RuntimeError(
                "Kich thuoc canvas co san (%sx%s) khac cau hinh hien tai "
                "(%sx%s px)." % (canvas.size[0], canvas.size[1], canvas_w_px, canvas_h_px)
            )
    else:
        canvas = Image.new("RGB", (canvas_w_px, canvas_h_px), (255, 255, 255))

    source_id = generate_source_id(opts.get("source_name", "anh_chan_dung"))
    xepper = Xepper(context.image, source_id, res)
    monitor = Monitor()

    ui = {
        "chkStroke": opts.get("chkStroke", True),
        "strokeW": opts.get("strokeW", 0.85),
        "strokeColor": opts.get("strokeColor", "686868"),
    }
    caf_mode = opts.get("cafMode", 0)

    for pkey, item in presets.items():
        if item.get("count", 0) > 0 and item.get("formula"):
            ct = cong_thuc(item["formula"])
            if ct["struct"]:
                for _ in range(item["count"]):
                    plan = monitor.inspect_layout(ct["struct"], cfg["gapY"], cfg["vungInW"])
                    for o in plan["items"]:
                        xepper.put(
                            canvas, o["w"], o["h"], o["ang"], caf_mode,
                            cfg["marginLeft"] + o["dx"],
                            cfg["marginTop"] + last_y + o["dy"],
                            ui,
                        )
                    last_y += plan["totalHeight"] + cfg["gapY"]

    context.temp_result = Canvas(image=canvas, last_y=last_y, metadata={"config": cfg})
    context.image = canvas
    return context

# ============================================================
# ENGINE - EXPORT
# ============================================================

# -*- coding: utf-8 -*-
"""
ENGINE_EXPORT.PY - EXPORT ENGINE
====================================
Engine boundary (muc 8 cua muctieu.md):
    DUOC PHEP  : jpg, png, psd, clipboard
    KHONG DUOC : crop, detect, layout

Day la Engine DUY NHAT trong toan he thong duoc phep ghi file ra dia
(muc 11: "Engine khong duoc ghi file. Engine chi tra Object... Export
Engine chiu trach nhiem ghi file."). Cac Engine khac (Portrait, Layout)
KHONG BAO GIO tu ghi file - chi tra PortraitImage/Canvas trong bo nho.
"""

import datetime


def _get_srgb_icc_bytes():
    """Tao ICC profile sRGB de embed vao file xuat, dam bao app khac
    (trinh duyet) hien thi dung mau."""
    try:
        prof = ImageCms.createProfile("sRGB")
        return ImageCms.getOpenProfile(prof).tobytes()
    except Exception:
        return None


_SRGB_ICC_BYTES = _get_srgb_icc_bytes()


def _save_dated(pil_image, save_dir):
    """Luu theo cau truc thu muc ngay/thang, dat ten tu dong theo gio."""
    now = datetime.datetime.now()
    folder = os.path.join(save_dir, str(now.year), "thang %02d" % now.month)
    os.makedirs(folder, exist_ok=True)
    fname = "%02d-%dh%dm%ds.jpg" % (now.day, now.hour, now.minute, now.second)
    path = os.path.join(folder, fname)
    kwargs = {"quality": 95}
    if _SRGB_ICC_BYTES:
        kwargs["icc_profile"] = _SRGB_ICC_BYTES
    pil_image.convert("RGB").save(path, **kwargs)
    return path

def _save_with_base_name(pil_image, save_dir, base_name):
    """
    Luu GIU NGUYEN ten file goc (thay vi dat ten theo gio), tu them so
    thu tu neu trung ten - KHONG ghi de. Day la 1 QUY LUAT DAT TEN KHAC,
    van phai nam trong Export Engine (noi DUY NHAT duoc ghi file), khong
    duoc tu viet lai o tang UI.
    """
    os.makedirs(save_dir, exist_ok=True)
    name, ext = os.path.splitext(base_name)
    if not ext:
        ext = ".jpg"
    dest = os.path.join(save_dir, name + ext)
    i = 1
    while os.path.exists(dest):
        dest = os.path.join(save_dir, "%s_%d%s" % (name, i, ext))
        i += 1
    img = pil_image
    fmt = "PNG" if ext.lower() == ".png" else "JPEG"
    if fmt == "JPEG" and img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    save_kwargs = {"format": fmt}
    if fmt == "JPEG":
        save_kwargs["quality"] = 95
    if _SRGB_ICC_BYTES:
        save_kwargs["icc_profile"] = _SRGB_ICC_BYTES
    img.save(dest, **save_kwargs)
    return dest

def _save_explicit(pil_image, path, fmt=None):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    kwargs = {}
    if _SRGB_ICC_BYTES:
        kwargs["icc_profile"] = _SRGB_ICC_BYTES
    if fmt and fmt.lower() == "png":
        pil_image.convert("RGBA").save(path, **kwargs)
    else:
        kwargs["quality"] = 95
        pil_image.convert("RGB").save(path, **kwargs)
    return path

def _copy_to_clipboard(pil_image):
    """Chi ho tro Windows (win32clipboard). Cac he dieu hanh khac se bao
    loi ro rang thay vi im lang that bai."""
    import io
    try:
        import win32clipboard
    except Exception:
        raise RuntimeError("Xuat vao Clipboard chi ho tro Windows (can pywin32).")

    output = io.BytesIO()
    pil_image.convert("RGB").save(output, "BMP")
    data = output.getvalue()[14:]  # bo header BMP file, giu DIB
    output.close()

    win32clipboard.OpenClipboard()
    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
    finally:
        win32clipboard.CloseClipboard()


def export_engine_run(context: Context, **kwargs) -> Context:
    """
    Doc context.temp_result (PortraitImage hoac Canvas - phai co thuoc
    tinh .image) + context.options de biet ghi ra dau, ghi ket qua vao
    context.temp_result = ExportResult(path=...).

    context.options can co:
        format: "jpg" | "png" | "clipboard"
        path: duong dan chinh xac (uu tien neu co)
        save_dir: thu muc goc, tu dat ten theo ngay/gio neu khong co "path"
    """
    source = context.temp_result
    if source is None or not hasattr(source, "image"):
        raise RuntimeError("Export Engine: khong co du lieu anh de xuat (temp_result rong).")

    img = source.image
    fmt = context.options.get("format", "jpg")

    if fmt == "clipboard":
        _copy_to_clipboard(img)
        context.temp_result = ExportResult(path="", format="clipboard")
        return context

    explicit_path = context.options.get("path")
    filename_base = context.options.get("filename_base")
    if explicit_path:
        path = _save_explicit(img, explicit_path, fmt)
    elif filename_base:
        save_dir = context.options.get("save_dir")
        if not save_dir:
            raise RuntimeError("Export Engine: thieu 'save_dir' khi dung filename_base.")
        path = _save_with_base_name(img, save_dir, filename_base)
    else:
        save_dir = context.options.get("save_dir")
        if not save_dir:
            raise RuntimeError("Export Engine: thieu 'path' hoac 'save_dir' trong options.")
        path = _save_dated(img, save_dir)

    context.temp_result = ExportResult(path=path, format=fmt)
    return context

# ─── ENHANCE ENGINE ──────────────────────────────────────────────────────────

def enhance_engine_run(context: Context, **kwargs) -> Context:
    """
    Pipeline nâng chất lượng ảnh:
      denoise → color_correct → upscale (Real-ESRGAN) → face restore (GFPGAN) → sharpen

    context.options cần có:
        quality         : "HD" | "4K Ultra HD" | "8K Ultra HD"
        retouch_level   : 0–100  (GFPGAN weight × 0.01)
        sharpen_level   : 0–200
        upscale_level   : 0–100
        do_colorize     : bool
        do_face_restore : bool
        do_upscale      : bool
        do_denoise      : bool
        do_sharpen      : bool
    """
    if context.image is None:
        raise RuntimeError("Enhance Engine: context.image rỗng.")

    if not _HAS_AI_ADAPTERS:
        raise RuntimeError(
            "Chưa cài shared/ai_enhance_adapter.py hoặc thiếu thư viện AI. "
            "Chạy: pip install gfpgan realesrgan basicsr facexlib"
        )

    opts    = context.options
    img     = context.image.convert("RGB")
    quality = opts.get("quality", "4K Ultra HD")
    utils   = get_adapter("image_utils")

    # 1. Denoise
    if opts.get("do_denoise", True) and utils and utils.is_available():
        strength = max(0.3, opts.get("retouch_level", 50) / 100.0)
        img = utils.process(img, method="denoise", strength=strength)

    # 2. Color correct
    if opts.get("do_colorize", True) and utils and utils.is_available():
        img = utils.process(img, method="color_correct")

    # 3. Upscale (Real-ESRGAN)
    scale = 1
    if opts.get("do_upscale", True):
        if "8K" in quality or opts.get("upscale_level", 25) > 70:
            scale = 4
        elif "4K" in quality or opts.get("upscale_level", 25) > 20:
            scale = 2
    if scale > 1:
        esrgan = get_adapter("realesrgan")
        if esrgan and esrgan.is_available():
            img = esrgan.process(img, scale=scale)
        else:
            img = img.resize((img.width * scale, img.height * scale), Image.LANCZOS)

    # 4. Face restore (GFPGAN)
    if opts.get("do_face_restore", True):
        restorer = pick_face_restorer()
        if restorer:
            weight = opts.get("retouch_level", 65) / 100.0
            img = restorer.process(img, weight=weight, fidelity=weight)

    # 5. Sharpen
    if opts.get("do_sharpen", True) and utils and utils.is_available():
        strength = opts.get("sharpen_level", 30) / 100.0
        if strength > 0:
            img = utils.process(img, method="sharpen", strength=strength)

    context.temp_result = PortraitImage(image=img, metadata={"engine": "enhance"})
    context.image = img
    return context


# ─── RESTORE ENGINE ──────────────────────────────────────────────────────────

def restore_engine_run(context: Context, **kwargs) -> Context:
    """
    Pipeline khôi phục ảnh cũ/hỏng:
      denoise → face restore (CodeFormer) → colorize (DeOldify) → upscale → sharpen

    context.options cần có:
        quality           : "HD" | "4K Ultra HD" | "8K Ultra HD"
        upscale_factor    : 1 | 2 | 4
        scratch_reduction : 0–100  (denoise strength)
        denoise_level     : 0–100
        do_colorize       : bool   (DeOldify tô màu)
        do_face_restore   : bool   (CodeFormer)
        do_sharpen        : bool
    """
    if context.image is None:
        raise RuntimeError("Restore Engine: context.image rỗng.")

    if not _HAS_AI_ADAPTERS:
        raise RuntimeError("Chưa có shared/ai_enhance_adapter.py hoặc thiếu thư viện AI.")

    opts  = context.options
    img   = context.image.convert("RGB")
    utils = get_adapter("image_utils")

    # 1. Khử nhiễu / vết xước
    if utils and utils.is_available():
        scratch_str = max(0.3, opts.get("scratch_reduction", 80) / 100.0)
        img = utils.process(img, method="denoise", strength=scratch_str)
        if opts.get("denoise_level", 50) > 0:
            img = utils.process(img, method="denoise",
                                strength=max(0.2, opts.get("denoise_level", 50) / 100.0))

    # 2. Face restore (ưu tiên CodeFormer cho ảnh hỏng nặng)
    if opts.get("do_face_restore", True):
        cf = get_adapter("codeformer")
        if cf and cf.is_available():
            img = cf.process(img, fidelity=0.7)
        else:
            gf = get_adapter("gfpgan")
            if gf and gf.is_available():
                img = gf.process(img, weight=0.8)

    # 3. Tô màu (DeOldify)
    if opts.get("do_colorize", True):
        deo = get_adapter("deoldify")
        if deo and deo.is_available():
            quality = opts.get("quality", "")
            img = deo.process(img, render_factor=30 if "4K" in quality else 25)

    # 4. Upscale
    scale = opts.get("upscale_factor", 2)
    if scale > 1:
        esrgan = get_adapter("realesrgan")
        if esrgan and esrgan.is_available():
            img = esrgan.process(img, scale=min(int(scale), 4))

    # 5. Sharpen cuối
    if opts.get("do_sharpen", True) and utils and utils.is_available():
        img = utils.process(img, method="sharpen", strength=0.6)

    context.temp_result = PortraitImage(image=img, metadata={"engine": "restore"})
    context.image = img
    return context


# ============================================================
# CORE PIPELINE BUILDER
# ============================================================

# -*- coding: utf-8 -*-
"""
CORE_PIPELINE_BUILDER.PY
============================
Nhan 1 ten Action (string), tra ve 1 Pipeline = danh sach cac ham
Engine.run() theo dung thu tu can chay (muc 6 cua muctieu.md).

Pipeline KHONG duoc hardcode trong Adapter, KHONG duoc hardcode trong
UI - CHI duoc dinh nghia o day. Muon them tinh nang moi (muc 15): chi
them Engine moi + Action moi vao PIPELINES ben duoi, KHONG sua Adapter/
Dispatcher/UI.
"""


def jsxs_action_run(context: Context, **kwargs) -> Context:
    """
    Engine chay 1 hoac nhieu JSX action trong pipeline.

    context.options can co:
        jsx_action: str | list[str]  -- ten action JSX (hoac chuoi actions)
        jsx_params: dict             -- tham so truyen cho JSX
        jsx_output_path: str         -- duong dan xuat ket qua (tuy chon)
    """
    actions = context.options.get("jsx_action", [])
    if isinstance(actions, str):
        actions = [actions]
    if not actions:
        raise RuntimeError("jsxs_action_run: thieu 'jsx_action' trong options.")

    executor = context.options.get("_jsx_executor")
    if executor is None:
        executor = JsxExecutor()
        context.options["_jsx_executor"] = executor

    img = None
    if context.temp_result and hasattr(context.temp_result, "image"):
        img = context.temp_result.image
    elif context.image:
        img = context.image

    out_path = context.options.get("jsx_output_path")
    params = context.options.get("jsx_params", {})

    result = executor.execute_chain(actions, input_image=img, params=params)

    if result is not None:
        context.temp_result = PortraitImage(image=result)
    elif context.temp_result is None:
        context.temp_result = PortraitImage(image=img)

    return context


PIPELINES = {
    # Load -> Portrait Engine (khong xuat file)
    "portrait.process": [portrait_engine_run],

    # Load -> Portrait Engine -> Export Engine
    "portrait.process.export": [portrait_engine_run, export_engine_run],

    # Load -> Layout Engine (khong xuat file)
    "layout.process": [layout_engine_run],

    # Load -> Layout Engine -> Export Engine
    "layout.process.export": [layout_engine_run, export_engine_run],

    # Load -> Portrait -> Layout (vd tao anh chan dung roi xep luon 1 buoc)
    "portrait.layout": [portrait_engine_run, layout_engine_run],

    # Load -> Portrait -> Layout -> Export
    "portrait.layout.export": [portrait_engine_run, layout_engine_run, export_engine_run],

    # Chi Export (dung khi da co san PortraitImage/Canvas tu 1 lan dispatch truoc)
    "export.save": [export_engine_run],
    # ── AI Enhance & Restore (tích hợp mới) ──
    "enhance.process":        [enhance_engine_run],
    "enhance.process.export": [enhance_engine_run, export_engine_run],
    "restore.process":        [restore_engine_run],
    "restore.process.export": [restore_engine_run, export_engine_run],


    # JSX Action (chay JSX trong Photoshop)
    "jsx.run": [jsxs_action_run],
    "jsx.run.export": [jsxs_action_run, export_engine_run],

    # JSX + Portrait (tach nen bang JSX roi chinh sua)
    "jsx.portrait": [jsxs_action_run, portrait_engine_run],
    "jsx.portrait.export": [jsxs_action_run, portrait_engine_run, export_engine_run],
}


def build_pipeline(action):
    if action not in PIPELINES:
        raise ValueError(
            "Khong ro Action '%s'. Cac Action da dang ky: %s"
            % (action, ", ".join(sorted(PIPELINES.keys())))
        )
    return PIPELINES[action]


def register_pipeline(action, steps):
    """Cho phep mo rong he thong (muc 15) ma KHONG can sua file nay bang
    tay - vd 1 module Engine moi (AI Restore, Watermark...) tu goi ham
    nay de dang ky Action cua no luc import."""
    PIPELINES[action] = steps

# ============================================================
# CORE DISPATCHER
# ============================================================

# -*- coding: utf-8 -*-
"""
CORE_DISPATCHER.PY - TRUNG TAM DIEU PHOI (muc 5 cua muctieu.md)
====================================================================
Day la MODULE DUY NHAT trong toan he thong duoc phep goi Engine.
Khong UI nao, khong Adapter nao duoc phep import engine_portrait /
engine_layout / engine_export truc tiep - tat ca PHAI di qua
Dispatcher.dispatch(request) (muc 12, 14).

Dispatcher cung la noi DUY NHAT quyet dinh Adapter nao duoc "cam vao"
BackgroundRemovalPort cho tung Request cu the - Engine khong tu chon,
Adapter khong tu chon, chi Dispatcher moi co quyen nay.
"""



class Dispatcher:

    def __init__(self):
        # Dang ky san cac Adapter trien khai BackgroundRemovalPort. Day
        # la noi QUYET DINH "ai duoc cam vao cong nao" - KHONG phai
        # Engine tu quyet dinh, KHONG phai UI tu quyet dinh.
        self._bg_adapters = {
            "rembg": RembgAdapter(),
            "photoshop_jsx": PhotoshopJsxAdapter(),
        }

    def _pick_bg_adapter(self, prefer):
        if prefer in self._bg_adapters:
            adapter = self._bg_adapters[prefer]
            if not adapter.is_available():
                raise RuntimeError(
                    "Adapter tach nen '%s' duoc chi dinh nhung khong san sang." % prefer
                )
            return adapter
        if self._bg_adapters["rembg"].is_available():
            return self._bg_adapters["rembg"]
        if self._bg_adapters["photoshop_jsx"].is_available():
            return self._bg_adapters["photoshop_jsx"]
        raise RuntimeError(
            "Khong co Adapter tach nen nao san sang (rembg chua cai, Photoshop khong tim thay)."
        )

    def dispatch(self, request: Request) -> Response:
        """DIEM VAO DUY NHAT hop le de chay bat ky Pipeline nao. Nhan
        Request tu Adapter, tra ve Response cho Adapter."""
        try:
            pipeline = build_pipeline(request.action)
        except ValueError as e:
            return Response(success=False, error=str(e))

        context = Context(
            image=request.image,
            preset=request.options.get("preset"),
            paper=request.options.get("paper"),
            metadata=dict(request.metadata),
            project=request.options.get("project"),
            session=request.options.get("session"),
            options=dict(request.options),
        )
        context.image = normalize(context.image)
        # Cho phep Adapter "noi tiep" 1 ket qua da co tu lan dispatch()
        # truoc do (vd: da xu ly portrait.process, nguoi dung xem preview,
        # sau do moi goi rieng export.save) - khong bat buoc phai gop
        # thanh 1 Action lien tuc duy nhat.
        
        if "temp_result" in request.options:
            context.temp_result = request.options["temp_result"]

        bg_adapter = None
        if request.options.get("need_bg_removal"):
            try:
                bg_adapter = self._pick_bg_adapter(request.options.get("bg_engine", "auto"))
            except RuntimeError as e:
                return Response(success=False, error=str(e))

        try:
            for step in pipeline:
                context = step(context, bg_remover=bg_adapter)
        except Exception as e:
            return Response(success=False, error=str(e))

        return Response(success=True, output=context.temp_result, metadata=context.metadata)

    def dispatch_batch(self, requests):
        """Cho phep 1 Adapter gui NHIEU Request cung 1 Action (vd xu ly
        ca thu muc). Van la 1-Request-1-Response cho tung phan tu - vong
        lap nam o tang dieu phoi, KHONG lam Engine phai biet gi ve
        'hang loat' ca (Engine luon chi xu ly 1 Context)."""
        return [self.dispatch(r) for r in requests]

# ============================================================
# UI - PORTRAIT TAB
# ============================================================

"""Tab 1 – Chỉnh ảnh chân dung."""
from tkinter import filedialog, messagebox




class PortraitTab(ctk.CTkFrame):
    def __init__(self, master, on_use_for_layout, **kwargs):
        super().__init__(master, **kwargs)
        self.on_use_for_layout = on_use_for_layout
        self.src_path = None
        self._src_suggested_name = None
        self.batch_folder = None
        self.is_batch_mode = False
        self.cfg = load_portrait_config()
        self._preview_img = None
        self._preview_tk = None
        self._current_result = None
        self._build_ui()

    def _build_ui(self):
        # Main 2-column layout: left = controls, right = big preview
        main_container = ctk.CTkFrame(self)
        main_container.pack(fill="both", expand=True, padx=4, pady=4)

        left_frame = ctk.CTkFrame(main_container)
        left_frame.pack(side="left", fill="both", expand=True, padx=(0, 6))

        right_frame = ctk.CTkFrame(main_container)
        right_frame.pack(side="right", fill="both", expand=True, padx=(6, 0))

        # ===== LEFT COLUMN: scrollable controls + fixed bottom button =====
        scroll_frame = ctk.CTkScrollableFrame(left_frame, fg_color="transparent")
        scroll_frame.pack(fill="both", expand=True)

        # --- Ảnh chân dung gốc ---
        ctk.CTkLabel(scroll_frame, text="Ảnh chân dung gốc", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4, 0))
        src_frame = ctk.CTkFrame(scroll_frame)
        src_frame.pack(fill="x", pady=4, padx=4)
        self.lbl_src = ctk.CTkLabel(src_frame, text="(chưa chọn)")
        self.lbl_src.pack(side="left", fill="x", expand=True, padx=8, pady=4)
        ctk.CTkButton(src_frame, text="Chọn ảnh...", width=100, command=self.choose_src).pack(side="right", pady=4)

        ctk.CTkLabel(scroll_frame, text="Làm lại ảnh gốc (từ bản sao lưu)", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4, 0))

        backup_frame = ctk.CTkFrame(scroll_frame)
        backup_frame.pack(fill="x", pady=4, padx=4)
        self.backup_var = tk.StringVar(value="")
        self.backup_combo = ctk.CTkComboBox(
            backup_frame, variable=self.backup_var, state="readonly", values=[],
            width=280, command=self.on_reopen_backup
        )
        self.backup_combo.pack(side="left", fill="x", expand=True, padx=8, pady=4)
        ctk.CTkButton(backup_frame, text="\U0001F4C2 Mở thư mục", width=100,
                      command=self.open_backup_folder).pack(side="right", padx=(4, 8), pady=4)
        ctk.CTkButton(backup_frame, text="\u21bb Làm mới", width=80, command=self.refresh_backup_list).pack(side="right", padx=4, pady=4)
        self.refresh_backup_list()

        ctk.CTkLabel(scroll_frame, text="Xử lý hàng loạt", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4, 0))

        batch_frame = ctk.CTkFrame(scroll_frame)
        batch_frame.pack(fill="x", pady=4, padx=4)
        self.chk_batch = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            batch_frame, text="Xử lý cả thư mục ảnh (thay vì 1 ảnh)",
            variable=self.chk_batch, onvalue=True, offvalue=False, command=self.on_toggle_batch
        ).pack(side="left", padx=8, pady=4)
        self.lbl_batch_folder = ctk.CTkLabel(batch_frame, text="", text_color="gray")
        self.lbl_batch_folder.pack(side="left", padx=8, pady=4)

        # --- Nơi lưu kết quả + Auto-save (ngay bên dưới) ---
        ctk.CTkLabel(scroll_frame, text="Nơi lưu kết quả", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4, 0))

        save_frame = ctk.CTkFrame(scroll_frame)
        save_frame.pack(fill="x", pady=4, padx=4)
        drives = get_drives()
        self.save_dir_var = tk.StringVar(value=self.cfg.get("save_dir", DEFAULT_SAVE_DIR))
        self.drive_combo = ctk.CTkComboBox(
            save_frame, values=drives + ["Chọn thư mục khác..."], width=120,
            command=self.on_drive_change
        )
        self.drive_combo.pack(side="left", padx=8, pady=4)
        ctk.CTkLabel(save_frame, textvariable=self.save_dir_var, text_color="gray").pack(
            side="left", fill="x", expand=True, padx=6, pady=4)

        self.chk_auto_save = tk.BooleanVar(value=self.cfg.get("auto_save", False))
        ctk.CTkCheckBox(save_frame, text="Lưu tự động",
                        variable=self.chk_auto_save, onvalue=True, offvalue=False,
                        font=ctk.CTkFont(weight="bold"),
                        command=lambda: self.cfg.update({"auto_save": self.chk_auto_save.get()})).pack(side="left", padx=8, pady=4)

        ctk.CTkLabel(scroll_frame, text="Khổ ảnh thẻ", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4, 0))

        spec_frame = ctk.CTkFrame(scroll_frame)
        spec_frame.pack(fill="x", pady=4, padx=4)
        self.spec_var = tk.StringVar(value="VN Passport (4x6)")
        self.spec_combo = ctk.CTkComboBox(
            spec_frame, variable=self.spec_var, values=list(SPEC_DEFAULT.keys()),
            state="readonly", width=200, command=self.on_preset_changed
        )
        self.spec_combo.pack(side="left", fill="x", expand=True, padx=8, pady=4)
        ctk.CTkLabel(spec_frame, text=" hoặc gõ WxH (cm):").pack(side="left", padx=(8, 2), pady=4)
        self.custom_size = tk.StringVar(value="")
        ctk.CTkEntry(spec_frame, textvariable=self.custom_size, width=80).pack(side="left", padx=(0, 8), pady=4)

        dpi_frame = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        dpi_frame.pack(fill="x", pady=2, padx=4)
        ctk.CTkLabel(dpi_frame, text="DPI:").pack(side="left", padx=8)
        self.dpi_var = tk.StringVar(value="300")
        ctk.CTkEntry(dpi_frame, textvariable=self.dpi_var, width=60).pack(side="left", padx=4)

        ctk.CTkLabel(scroll_frame, text="Căn mắt (kéo thanh trượt hoặc gõ số)", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4, 0))

        adj_frame = ctk.CTkFrame(scroll_frame)
        adj_frame.pack(fill="x", pady=4, padx=4)
        adj_frame.grid_columnconfigure(3, weight=1)

        DIST_MIN, DIST_MAX = 10, 60
        Y_MIN, Y_MAX = 20, 90

        ctk.CTkLabel(adj_frame, text="Tỉ lệ khoảng cách 2 mắt:").grid(row=0, column=0, sticky="w", pady=4, padx=8)
        self.eye_dist = tk.StringVar(value="25")
        ent_dist = ctk.CTkEntry(adj_frame, textvariable=self.eye_dist, width=50)
        ent_dist.grid(row=0, column=1, padx=4, pady=4)
        ctk.CTkLabel(adj_frame, text="%").grid(row=0, column=2, sticky="w", pady=4)
        self.sld_dist = ctk.CTkSlider(
            adj_frame, from_=DIST_MIN, to=DIST_MAX, orientation="horizontal", width=200,
            command=lambda v: self.eye_dist.set(str(int(v)))
        )
        self.sld_dist.set(25)
        self.sld_dist.grid(row=0, column=3, sticky="ew", padx=6, pady=4)

        def on_entry_dist(event=None):
            try:
                val = int(float(self.eye_dist.get()))
                val = max(DIST_MIN, min(DIST_MAX, val))
                self.sld_dist.set(val)
                self.eye_dist.set(str(val))
            except ValueError:
                self.eye_dist.set(str(int(self.sld_dist.get())))
        ent_dist.bind("<Return>", on_entry_dist)
        ent_dist.bind("<FocusOut>", on_entry_dist)

        ctk.CTkLabel(adj_frame, text="Độ cao của mắt:").grid(row=1, column=0, sticky="w", pady=4, padx=8)
        self.eye_top = tk.StringVar(value="62")
        ent_y = ctk.CTkEntry(adj_frame, textvariable=self.eye_top, width=50)
        ent_y.grid(row=1, column=1, padx=4, pady=4)
        ctk.CTkLabel(adj_frame, text="%").grid(row=1, column=2, sticky="w", pady=4)
        self.sld_y = ctk.CTkSlider(
            adj_frame, from_=Y_MIN, to=Y_MAX, orientation="horizontal", width=200,
            command=lambda v: self.eye_top.set(str(int(v)))
        )
        self.sld_y.set(62)
        self.sld_y.grid(row=1, column=3, sticky="ew", padx=6, pady=4)

        def on_entry_y(event=None):
            try:
                val = int(float(self.eye_top.get()))
                val = max(Y_MIN, min(Y_MAX, val))
                self.sld_y.set(val)
                self.eye_top.set(str(val))
            except ValueError:
                self.eye_top.set(str(int(self.sld_y.get())))
        ent_y.bind("<Return>", on_entry_y)
        ent_y.bind("<FocusOut>", on_entry_y)

        ctk.CTkLabel(scroll_frame, text="Tách nền", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4, 0))

        bg_frame = ctk.CTkFrame(scroll_frame)
        bg_frame.pack(fill="x", pady=4, padx=4)
        self.chk_cutout = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            bg_frame, text="Tự động tách nền", variable=self.chk_cutout,
            onvalue=True, offvalue=False
        ).grid(row=0, column=0, sticky="w", columnspan=4, padx=8, pady=(4, 0))

        self.bg_mode = tk.StringVar(value="Trắng")
        for i, val in enumerate(["Trắng", "Xanh", "Tùy chỉnh"]):
            ctk.CTkRadioButton(bg_frame, text=val, variable=self.bg_mode, value=val).grid(
                row=1, column=i, sticky="w", padx=8, pady=4)
        self.hex_color = tk.StringVar(value="2772D0")
        ctk.CTkEntry(bg_frame, textvariable=self.hex_color, width=80).grid(row=1, column=3, padx=8, pady=4)

        ctk.CTkLabel(bg_frame, text="Engine tách nền:").grid(row=2, column=0, sticky="w", pady=(6, 0), padx=8)
        self.engine_var = tk.StringVar(value="auto")
        ctk.CTkComboBox(
            bg_frame, variable=self.engine_var, values=["auto", "rembg", "photoshop_jsx"],
            state="readonly", width=120
        ).grid(row=2, column=1, sticky="w", pady=(6, 4))
        ctk.CTkLabel(bg_frame, text="(auto: rembg > Photoshop JSX)", text_color="gray").grid(
            row=3, column=0, columnspan=4, sticky="w", padx=8, pady=(0, 4))
        # ===== FIXED BOTTOM: process button + status =====
        bottom_frame = ctk.CTkFrame(left_frame, fg_color="transparent")
        bottom_frame.pack(side="bottom", fill="x", pady=4)

        self.btn_process = ctk.CTkButton(bottom_frame, text="▶  XỬ LÝ ẢNH", command=self.on_process,
                      font=ctk.CTkFont(size=15, weight="bold"),
                      height=44, fg_color="#2772D0", hover_color="#1a5cb5")
        self.btn_process.pack(pady=(4, 2))
        self.status_lbl = ctk.CTkLabel(bottom_frame, text="", text_color="#0a6", font=ctk.CTkFont(size=12))
        self.status_lbl.pack()

        # ===== RIGHT COLUMN: big preview =====
        ctk.CTkLabel(right_frame, text="XEM TRƯỚC ẢNH CHÂN DUNG", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=8, pady=(8, 0))
        preview_frame = ctk.CTkFrame(right_frame, fg_color="#1a1a1a", border_width=2, border_color="#444")
        preview_frame.pack(fill="both", expand=True, pady=4, padx=4)
        self.lbl_preview = ctk.CTkLabel(preview_frame, text="(Chưa chọn ảnh)\n\nHãy chọn ảnh để xem trước",
                                         font=ctk.CTkFont(size=13), text_color="gray")
        self.lbl_preview.pack(expand=True)

        # Action buttons row below preview
        self.action_frame = ctk.CTkFrame(right_frame, fg_color="transparent")
        self.action_frame.pack(fill="x", pady=4, padx=4)
        self._action_buttons = []
        self._action_label = ctk.CTkLabel(self.action_frame, text="Chưa có kết quả", text_color="gray", font=ctk.CTkFont(size=12))
        self._action_label.pack()

    def on_preset_changed(self, choice=None):
        choice = self.spec_var.get()
        if choice not in SPEC_DEFAULT:
            return
        s = SPEC_DEFAULT[choice]
        dist_val = int(round(s["dist"] * 100))
        y_val = int(round(s["y"] * 100))
        self.sld_dist.set(dist_val)
        self.eye_dist.set(str(dist_val))
        self.sld_y.set(y_val)
        self.eye_top.set(str(y_val))

    def refresh_backup_list(self):
        backup_dir = self.cfg.get("backup_dir", DEFAULT_BACKUP_DIR)
        files = list_backups(backup_dir)
        vals = files if files else ["(Trống)"]
        self.backup_combo.configure(values=vals)
        self.backup_var.set("Chọn ảnh để làm lại..." if files else "(Trống)")

    def open_backup_folder(self):
        """Mo thu muc backup bang Explorer/trinh quan ly file mac dinh.
        Tu TAO thu muc neu chua ton tai (truoc gio thu muc nay chi duoc
        tao ngam khi xu ly anh dau tien - nhieu nguoi dung tim khong
        thay vi no chua he ton tai)."""
        backup_dir = self.cfg.get("backup_dir", DEFAULT_BACKUP_DIR)
        try:
            os.makedirs(backup_dir, exist_ok=True)
            if platform.system() == "Windows":
                os.startfile(backup_dir)
            elif platform.system() == "Darwin":
                subprocess.run(["open", backup_dir])
            else:
                subprocess.run(["xdg-open", backup_dir])
        except Exception as e:
            messagebox.showerror("Không mở được thư mục", "%s\n\nĐường dẫn: %s" % (e, backup_dir))

    def on_reopen_backup(self, choice=None):
        choice = self.backup_var.get()
        if choice in ("(Trống)", "Chọn ảnh để làm lại...", ""):
            return
        backup_dir = self.cfg.get("backup_dir", DEFAULT_BACKUP_DIR)
        full_path = os.path.join(backup_dir, choice)
        if os.path.exists(full_path):
            self.src_path = full_path
            self._src_suggested_name = choice
            self.lbl_src.configure(text="%s (từ bản sao lưu)" % choice)
            self._update_preview(full_path)

    def on_toggle_batch(self):
        self.is_batch_mode = self.chk_batch.get()
        if self.is_batch_mode:
            self.lbl_batch_folder.configure(text="(chưa chọn thư mục - bấm 'Chọn ảnh...' để chọn)")
        else:
            self.lbl_batch_folder.configure(text="")

    def on_drive_change(self, choice):
        if choice == "Chọn thư mục khác...":
            folder = filedialog.askdirectory()
            if folder:
                self.save_dir_var.set(folder.replace("\\", "/"))
        else:
            self.save_dir_var.set(os.path.join(choice, "ANHTHE").replace("\\", "/"))
        self.cfg["save_dir"] = self.save_dir_var.get()
        self.cfg["auto_save"] = self.chk_auto_save.get()
        save_portrait_config(self.cfg)

    def _update_preview(self, path_or_img):
        try:
            if isinstance(path_or_img, Image.Image):
                img = path_or_img.copy()
            else:
                img = Image.open(path_or_img)
            img = normalize(img)
            w, h = img.size
            scale = min(500.0 / w, 650.0 / h, 1.0)
            thumb = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
            self._preview_tk = ImageTk.PhotoImage(thumb)
            self.lbl_preview.configure(image=self._preview_tk, text="")
        except Exception:
            self.lbl_preview.configure(image=None, text="(Không thể xem trước)", text_color="gray")

    def _update_preview_from_result(self, pil_obj):
        try:
            img = pil_obj.image
            w, h = img.size
            scale = min(500.0 / w, 650.0 / h, 1.0)
            thumb = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
            self._preview_tk = ImageTk.PhotoImage(thumb)
            self.lbl_preview.configure(image=self._preview_tk, text="")
        except Exception:
            self.lbl_preview.configure(image=None, text="(Không thể xem trước)", text_color="gray")

    def choose_src(self):
        if self.is_batch_mode:
            folder = filedialog.askdirectory(title="Chọn thư mục ảnh chân dung")
            if folder:
                self.batch_folder = folder
                self.lbl_batch_folder.configure(text=folder)
                self.lbl_src.configure(text="(chế độ hàng loạt - xem thư mục bên dưới)")
        else:
            path = filedialog.askopenfilename(
                title="Chọn ảnh chân dung",
                filetypes=[("Ảnh", "*.jpg *.jpeg *.png *.tif *.tiff *.bmp"), ("Tất cả", "*.*")]
            )
            if path:
                self.src_path = path
                self._src_suggested_name = os.path.basename(path)
                self.lbl_src.configure(text=os.path.basename(path))
                self._update_preview(path)
    def _collect_options(self):
        dpi = int(self.dpi_var.get())
        custom = self.custom_size.get().strip()
        if custom:
            spec = try_parse_size(custom, dpi)
            if not spec:
                raise ValueError("Không đọc được kích thước tùy chỉnh (dạng 'WxH', ví dụ '4x6').")
        else:
            spec = SPEC_DEFAULT[self.spec_var.get()]
        eye_dist_pc = float(self.eye_dist.get()) / 100.0
        eye_height_from_bottom_pc = float(self.eye_top.get()) / 100.0
        eye_top_pc = 1.0 - eye_height_from_bottom_pc
        bg_map = {"Trắng": 0, "Xanh": 1, "Tùy chỉnh": 2}
        do_cutout = self.chk_cutout.get()
        return {
            "spec": spec, "eye_dist_pc": eye_dist_pc, "eye_top_pc": eye_top_pc,
            "do_cutout": do_cutout, "bg_type": bg_map[self.bg_mode.get()],
            "hex_color": self.hex_color.get(), "bg_engine": self.engine_var.get(),
            "need_bg_removal": do_cutout,
        }

    def on_process(self):
        if getattr(self, "_is_processing", False):
            return  # dang xu ly, chan bam chong lan
        if self.is_batch_mode:
            if not self.batch_folder:
                messagebox.showwarning("Thiếu thư mục", "Bạn chưa chọn thư mục ảnh chân dung.")
                return
        elif not self.src_path:
            messagebox.showwarning("Thiếu ảnh", "Bạn chưa chọn ảnh chân dung.")
            return

        try:
            options = self._collect_options()
        except ValueError as e:
            messagebox.showerror("Lỗi nhập liệu", str(e))
            return

        if self.is_batch_mode:
            self._run_batch(options)
        else:
            self._run_single(options)

    def _set_process_enabled(self, enabled):
        """Khoa/mo nut xu ly trong luc dang chay tren luong nen, tranh
        nguoi dung bam chong lan gay 2 dispatch chay dong thoi."""
        self._is_processing = not enabled
        self.btn_process.configure(state=("normal" if enabled else "disabled"))

    def _run_single(self, options):
        self.status_lbl.configure(text="Đang xử lý (AI tìm mắt, tách nền)...", text_color="#06c")
        self._set_process_enabled(False)
        self.update_idletasks()

        backup_dir = self.cfg.get("backup_dir", DEFAULT_BACKUP_DIR)
        try:
            if isinstance(self.src_path, Image.Image):
                backup_image_object(self.src_path, self._src_suggested_name or "anh.jpg", backup_dir)
            else:
                backup_original_file(self.src_path, backup_dir)
            self.refresh_backup_list()
        except Exception as e:
            print("CẢNH BÁO: không sao lưu được ảnh gốc: %s" % e)

        if isinstance(self.src_path, Image.Image):
            image = self.src_path
        else:
            image = Image.open(self.src_path)
        image = normalize(image)

        # CHAY TREN LUONG NEN: Dispatcher.dispatch() (mediapipe, rembg,
        # cv2 - vai giay den vai chuc giay) khong duoc chay thang tren
        # luong chinh cua Tkinter, neu khong toan bo UI se dung hinh.
        # Ket qua duoc "chuyen giao" ve lai UI thread qua self.after(0,...)
        # - day la CACH DUY NHAT an toan de dung Tkinter tu luong khac.
        def worker():
            request = Request(action="portrait.process", image=image, options=options)
            response = DISPATCHER.dispatch(request)
            self.after(0, lambda: self._on_single_done(response))

        threading.Thread(target=worker, daemon=True).start()

    def _on_single_done(self, response):
        self._set_process_enabled(True)
        if not response.success:
            self.status_lbl.configure(text="Lỗi: %s" % response.error, text_color="#c00")
            messagebox.showerror("Lỗi xử lý", response.error)
            return

        self.status_lbl.configure(text="Xử lý xong.", text_color="#0a6")
        self._current_result = response.output
        self._update_preview_from_result(response.output)
        if self.chk_auto_save.get():
            self._auto_save_result(response.output)
        self._show_action_buttons()

    def _auto_save_result(self, portrait_obj):
        # Checkbox nay gio dung DUNG cung 1 co che luu nhu nut "LUU (tu
        # dong)" o khung xem truoc truoc day (da xoa): dat ten theo
        # gio:phut:giay, thu muc con theo nam/thang (_save_dated trong
        # Export Engine) - khong con giu ten file goc nua. Van di qua
        # Dispatcher, khong tu ghi file trong UI.
        resp = self._dispatch_export({"save_dir": self.save_dir_var.get()})
        if resp.success:
            self.status_lbl.configure(text="Đã lưu tự động: %s" % resp.output.path, text_color="#0a6")
        else:
            self.status_lbl.configure(text="Tự động lưu thất bại: %s" % resp.error, text_color="#c60")

    def _show_action_buttons(self):
        for w in self._action_buttons:
            w.destroy()
        self._action_buttons.clear()
        if self._action_label:
            self._action_label.destroy()
            self._action_label = None
        btn_row = ctk.CTkFrame(self.action_frame, fg_color="transparent")
        btn_row.pack(fill="x", pady=2)
        self._action_buttons.append(btn_row)
        ctk.CTkButton(btn_row, text="Lưu như...", command=self.on_save_as_result).pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="DÙNG ĐỂ XẾP LÊN TỜ IN \u2192", command=self.on_use_for_layout_here).pack(side="left", padx=6)

    def on_save_as_result(self):
        if self._current_result is None:
            return
        path = filedialog.asksaveasfilename(
            title="Lưu ảnh chân dung", defaultextension=".jpg",
            filetypes=[("JPEG", "*.jpg"), ("PNG", "*.png")]
        )
        if not path:
            return
        fmt = "png" if path.lower().endswith(".png") else "jpg"
        resp = self._dispatch_export({"path": path, "format": fmt})
        if resp.success:
            self.status_lbl.configure(text="Đã lưu: %s" % resp.output.path, text_color="#0a6")
            messagebox.showinfo("Đã lưu", "Đã lưu: %s" % resp.output.path)
        else:
            messagebox.showerror("Lỗi khi lưu", resp.error)

    def on_use_for_layout_here(self):
        if self._current_result is None:
            return
        img = self._current_result.image if hasattr(self._current_result, "image") else self._current_result
        self.on_use_for_layout(img)

    def _dispatch_export(self, options):
        request = Request(
            action="export.save", image=None,
            options=dict(options, temp_result=self._current_result),
        )
        return DISPATCHER.dispatch(request)

    def _run_batch(self, options):
        folder = self.batch_folder
        save_dir = self.save_dir_var.get()
        export_options = dict(options)
        export_options["save_dir"] = save_dir

        def progress_cb(i, total, fname):
            self.after(0, lambda: self.status_lbl.configure(
                text="Đang xử lý %d/%d: %s" % (i + 1, total, fname), text_color="#06c"))

        def worker():
            try:
                results = FS_ADAPTER.process_folder(
                    folder, "portrait.process.export", export_options, progress_cb=progress_cb
                )
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Lỗi xử lý hàng loạt", str(e)))
                self.after(0, lambda: self.status_lbl.configure(text="Lỗi.", text_color="#c00"))
                self.after(0, lambda: self._set_process_enabled(True))
                return
            self.after(0, lambda: self._on_batch_done(results))

        self._set_process_enabled(False)
        self.status_lbl.configure(text="Bắt đầu xử lý hàng loạt...", text_color="#06c")
        threading.Thread(target=worker, daemon=True).start()

    def _on_batch_done(self, results):
        self._set_process_enabled(True)
        self.refresh_backup_list()
        ok = [r for r in results if r.success]
        errors = [r for r in results if not r.success]
        self.status_lbl.configure(
            text="Xong: %d thành công, %d lỗi." % (len(ok), len(errors)),
            text_color=("#0a6" if not errors else "#c60")
        )
        msg = "Đã xử lý %d ảnh: %d thành công, %d lỗi.\n" % (len(results), len(ok), len(errors))
        if errors:
            msg += "\nCac anh loi:\n" + "\n".join(
                "  - %s: %s" % (r.source, r.error) for r in errors[:15])
            if len(errors) > 15:
                msg += "\n  ... va %d anh loi khac" % (len(errors) - 15)
        messagebox.showinfo("Hoàn tất xử lý hàng loạt", msg)

# ============================================================
# UI - LAYOUT TAB
# ============================================================

"""Tab 2 – Xếp ảnh lên tờ in."""
from tkinter import filedialog, messagebox




class LayoutTab(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.cfg = load_layout_config()
        self.src_path = None
        self._build_ui()

    def set_source_image(self, pil_img):
        self.src_path = pil_img
        self.lbl_src.configure(text="(anh vua chinh o Buoc 1 - san sang de xep)")

    def _build_ui(self):
        # Scrollable controls + fixed bottom execution button
        scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")

        ctk.CTkLabel(scroll_frame, text="Ảnh nguồn", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4, 0))
        src_frame = ctk.CTkFrame(scroll_frame)
        src_frame.pack(fill="x", pady=4, padx=4)
        self.lbl_src = ctk.CTkLabel(src_frame, text="(chưa chọn)")
        self.lbl_src.pack(side="left", fill="x", expand=True, padx=8, pady=4)
        ctk.CTkButton(src_frame, text="Chọn ảnh khác...", command=self.choose_src).pack(side="right", padx=8, pady=4)

        ctk.CTkLabel(scroll_frame, text="Bố cục", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4, 0))

        preset_frame = ctk.CTkFrame(scroll_frame)
        preset_frame.pack(fill="both", expand=True, pady=4, padx=4)
        self.preset_vars = {}
        for key, preset in RAW_PRESETS.items():
            row = ctk.CTkFrame(preset_frame, fg_color="transparent")
            row.pack(fill="x", pady=1, padx=4)
            var_chk = tk.BooleanVar(value=False)
            ctk.CTkCheckBox(row, text=preset["label"], variable=var_chk, onvalue=True, offvalue=False).pack(side="left", padx=4)
            var_count = tk.IntVar(value=1)
            ctk.CTkEntry(row, textvariable=var_count, width=50).pack(side="right", padx=8)
            self.preset_vars[key] = {"chk": var_chk, "count": var_count}
            if key == "custom":
                self.txt_formula = tk.StringVar(value="")
                ctk.CTkEntry(preset_frame, textvariable=self.txt_formula).pack(fill="x", pady=2, padx=8)

        ctk.CTkLabel(scroll_frame, text="Xử lý phôi (xấp xỉ CAF)", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4, 0))

        caf_frame = ctk.CTkFrame(scroll_frame)
        caf_frame.pack(fill="x", pady=4, padx=4)
        self.caf_mode = tk.IntVar(value=0)
        for text, val in [("Fit Target", 0), ("Square", 1), ("Hybrid", 2), ("Extract", 3)]:
            ctk.CTkRadioButton(caf_frame, text=text, variable=self.caf_mode, value=val).pack(side="left", padx=8, pady=4)

        ctk.CTkLabel(scroll_frame, text="Viền ảnh", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4, 0))

        stroke_frame = ctk.CTkFrame(scroll_frame)
        stroke_frame.pack(fill="x", pady=4, padx=4)
        self.chk_stroke = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(stroke_frame, text="Tạo viền", variable=self.chk_stroke, onvalue=True, offvalue=False).pack(side="left", padx=8, pady=4)
        self.stroke_w = tk.StringVar(value="0.85")
        ctk.CTkEntry(stroke_frame, textvariable=self.stroke_w, width=60).pack(side="left", padx=4, pady=4)
        ctk.CTkLabel(stroke_frame, text="% | Mau hex:").pack(side="left", padx=4, pady=4)
        self.stroke_color = tk.StringVar(value="686868")
        ctk.CTkEntry(stroke_frame, textvariable=self.stroke_color, width=80).pack(side="left", padx=4, pady=4)

        ctk.CTkLabel(scroll_frame, text="Vùng in & lề (cm)", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4, 0))

        cfg_frame = ctk.CTkFrame(scroll_frame)
        cfg_frame.pack(fill="x", pady=4, padx=4)
        self.vars_cfg = {}
        fields = [
            ("vungInW", "Rộng vùng in"), ("vungInH", "Cao vùng in"),
            ("marginLeft", "Lề trái"), ("marginRight", "Lề phải"),
            ("marginTop", "Lề trên"), ("marginBottom", "Lề dưới"),
            ("gapY", "Khoảng cách dòng"),
        ]
        for i, (key, label) in enumerate(fields):
            r, c = i // 2, (i % 2) * 2
            ctk.CTkLabel(cfg_frame, text=label + ":").grid(row=r, column=c, sticky="e", padx=8, pady=4)
            var = tk.StringVar(value=str(self.cfg.get(key, DEFAULT_CONFIG[key])))
            ctk.CTkEntry(cfg_frame, textvariable=var, width=80).grid(row=r, column=c + 1, sticky="w", padx=8, pady=4)
            self.vars_cfg[key] = var

        self.chk_append = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            scroll_frame, text="Xếp tiếp vào file đích có sẵn",
            variable=self.chk_append, onvalue=True, offvalue=False
        ).pack(anchor="w", pady=4, padx=8)

        btn_row = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        btn_row.pack(fill="x", pady=8, padx=4)
        self.btn_preview = ctk.CTkButton(btn_row, text="XEM TRƯỚC...", command=self.on_start)
        self.btn_preview.pack(side="right", padx=8)
        ctk.CTkButton(btn_row, text="LƯU CẤU HÌNH", command=self.on_save_cfg).pack(side="left", padx=8)

        # ===== FIXED BOTTOM: execution button + status =====
        bottom_frame = ctk.CTkFrame(self, fg_color="transparent")
        bottom_frame.pack(side="bottom", fill="x", pady=4)
        self.btn_layout_process = ctk.CTkButton(bottom_frame, text="▶  XẾP LÊN TỜ IN", command=self.on_process,
                      font=ctk.CTkFont(size=15, weight="bold"),
                      height=44, fg_color="#2772D0", hover_color="#1a5cb5")
        self.btn_layout_process.pack(pady=(4, 2))
        self.status_lbl = ctk.CTkLabel(bottom_frame, text="", text_color="#0a6", font=ctk.CTkFont(size=12))
        self.status_lbl.pack()

        # Pack scroll frame last so it fills remaining space
        scroll_frame.pack(fill="both", expand=True)

    def choose_src(self):
        path = filedialog.askopenfilename(
            title="Chọn ảnh nguồn",
            filetypes=[("Anh", "*.jpg *.jpeg *.png *.tif *.tiff *.bmp"), ("Tat ca", "*.*")]
        )
        if path:
            self.src_path = path
            self.lbl_src.configure(text=os.path.basename(path))

    def _collect_options(self):
        presets = {}
        for key, v in self.preset_vars.items():
            checked = v["chk"].get()
            count = v["count"].get() if checked else 0
            formula = self.txt_formula.get() if key == "custom" else RAW_PRESETS[key]["formula"]
            presets[key] = {"count": count, "formula": formula}
        return {
            "vungInW": float(self.vars_cfg["vungInW"].get()),
            "vungInH": float(self.vars_cfg["vungInH"].get()),
            "marginLeft": float(self.vars_cfg["marginLeft"].get()),
            "marginRight": float(self.vars_cfg["marginRight"].get()),
            "marginTop": float(self.vars_cfg["marginTop"].get()),
            "marginBottom": float(self.vars_cfg["marginBottom"].get()),
            "gapY": float(self.vars_cfg["gapY"].get()),
            "res": self.cfg.get("res", 300),
            "chkStroke": self.chk_stroke.get(),
            "strokeW": float(self.stroke_w.get()),
            "strokeColor": self.stroke_color.get(),
            "cafMode": self.caf_mode.get(),
            "presets": presets,
        }

    def on_save_cfg(self):
        options = self._collect_options()
        save_layout_config({k: options[k] for k in DEFAULT_CONFIG.keys()})
        messagebox.showinfo("Đã lưu", "Đã lưu cấu hình mặc định.")

    def _handle_process_error(self, err):
        if err is None:
            return
        if err.startswith("Thiếu ảnh"):
            messagebox.showwarning("Thiếu ảnh", err)
        elif err.startswith("Lỗi nhập liệu"):
            messagebox.showerror("Lỗi nhập liệu", err)
        elif err.startswith("Thiếu bố cục"):
            messagebox.showwarning("Thiếu bố cục", err)
        else:
            messagebox.showerror("Lỗi xử lý", err)

    def _set_layout_enabled(self, enabled):
        """Khoa/mo 2 nut kich hoat xu ly nang (XEM TRUOC, XEP LEN TO IN)
        trong luc dang chay tren luong nen."""
        self._is_processing = not enabled
        state = "normal" if enabled else "disabled"
        self.btn_preview.configure(state=state)
        self.btn_layout_process.configure(state=state)

    def _prepare_layout_request(self):
        """Chay TREN UI THREAD: validate + thu thap tuy chon + hop thoai
        chon file (filedialog BAT BUOC phai chay tren UI thread cua
        Tkinter, khong the chay tren luong nen). Tra ve:
            ((request, existing_path), None)  - san sang de dispatch
            (None, error_message)              - loi/thieu du lieu
            (None, None)                       - nguoi dung huy hop thoai
        """
        if not self.src_path:
            return None, "Thiếu ảnh: Bạn chưa chọn ảnh nguồn (hoặc chưa xử lý xong Bước 1)."

        try:
            options = self._collect_options()
        except ValueError as e:
            return None, "Lỗi nhập liệu: Giá trị số không hợp lệ: %s" % e

        has_any = any(item["count"] > 0 and item["formula"] for item in options["presets"].values())
        if not has_any:
            return None, "Thiếu bố cục: Bạn chưa chọn preset nào."

        append_mode = self.chk_append.get()
        existing_path = None
        if append_mode:
            existing_path = filedialog.askopenfilename(
                title="Chọn file đích đã xếp trước đó để xếp tiếp vào",
                filetypes=[("Anh", "*.jpg *.jpeg *.png"), ("Tat ca", "*.*")]
            )
            if not existing_path:
                return None, None
            base_canvas = normalize(Image.open(existing_path)).convert("RGB")
            side_path = os.path.splitext(existing_path)[0] + ".layout.json"
            base_last_y = 0.0
            if os.path.exists(side_path):
                try:
                    with open(side_path, "r", encoding="utf-8") as f:
                        base_last_y = json.load(f).get("lastY", 0.0)
                except Exception:
                    pass
            options["base_canvas"] = base_canvas
            options["base_last_y"] = base_last_y

        if isinstance(self.src_path, Image.Image):
            image = self.src_path
            options["source_name"] = "anh_chan_dung"
        else:
            image = normalize(Image.open(self.src_path))
            options["source_name"] = os.path.basename(self.src_path)

        request = Request(action="layout.process", image=image, options=options)
        return (request, existing_path), None

    def _dispatch_layout_async(self, request, existing_path, on_done):
        """Chay Dispatcher.dispatch() (Layout Engine: cong_thuc, cv2.inpaint
        CAF...) TREN LUONG NEN - day la phan nang, khong duoc chay thang
        tren UI thread. Ket qua duoc chuyen giao ve UI thread qua
        self.after(0, ...) truoc khi goi on_done."""
        def worker():
            response = DISPATCHER.dispatch(request)
            if response.success:
                self.after(0, lambda: on_done(response.output, existing_path, None))
            else:
                self.after(0, lambda: on_done(None, existing_path, response.error))
        threading.Thread(target=worker, daemon=True).start()

    def on_start(self):
        prepared, err = self._prepare_layout_request()
        if prepared is None:
            self._handle_process_error(err)
            return
        request, existing_path = prepared
        self._set_layout_enabled(False)
        self.status_lbl.configure(text="Đang xếp ảnh (tính bố cục, CAF)...", text_color="#06c")

        def done(canvas_obj, existing_path, error):
            self._set_layout_enabled(True)
            if canvas_obj is None:
                self.status_lbl.configure(text="", text_color="#0a6")
                self._handle_process_error(error)
                return
            self.status_lbl.configure(text="Xếp xong.", text_color="#0a6")
            LayoutPreviewWindow(self, canvas_obj, default_out_path=existing_path)
            if existing_path:
                side_path = os.path.splitext(existing_path)[0] + ".layout.json"
                try:
                    with open(side_path, "w", encoding="utf-8") as f:
                        json.dump({"lastY": canvas_obj.last_y}, f)
                except Exception:
                    pass

        self._dispatch_layout_async(request, existing_path, done)

    def on_process(self):
        prepared, err = self._prepare_layout_request()
        if prepared is None:
            self._handle_process_error(err)
            return
        request, existing_path = prepared
        self._set_layout_enabled(False)
        self.status_lbl.configure(text="Đang xếp ảnh (tính bố cục, CAF)...", text_color="#06c")

        def done(canvas_obj, existing_path, error):
            self._set_layout_enabled(True)
            if canvas_obj is None:
                self.status_lbl.configure(text="", text_color="#0a6")
                self._handle_process_error(error)
                return
            self.status_lbl.configure(text="", text_color="#0a6")

            # Hop thoai Save As - phai chay tren UI thread, dang o day la
            # dung roi vi callback nay duoc goi qua self.after() (UI thread).
            initialfile = existing_path if existing_path else "ket_qua_xep_anh.jpg"
            initialdir = os.path.dirname(existing_path) if existing_path else self.cfg.get("save_dir", DEFAULT_SAVE_DIR)
            out_path = filedialog.asksaveasfilename(
                title="Lưu file kết quả",
                initialfile=os.path.basename(initialfile),
                initialdir=initialdir,
                defaultextension=".jpg",
                filetypes=[("JPEG", "*.jpg"), ("PNG", "*.png")]
            )
            if not out_path:
                return

            fmt = "png" if out_path.lower().endswith(".png") else "jpg"
            export_request = Request(
                action="export.save", image=None,
                options={"path": out_path, "format": fmt, "temp_result": canvas_obj},
            )
            export_resp = DISPATCHER.dispatch(export_request)

            if export_resp.success:
                self.status_lbl.configure(text="Đã lưu: %s" % out_path)
                messagebox.showinfo("Đã lưu", "Đã lưu file:\n%s" % out_path)
                if existing_path:
                    side_path = os.path.splitext(existing_path)[0] + ".layout.json"
                    try:
                        with open(side_path, "w", encoding="utf-8") as f:
                            json.dump({"lastY": canvas_obj.last_y}, f)
                    except Exception:
                        pass
            else:
                messagebox.showerror("Lỗi khi lưu", export_resp.error)

        self._dispatch_layout_async(request, existing_path, done)

# ============================================================
# UI - PREVIEW WINDOW
# ============================================================

"""Cửa sổ xem trước (LayoutPreviewWindow).

Ghi chu: class PortraitPreview (popup rieng cho anh chan dung) da bi
XOA khoi day - UI mau moi dung khung xem truoc NHUNG NGAY TRONG TAB
(xem PortraitTab._show_action_buttons trong ui_portrait_tab.py) thay vi
popup rieng, nen class nay tro thanh code chet (import nhung khong bao
gio duoc goi). Neu sau nay can lai popup rieng, tim lai trong lich su
git/ban cu."""
from tkinter import filedialog, messagebox




# ============================================================
# UI - AI ENHANCE TAB (tích hợp mới)
# ============================================================

class AIEnhanceTab(ctk.CTkFrame):
    """Tab 3 – Nâng cấp ảnh AI (Enhance / Restore)."""

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.src_path = None
        self._current_result = None
        self._preview_tk = None
        self._build_ui()

    def _build_ui(self):
        main = ctk.CTkFrame(self)
        main.pack(fill="both", expand=True, padx=4, pady=4)

        left = ctk.CTkFrame(main)
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))
        right = ctk.CTkFrame(main)
        right.pack(side="right", fill="both", expand=True)

        # ── LEFT: controls ──────────────────────────────────────────
        scroll = ctk.CTkScrollableFrame(left, fg_color="transparent")
        scroll.pack(fill="both", expand=True)

        # Chọn ảnh
        ctk.CTkLabel(scroll, text="Ảnh đầu vào", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4,0))
        src_f = ctk.CTkFrame(scroll)
        src_f.pack(fill="x", padx=4, pady=4)
        self.lbl_src = ctk.CTkLabel(src_f, text="(chưa chọn)")
        self.lbl_src.pack(side="left", fill="x", expand=True, padx=8)
        ctk.CTkButton(src_f, text="Chọn ảnh...", width=100, command=self._choose_src).pack(side="right", padx=8, pady=4)

        # Chế độ
        ctk.CTkLabel(scroll, text="Chế độ xử lý", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(8,0))
        self.mode_var = tk.StringVar(value="enhance")
        mode_f = ctk.CTkFrame(scroll)
        mode_f.pack(fill="x", padx=4, pady=4)
        ctk.CTkRadioButton(mode_f, text="✨ Enhance – Nâng chất lượng ảnh",
                           variable=self.mode_var, value="enhance",
                           command=self._on_mode_change).pack(anchor="w", padx=12, pady=4)
        ctk.CTkRadioButton(mode_f, text="🕰 Restore – Khôi phục ảnh cũ/hỏng",
                           variable=self.mode_var, value="restore",
                           command=self._on_mode_change).pack(anchor="w", padx=12, pady=4)

        # ── Enhance options ──
        self.enhance_frame = ctk.CTkFrame(scroll, border_width=1, border_color="#444")
        self.enhance_frame.pack(fill="x", padx=4, pady=4)
        ctk.CTkLabel(self.enhance_frame, text="Tuỳ chọn Enhance", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4,0))

        self._chk_face   = self._add_chk(self.enhance_frame, "Làm mịn khuôn mặt (GFPGAN)", True)
        self._chk_upscale= self._add_chk(self.enhance_frame, "Upscale 2x/4x (Real-ESRGAN)", True)
        self._chk_color  = self._add_chk(self.enhance_frame, "Cân bằng màu tự động", True)
        self._chk_denoise= self._add_chk(self.enhance_frame, "Khử nhiễu", True)
        self._chk_sharp  = self._add_chk(self.enhance_frame, "Làm sắc nét (Sharpen)", True)

        adj = ctk.CTkFrame(self.enhance_frame, fg_color="transparent")
        adj.pack(fill="x", padx=8, pady=4)
        adj.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(adj, text="Mức làm mịn mặt:", anchor="w").grid(row=0, column=0, sticky="w", pady=3)
        self.retouch_var = tk.IntVar(value=65)
        ctk.CTkSlider(adj, from_=0, to=100, variable=self.retouch_var).grid(row=0, column=1, sticky="ew", padx=8)
        ctk.CTkLabel(adj, textvariable=self.retouch_var, width=30).grid(row=0, column=2)

        ctk.CTkLabel(adj, text="Mức sharpen:", anchor="w").grid(row=1, column=0, sticky="w", pady=3)
        self.sharp_var = tk.IntVar(value=30)
        ctk.CTkSlider(adj, from_=0, to=200, variable=self.sharp_var).grid(row=1, column=1, sticky="ew", padx=8)
        ctk.CTkLabel(adj, textvariable=self.sharp_var, width=30).grid(row=1, column=2)

        ctk.CTkLabel(adj, text="Mức upscale:", anchor="w").grid(row=2, column=0, sticky="w", pady=3)
        self.upscale_var = tk.IntVar(value=50)
        ctk.CTkSlider(adj, from_=0, to=100, variable=self.upscale_var).grid(row=2, column=1, sticky="ew", padx=8)
        ctk.CTkLabel(adj, textvariable=self.upscale_var, width=30).grid(row=2, column=2)

        # ── Restore options ──
        self.restore_frame = ctk.CTkFrame(scroll, border_width=1, border_color="#444")
        ctk.CTkLabel(self.restore_frame, text="Tuỳ chọn Restore", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(4,0))
        self._chk_cf     = self._add_chk(self.restore_frame, "Khôi phục khuôn mặt (CodeFormer)", True)
        self._chk_deold  = self._add_chk(self.restore_frame, "Tô màu ảnh đen trắng (DeOldify)", True)
        self._chk_rs_up  = self._add_chk(self.restore_frame, "Upscale sau khi restore", True)
        self._chk_rs_sh  = self._add_chk(self.restore_frame, "Sharpen cuối", True)

        adj2 = ctk.CTkFrame(self.restore_frame, fg_color="transparent")
        adj2.pack(fill="x", padx=8, pady=4)
        adj2.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(adj2, text="Khử vết xước:", anchor="w").grid(row=0, column=0, sticky="w", pady=3)
        self.scratch_var = tk.IntVar(value=80)
        ctk.CTkSlider(adj2, from_=0, to=100, variable=self.scratch_var).grid(row=0, column=1, sticky="ew", padx=8)
        ctk.CTkLabel(adj2, textvariable=self.scratch_var, width=30).grid(row=0, column=2)

        # Quality
        ctk.CTkLabel(scroll, text="Chất lượng output", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(8,0))
        self.quality_var = tk.StringVar(value="4K Ultra HD")
        ctk.CTkComboBox(scroll, variable=self.quality_var,
                        values=["HD", "4K Ultra HD", "8K Ultra HD"],
                        state="readonly").pack(fill="x", padx=8, pady=4)

        # Nơi lưu
        ctk.CTkLabel(scroll, text="Nơi lưu kết quả", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(8,0))
        save_f = ctk.CTkFrame(scroll)
        save_f.pack(fill="x", padx=4, pady=4)
        self.save_dir_var = tk.StringVar(value=DEFAULT_SAVE_DIR)
        ctk.CTkLabel(save_f, textvariable=self.save_dir_var, text_color="gray").pack(side="left", fill="x", expand=True, padx=8)
        ctk.CTkButton(save_f, text="Chọn...", width=70,
                      command=lambda: self.save_dir_var.set(
                          filedialog.askdirectory() or self.save_dir_var.get())
                      ).pack(side="right", padx=8, pady=4)

        # ── BOTTOM: button + status ──
        bottom = ctk.CTkFrame(left, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", pady=4)
        self.btn = ctk.CTkButton(bottom, text="▶  XỬ LÝ AI",
                                 command=self._on_process,
                                 font=ctk.CTkFont(size=15, weight="bold"),
                                 height=44, fg_color="#7c4dff", hover_color="#5c35cc")
        self.btn.pack(pady=(4,2))
        self.status_lbl = ctk.CTkLabel(bottom, text="", text_color="#0a6",
                                       font=ctk.CTkFont(size=12))
        self.status_lbl.pack()

        # ── RIGHT: preview ──
        ctk.CTkLabel(right, text="XEM TRƯỚC", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=8, pady=(8,0))
        prev_f = ctk.CTkFrame(right, fg_color="#1a1a1a", border_width=2, border_color="#444")
        prev_f.pack(fill="both", expand=True, padx=4, pady=4)
        self.lbl_preview = ctk.CTkLabel(prev_f, text="(Chưa xử lý)", text_color="gray")
        self.lbl_preview.pack(expand=True)

        action_f = ctk.CTkFrame(right, fg_color="transparent")
        action_f.pack(fill="x", padx=4, pady=4)
        ctk.CTkButton(action_f, text="Lưu kết quả...", command=self._save_result).pack(side="left", padx=6)

        self._on_mode_change()

    # ── helpers ──────────────────────────────────────────────────────────────

    def _add_chk(self, parent, label, default=True):
        var = tk.BooleanVar(value=default)
        ctk.CTkCheckBox(parent, text=label, variable=var,
                        onvalue=True, offvalue=False).pack(anchor="w", padx=12, pady=2)
        return var

    def _on_mode_change(self):
        if self.mode_var.get() == "enhance":
            self.enhance_frame.pack(fill="x", padx=4, pady=4)
            self.restore_frame.pack_forget()
        else:
            self.restore_frame.pack(fill="x", padx=4, pady=4)
            self.enhance_frame.pack_forget()

    def _choose_src(self):
        path = filedialog.askopenfilename(
            title="Chọn ảnh",
            filetypes=[("Ảnh", "*.jpg *.jpeg *.png *.tif *.bmp"), ("Tất cả", "*.*")]
        )
        if path:
            self.src_path = path
            self.lbl_src.configure(text=os.path.basename(path))
            self._update_preview(Image.open(path))

    def _update_preview(self, img):
        try:
            w, h = img.size
            scale = min(500/w, 600/h, 1.0)
            thumb = img.resize((int(w*scale), int(h*scale)), Image.LANCZOS)
            self._preview_tk = ImageTk.PhotoImage(thumb)
            self.lbl_preview.configure(image=self._preview_tk, text="")
        except Exception:
            self.lbl_preview.configure(image=None, text="(Không thể xem trước)")

    def _collect_options(self):
        mode = self.mode_var.get()
        if mode == "enhance":
            return {
                "quality":          self.quality_var.get(),
                "retouch_level":    self.retouch_var.get(),
                "sharpen_level":    self.sharp_var.get(),
                "upscale_level":    self.upscale_var.get(),
                "do_face_restore":  self._chk_face.get(),
                "do_upscale":       self._chk_upscale.get(),
                "do_colorize":      self._chk_color.get(),
                "do_denoise":       self._chk_denoise.get(),
                "do_sharpen":       self._chk_sharp.get(),
            }
        else:
            return {
                "quality":           self.quality_var.get(),
                "scratch_reduction": self.scratch_var.get(),
                "do_face_restore":   self._chk_cf.get(),
                "do_colorize":       self._chk_deold.get(),
                "do_upscale":        self._chk_rs_up.get(),
                "upscale_factor":    2,
                "do_sharpen":        self._chk_rs_sh.get(),
            }

    def _on_process(self):
        if not self.src_path:
            messagebox.showwarning("Thiếu ảnh", "Bạn chưa chọn ảnh.")
            return
        mode   = self.mode_var.get()
        action = "enhance.process" if mode == "enhance" else "restore.process"
        opts   = self._collect_options()

        self.btn.configure(state="disabled", text="⏳ Đang xử lý...")
        self.status_lbl.configure(text="Đang chạy AI – có thể mất vài chục giây...", text_color="#06c")
        self.update_idletasks()

        def worker():
            try:
                img = Image.open(self.src_path).convert("RGB")
                req = Request(action=action, image=img, options=opts)
                resp = DISPATCHER.dispatch(req)
            except Exception as e:
                self.after(0, lambda: self._on_done(None, str(e)))
                return
            self.after(0, lambda: self._on_done(resp, None))

        threading.Thread(target=worker, daemon=True).start()

    def _on_done(self, resp, err):
        self.btn.configure(state="normal", text="▶  XỬ LÝ AI")
        if err or (resp and not resp.success):
            msg = err or resp.error
            self.status_lbl.configure(text="Lỗi: " + msg, text_color="#c00")
            messagebox.showerror("Lỗi xử lý AI", msg)
            return
        self._current_result = resp.output
        self._update_preview(resp.output.image)
        self.status_lbl.configure(text="✅ Xử lý xong!", text_color="#0a6")

    def _save_result(self):
        if self._current_result is None:
            messagebox.showinfo("Chưa có kết quả", "Hãy xử lý ảnh trước.")
            return
        path = filedialog.asksaveasfilename(
            title="Lưu ảnh kết quả",
            defaultextension=".jpg",
            filetypes=[("JPEG", "*.jpg"), ("PNG", "*.png")]
        )
        if not path:
            return
        fmt  = "png" if path.lower().endswith(".png") else "jpg"
        resp = DISPATCHER.dispatch(Request(
            action="export.save", image=None,
            options={"path": path, "format": fmt, "temp_result": self._current_result}
        ))
        if resp.success:
            self.status_lbl.configure(text="Đã lưu: " + path, text_color="#0a6")
            messagebox.showinfo("Đã lưu", path)
        else:
            messagebox.showerror("Lỗi khi lưu", resp.error)

# ------------------------------------------------------------------
# LayoutPreviewWindow
# ------------------------------------------------------------------
class LayoutPreviewWindow(ctk.CTkToplevel):
    MAX_H = 760

    def __init__(self, master, canvas_obj, default_out_path=None):
        super().__init__(master)
        self.title("Xem trước kết quả")
        self.canvas_obj = canvas_obj
        self.default_out_path = default_out_path
        self.saved_path = None
        self._temp_print_file = None

        img = canvas_obj.image
        w, h = img.size
        scale = min(1.0, self.MAX_H / float(h))
        disp_w, disp_h = int(w * scale), int(h * scale)
        thumb = img.resize((disp_w, disp_h), Image.LANCZOS)
        self._tk_img = ImageTk.PhotoImage(thumb)

        ctk.CTkLabel(self, text="Kích thước thực: %s x %s px" % (w, h)).pack(pady=(8, 0))
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.pack(padx=10, pady=10)
        ctk.CTkLabel(frame, image=self._tk_img, text="").pack()

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(pady=(0, 10))
        ctk.CTkButton(btn_row, text="LƯU FILE...", command=self.on_save).pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="IN TRỰC TIẾP", command=self.on_print).pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="Đóng (không lưu)", command=self._on_close).pack(side="left", padx=6)

        self.status_lbl = ctk.CTkLabel(self, text="", text_color="#0a6")
        self.status_lbl.pack(pady=(0, 8))
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.grab_set()

    def _dispatch_export(self, options):
        request = Request(
            action="export.save", image=None,
            options=dict(options, temp_result=self.canvas_obj),
        )
        return DISPATCHER.dispatch(request)

    def on_save(self):
        out_path = filedialog.asksaveasfilename(
            title="Lưu file kết quả",
            initialfile=os.path.basename(self.default_out_path) if self.default_out_path else "ket_qua.jpg",
            initialdir=os.path.dirname(self.default_out_path) if self.default_out_path else None,
            defaultextension=".jpg",
            filetypes=[("JPEG", "*.jpg"), ("PNG", "*.png")]
        )
        if not out_path:
            return
        fmt = "png" if out_path.lower().endswith(".png") else "jpg"
        resp = self._dispatch_export({"path": out_path, "format": fmt})
        if resp.success:
            self.saved_path = out_path
            self.status_lbl.configure(text="Đã lưu: %s" % out_path)
            messagebox.showinfo("Đã lưu", "Đã lưu file:\n%s" % out_path, parent=self)
        else:
            messagebox.showerror("Lỗi khi lưu", resp.error, parent=self)

    def on_print(self):
        if self.saved_path and os.path.exists(self.saved_path):
            print_path = self.saved_path
        else:
            if self._temp_print_file is None:
                import tempfile
                fd, tmp = tempfile.mkstemp(suffix=".jpg", prefix="xepanhthe_print_")
                os.close(fd)
                resp = self._dispatch_export({"path": tmp, "format": "jpg"})
                if not resp.success:
                    messagebox.showerror("Lỗi khi in", resp.error, parent=self)
                    return
                self._temp_print_file = tmp
            print_path = self._temp_print_file

        ok, msg = self._print_image(print_path)
        self.status_lbl.configure(text=msg, text_color=("#0a6" if ok else "#c00"))
        if ok:
            messagebox.showinfo("Đã gửi lệnh in", msg, parent=self)
        else:
            messagebox.showerror("Lỗi khi in", msg, parent=self)

    @staticmethod
    def _print_image(path):
        import platform
        system = platform.system()
        if system == "Windows":
            try:
                os.startfile(path, "print")
                return True, "Đã gửi lệnh in tới máy in mặc định."
            except Exception as e:
                return False, "Không thể in trên Windows: %s" % e
        else:
            try:
                import subprocess
                subprocess.run(["lpr", path], check=True)
                return True, "Đã gửi lệnh in (lpr) tới máy in mặc định."
            except Exception as e:
                return False, "Không thể in bằng lpr (%s)." % e

    def _on_close(self):
        if self._temp_print_file and os.path.exists(self._temp_print_file):
            try:
                os.remove(self._temp_print_file)
            except Exception:
                pass
        self.destroy()

# ============================================================
# UI - APP
# ============================================================

"""Cửa sổ chính (PipelineApp) – chỉ chứa logic khung và tab manager."""


class JsxTab(ctk.CTkFrame):
    """Tab chạy các JSX action trong Photoshop."""

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.registry = JsxRegistry()
        self.executor = JsxExecutor(self.registry)
        self._build_ui()

    def _build_ui(self):
        container = ctk.CTkFrame(self)
        container.pack(fill="both", expand=True, padx=6, pady=6)

        # -- Header --
        header = ctk.CTkFrame(container, fg_color="transparent")
        header.pack(fill="x", pady=(4, 8))
        ctk.CTkLabel(header, text="JSX Actions", font=ctk.CTkFont(weight="bold", size=14)).pack(side="left")
        ctk.CTkButton(header, text="\u21bb Làm mới", width=90, command=self._refresh).pack(side="right", padx=4)

        # -- Action list --
        list_frame = ctk.CTkFrame(container)
        list_frame.pack(fill="x", pady=4)
        ctk.CTkLabel(list_frame, text="Chọn action:").pack(anchor="w", padx=6, pady=(4, 0))
        self.action_var = tk.StringVar(value="")
        self.action_combo = ctk.CTkComboBox(list_frame, state="readonly", variable=self.action_var, values=[], width=360)
        self.action_combo.pack(fill="x", padx=6, pady=(2, 6))

        # -- Input image --
        input_frame = ctk.CTkFrame(container)
        input_frame.pack(fill="x", pady=4)
        ctk.CTkLabel(input_frame, text="Ảnh đầu vào (tùy chọn):").pack(anchor="w", padx=6, pady=(4, 0))
        img_row = ctk.CTkFrame(input_frame, fg_color="transparent")
        img_row.pack(fill="x", padx=6, pady=(2, 6))
        self.lbl_img = ctk.CTkLabel(img_row, text="(chưa chọn)", text_color="gray")
        self.lbl_img.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(img_row, text="Chọn ảnh...", width=100, command=self._choose_image).pack(side="right", padx=4)
        self._input_img = None

        # -- Params --
        ctk.CTkLabel(container, text="Tham số (JSON, tùy chọn):", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=6, pady=(8, 0))
        self.params_box = ctk.CTkTextbox(container, height=60)
        self.params_box.pack(fill="x", padx=6, pady=4)
        self.params_box.insert("0.0", "{}")

        # -- Run & Output --
        btn_row = ctk.CTkFrame(container, fg_color="transparent")
        btn_row.pack(fill="x", pady=8)
        ctk.CTkButton(btn_row, text="Chạy JSX", command=self._run_jsx, width=120).pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="\U0001F4C2 Mở thư mục JSX", command=self._open_jsx_dir, width=140).pack(side="left", padx=6)

        self.status = ctk.CTkLabel(container, text="", text_color="gray")
        self.status.pack(anchor="w", padx=6, pady=(4, 0))

        self._refresh()

    def _refresh(self):
        self.registry.refresh()
        names = self.registry.list_names()
        self.action_combo.configure(values=names)
        if names and not self.action_var.get():
            self.action_var.set(names[0])
        self.status.configure(text="%d action(s) được phát hiện." % len(names), text_color="gray")

    def _choose_image(self):
        p = filedialog.askopenfilename(title="Chọn ảnh đầu vào", filetypes=[("Images", "*.jpg *.jpeg *.png")])
        if p:
            self._input_img = Image.open(p)
            self.lbl_img.configure(text=os.path.basename(p))

    def _run_jsx(self):
        action = self.action_var.get()
        if not action:
            messagebox.showwarning("Thiếu action", "Bạn chưa chọn JSX action.")
            return
        try:
            params = json.loads(self.params_box.get("0.0", "end").strip() or "{}")
        except Exception as e:
            messagebox.showerror("Lỗi JSON", str(e))
            return
        self.status.configure(text="Đang chạy '%s'..." % action, text_color="#06c")
        self.update_idletasks()
        try:
            result = self.executor.execute(action, input_image=self._input_img, params=params)
            if result is not None:
                self.status.configure(text="Xong. Kết quả trả về ảnh %sx%s." % (result.size), text_color="#0a6")
            else:
                self.status.configure(text="Xong. Không có ảnh trả về.", text_color="#0a6")
        except Exception as e:
            self.status.configure(text="Lỗi: %s" % str(e), text_color="#c00")
            messagebox.showerror("Lỗi chạy JSX", str(e))

    def _open_jsx_dir(self):
        dirs = self.registry.script_dirs
        if dirs:
            d = dirs[0]
            if os.path.exists(d):
                os.startfile(d)
            else:
                messagebox.showinfo("Thư mục JSX", "Thư mục không tồn tại:\n%s" % d)
        else:
            messagebox.showinfo("Thư mục JSX", "Không tìm thấy thư mục Scripts của Photoshop.")


class PipelineApp(ctk.CTk):
    EXPANDED_W, EXPANDED_H = 680, 860
    MINI_W, MINI_H = 340, 50

    def __init__(self):
        super().__init__()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 1.0)
        self.geometry("%dx%d+200+120" % (self.EXPANDED_W, self.EXPANDED_H))
        self.is_mini = False

        self.title_bar = ctk.CTkFrame(self, fg_color="#2c3e50", height=36, corner_radius=0)
        self.title_bar.pack(fill="x", side="top")
        self.title_bar.pack_propagate(False)

        self.btn_toggle = ctk.CTkButton(
            self.title_bar, text="\u2261", width=36, fg_color="transparent",
            hover_color="#34495e", command=self.toggle_mini
        )
        self.btn_toggle.pack(side="left", padx=4, pady=2)

        ctk.CTkLabel(self.title_bar, text="Photo Anh Hồng", font=("Arial", 12, "bold"), text_color="white").pack(side="left", padx=8)

        ctk.CTkButton(
            self.title_bar, text="\u2715", width=36, fg_color="transparent",
            hover_color="#e74c3c", command=self.destroy
        ).pack(side="right", padx=4, pady=2)

        alpha_frame = ctk.CTkFrame(self.title_bar, fg_color="transparent")
        alpha_frame.pack(side="right", padx=6)
        ctk.CTkLabel(alpha_frame, text="Độ trong suốt:", font=("Arial", 10), text_color="#bbb").pack(side="left", padx=4)
        self.sld_alpha = ctk.CTkSlider(
            alpha_frame, from_=30, to=100, orientation="horizontal", width=100,
            command=self.update_alpha
        )
        self.sld_alpha.set(100)
        self.sld_alpha.pack(side="left", padx=4)

        self.title_bar.bind("<Button-1>", self.start_move)
        self.title_bar.bind("<B1-Motion>", self.do_move)

        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True)

        self.tabview = ctk.CTkTabview(self.body)
        self.tabview.pack(fill="both", expand=True, padx=4, pady=4)

        tab1 = self.tabview.add("1. Chỉnh ảnh chân dung")
        tab2 = self.tabview.add("2. Xếp lên tờ in")
        tab3 = self.tabview.add("3. JSX Actions")

        self.portrait_tab = PortraitTab(tab1, on_use_for_layout=self._use_portrait_for_layout)
        self.portrait_tab.pack(fill="both", expand=True)

        self.layout_tab = LayoutTab(tab2)
        self.layout_tab.pack(fill="both", expand=True)

        self.jsx_tab = JsxTab(tab3)
        self.jsx_tab.pack(fill="both", expand=True)
        tab4 = self.tabview.add("4. AI Enhance & Restore")
        self.ai_tab = AIEnhanceTab(tab4)
        self.ai_tab.pack(fill="both", expand=True)


        # Resize handle at bottom-right corner
        resize_handle = ctk.CTkFrame(self, width=16, height=16, corner_radius=0, fg_color="#34495e")
        resize_handle.place(relx=1.0, rely=1.0, anchor="se")
        resize_handle.bind("<Button-1>", self._start_resize)
        resize_handle.bind("<B1-Motion>", self._do_resize)
        self._resize_w = self.EXPANDED_W
        self._resize_h = self.EXPANDED_H

    def _start_resize(self, event):
        self._resize_w = self.winfo_width()
        self._resize_h = self.winfo_height()
        self._resize_x = event.x_root
        self._resize_y = event.y_root

    def _do_resize(self, event):
        dx = event.x_root - self._resize_x
        dy = event.y_root - self._resize_y
        new_w = max(self.MINI_W, self._resize_w + dx)
        new_h = max(self.MINI_H, self._resize_h + dy)
        self.geometry("%dx%d" % (new_w, new_h))

    def update_alpha(self, value):
        self.attributes("-alpha", float(value) / 100)

    def start_move(self, event):
        self._drag_x = event.x
        self._drag_y = event.y

    def do_move(self, event):
        dx = event.x - self._drag_x
        dy = event.y - self._drag_y
        self.geometry("+%d+%d" % (self.winfo_x() + dx, self.winfo_y() + dy))

    def toggle_mini(self):
        if self.is_mini:
            self.body.pack(fill="both", expand=True)
            self.geometry("%dx%d" % (self.EXPANDED_W, self.EXPANDED_H))
            self.is_mini = False
        else:
            self.body.pack_forget()
            self.geometry("%dx%d" % (self.MINI_W, self.MINI_H))
            self.is_mini = True

    def _use_portrait_for_layout(self, pil_img):
        self.layout_tab.set_source_image(pil_img)
        self.tabview.set("2. Xếp lên tờ in")
        if self.is_mini:
            self.toggle_mini()

# ============================================================
# UI - BOOTSTRAP
# ============================================================

"""Khởi tạo Dispatcher và các Adapter dùng chung."""

# Singleton instances
DISPATCHER = Dispatcher()
FS_ADAPTER = FileSystemAdapter(DISPATCHER)
# ============================================================
# MAIN ENTRY POINT
# ============================================================

"""Điểm chạy duy nhất của ứng dụng."""
import sys


def _check_dependencies():
    missing = []
    for pip_name, import_name in [
        ("Pillow", "PIL"), ("numpy", "numpy"),
        ("mediapipe==0.10.14", "mediapipe"),
    ]:
        try:
            __import__(import_name)
        except Exception:
            missing.append(pip_name)
    if missing:
        try:
            import tkinter as tk
            from tkinter import messagebox
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                "Thiếu thư viện",
                "Không thể chạy pipeline_app.py vì thiếu thư viện:\n\n"
                + "\n".join("  - " + m for m in missing)
                + "\n\nHay mo Command Prompt va chay:\n"
                "    pip install " + " ".join('"%s"' % m for m in missing)
            )
            root.destroy()
        except Exception:
            pass
        sys.exit(1)


_check_dependencies()


ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")


def _parse_silent_args():
    """Parse command line arguments for silent mode."""
    args = {}
    for arg in sys.argv[1:]:
        if arg.startswith("--"):
            if "=" in arg:
                key, value = arg[2:].split("=", 1)
                args[key] = value
            else:
                args[arg[2:]] = True
    return args


def run_silent_mode():
    """Che do chay khong UI (API mode). Doc request JSON, chay pipeline, luu ket qua."""
    args = _parse_silent_args()
    request_path = args.get("request")
    if not request_path or not os.path.exists(request_path):
        print("Silent mode: thieu --request=duong_dan_json")
        sys.exit(1)

    with open(request_path, "r", encoding="utf-8") as f:
        req_data = json.load(f)

    # Load image tu duong dan neu co
    img = None
    img_path = req_data.get("image_path")
    if img_path and os.path.exists(img_path):
        img = normalize(Image.open(img_path)).convert("RGB")

    request = Request(
        action=req_data.get("action", "portrait.process"),
        image=img,
        options=req_data.get("options", {}),
        metadata=req_data.get("metadata", {}),
    )

    response = DISPATCHER.dispatch(request)

    if not response.success:
        print("ERROR:", response.error)
        sys.exit(1)

    save_path = req_data.get("options", {}).get("save_path")
    if not save_path:
        # Processing-only callers do not request an output file.
        print("SUCCESS but no save_path")
        sys.exit(0)

    result_img = getattr(response.output, "image", None)
    if result_img is None:
        print("ERROR: no output image")
        sys.exit(1)

    kwargs = {"quality": 95}
    if _SRGB_ICC_BYTES:
        kwargs["icc_profile"] = _SRGB_ICC_BYTES
    try:
        with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(save_path))) as folder:
            staged = os.path.join(folder, "result" + os.path.splitext(save_path)[1])
            result_img.convert("RGB").save(staged, **kwargs)
            if not os.path.getsize(staged):
                raise ValueError("empty output image")
            os.replace(staged, save_path)
    except (OSError, ValueError, TypeError) as exc:
        print("ERROR:", exc)
        sys.exit(1)
    print("SUCCESS:", save_path)
    sys.exit(0)


def main():
    app = PipelineApp()
    app.mainloop()


if __name__ == "__main__":
    if "--silent" in sys.argv:
        run_silent_mode()
    else:
        main()
