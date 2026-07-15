# -*- coding: utf-8 -*-
"""
patch_pipeline_app.py
=====================
Chạy file này 1 lần để tự động vá pipeline_app.py.

    python patch_pipeline_app.py

File sẽ:
  1. Tạo pipeline_app.py.bak (bản dự phòng)
  2. Thêm 3 khối code vào đúng vị trí trong pipeline_app.py

Sau khi vá xong, pipeline_app.py chạy y hệt như trước CỘNG THÊM:
  - 4 action mới: enhance.process / enhance.process.export
                  restore.process  / restore.process.export
  - AI adapters: GFPGAN, Real-ESRGAN, CodeFormer, DeOldify
"""

import os
import shutil

TARGET = "pipeline_app.py"
BACKUP = "pipeline_app.py.bak"

# ─────────────────────────────────────────────────────────────────────────────
# 3 KHỐI CẦN CHÈN
# ─────────────────────────────────────────────────────────────────────────────

# KHỐI 1: import shared adapter – chèn SAU dòng "import rembg"
ANCHOR_1 = "except Exception:\n    rembg = None"
INSERT_1 = """
try:
    import sys as _sys
    import os as _os
    # Thêm thư mục chứa pipeline_app.py vào path để tìm được "shared/"
    _this_dir = _os.path.dirname(_os.path.abspath(__file__))
    if _this_dir not in _sys.path:
        _sys.path.insert(0, _this_dir)
    # Nếu pipeline_app.py nằm bên TRONG thư mục shared thì thêm cả thư mục cha
    _parent_dir = _os.path.dirname(_this_dir)
    if _os.path.isdir(_os.path.join(_parent_dir, "shared")) and _parent_dir not in _sys.path:
        _sys.path.insert(0, _parent_dir)
    from shared.ai_enhance_adapter import (
        GFPGANAdapter, RealESRGANAdapter, CodeFormerAdapter,
        DeOldifyAdapter, ImageUtilsAdapter,
        get_adapter, pick_face_restorer,
    )
    _HAS_AI_ADAPTERS = True
except Exception as _e:
    _HAS_AI_ADAPTERS = False
    print("CẢNH BÁO: shared/ai_enhance_adapter.py chưa có hoặc thiếu thư viện:", _e)
"""

# KHỐI 2: Enhance + Restore engine functions – chèn SAU def export_engine_run
ANCHOR_2 = """    context.temp_result = ExportResult(path=path, format=fmt)
    return context"""
INSERT_2 = """

# ─── ENHANCE ENGINE ──────────────────────────────────────────────────────────

def enhance_engine_run(context: Context, **kwargs) -> Context:
    \"\"\"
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
    \"\"\"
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
    \"\"\"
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
    \"\"\"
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
"""

# KHỐI 3: đăng ký action mới vào PIPELINES – chèn SAU dòng "export.save"
ANCHOR_3 = '    "export.save": [export_engine_run],'
INSERT_3 = """
    # ── AI Enhance & Restore (tích hợp mới) ──
    "enhance.process":        [enhance_engine_run],
    "enhance.process.export": [enhance_engine_run, export_engine_run],
    "restore.process":        [restore_engine_run],
    "restore.process.export": [restore_engine_run, export_engine_run],
"""

# KHỐI 4: class AIEnhanceTab – chèn SAU class LayoutTab (trước class LayoutPreviewWindow)
ANCHOR_4 = "# ------------------------------------------------------------------\n# LayoutPreviewWindow\n# ------------------------------------------------------------------"
INSERT_4 = '''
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
            tw, th = int(w*scale), int(h*scale)
            thumb = img.resize((tw, th), Image.LANCZOS)
            ctk_img = ctk.CTkImage(light_image=thumb, dark_image=thumb, size=(tw, th))
            self._preview_tk = ctk_img
            self.lbl_preview.configure(image=ctk_img, text="")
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

'''

# KHỐI 5: thêm tab4 vào PipelineApp – chèn SAU dòng jsx_tab.pack
ANCHOR_5 = "        self.jsx_tab = JsxTab(tab3)\n        self.jsx_tab.pack(fill=\"both\", expand=True)"
INSERT_5 = """
        tab4 = self.tabview.add("4. AI Enhance & Restore")
        self.ai_tab = AIEnhanceTab(tab4)
        self.ai_tab.pack(fill="both", expand=True)
"""

# ─────────────────────────────────────────────────────────────────────────────
# APPLY PATCH
# ─────────────────────────────────────────────────────────────────────────────

def patch():
    if not os.path.exists(TARGET):
        print(f"❌ Không tìm thấy {TARGET}. Hãy chạy file này cùng thư mục với pipeline_app.py.")
        return

    shutil.copy2(TARGET, BACKUP)
    print(f"✓ Đã sao lưu: {BACKUP}")

    with open(TARGET, "r", encoding="utf-8") as f:
        src = f.read()

    errors = []

    # ── Khối 1 ──
    if "from shared.ai_enhance_adapter import" in src:
        print("  (bỏ qua khối 1 – đã có)")
    elif ANCHOR_1 in src:
        src = src.replace(ANCHOR_1, ANCHOR_1 + INSERT_1, 1)
        print("✓ Khối 1: import AI adapters")
    else:
        errors.append("Không tìm thấy anchor khối 1 (dòng import rembg)")

    # ── Khối 2 ──
    if "def enhance_engine_run" in src:
        print("  (bỏ qua khối 2 – đã có)")
    elif ANCHOR_2 in src:
        src = src.replace(ANCHOR_2, ANCHOR_2 + INSERT_2, 1)
        print("✓ Khối 2: enhance_engine_run + restore_engine_run")
    else:
        errors.append("Không tìm thấy anchor khối 2 (cuối export_engine_run)")

    # ── Khối 3 ──
    if '"enhance.process"' in src:
        print("  (bỏ qua khối 3 – đã có)")
    elif ANCHOR_3 in src:
        src = src.replace(ANCHOR_3, ANCHOR_3 + INSERT_3, 1)
        print("✓ Khối 3: đăng ký PIPELINES mới")
    else:
        errors.append("Không tìm thấy anchor khối 3 (dòng export.save trong PIPELINES)")

    # ── Khối 4: AIEnhanceTab class ──
    if "class AIEnhanceTab" in src:
        print("  (bỏ qua khối 4 – đã có)")
    elif ANCHOR_4 in src:
        src = src.replace(ANCHOR_4, INSERT_4 + ANCHOR_4, 1)
        print("✓ Khối 4: class AIEnhanceTab (UI Tab 3)")
    else:
        errors.append("Không tìm thấy anchor khối 4 (# LayoutPreviewWindow)")

    # ── Khối 5: tab3 trong PipelineApp ──
    if '"4. AI Enhance & Restore"' in src:
        print("  (bỏ qua khối 5 – đã có)")
    elif ANCHOR_5 in src:
        src = src.replace(ANCHOR_5, ANCHOR_5 + INSERT_5, 1)
        print("✓ Khối 5: tab3 trong PipelineApp")
    else:
        errors.append("Không tìm thấy anchor khối 5 (self.layout_tab.pack)")

    if errors:
        print("\n❌ Lỗi – không patch được:")
        for e in errors:
            print("  •", e)
        print(f"\nBản gốc vẫn còn tại {BACKUP}. Không có thay đổi nào được lưu.")
        return

    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(src)

    print(f"\n✅ Patch thành công! {TARGET} đã được cập nhật.")
    print("   Thử chạy: python pipeline_app.py")
    print("   → Sẽ thấy Tab mới: '3. AI Enhance & Restore'")


if __name__ == "__main__":
    patch()
