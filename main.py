# -*- coding: utf-8 -*-
"""
backend/main.py – FastAPI server (Track B)
==========================================
Thin wrapper: nhận request từ React → gọi đúng engine trong pipeline_app
→ trả base64. Không có logic xử lý ảnh ở đây.

Chạy:
    uvicorn backend.main:app --reload --port 8000
"""

from __future__ import annotations

import sys
import base64
import logging
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

# Import pipeline_app và đăng ký AI engines
import pipeline_app as pa
from shared.engine_ai_enhance import register_ai_engines
register_ai_engines()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from PIL import Image

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Photo Master API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Helpers ─────────────────────────────────────────────────────────────────

def decode_image(data_url: str) -> Image.Image:
    header, data = data_url.split(",", 1) if "," in data_url else ("", data_url)
    return Image.open(BytesIO(base64.b64decode(data))).convert("RGB")


def encode_image(img: Image.Image, quality: int = 92) -> str:
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/jpeg;base64,{b64}"


def make_context(image: Image.Image, options: dict) -> pa.Context:
    ctx         = pa.Context()
    ctx.image   = image
    ctx.options = options
    ctx.request = pa.Request(action="", source_path=None)
    return ctx


def dispatch(action: str, image: Image.Image, options: dict) -> Image.Image:
    ctx = make_context(image, options)
    ctx.request.action = action
    result = pa.DISPATCHER.dispatch(ctx)
    if result.image is None:
        raise RuntimeError(f"Pipeline '{action}' không trả về ảnh")
    return result.image


# ─── Schemas ─────────────────────────────────────────────────────────────────

class EnhanceRequest(BaseModel):
    image:          str
    quality:        str  = "4K Ultra HD"
    retouch_level:  int  = 65
    sharpen_level:  int  = 30
    upscale_level:  int  = 25
    do_colorize:    bool = True
    do_face_restore:bool = True
    do_upscale:     bool = True
    do_denoise:     bool = True
    do_sharpen:     bool = True


class IDPhotoRequest(BaseModel):
    image:            str
    size:             str   = "VN Passport (4x6)"
    custom_width:     float | None = None
    custom_height:    float | None = None
    background_color: str   = "White"
    custom_bg_hex:    str   = "#FFFFFF"
    skin_smoothing:   int   = 60
    fix_lighting:     bool  = True
    dpi:              int   = 300


class RestoreRequest(BaseModel):
    image:             str
    quality:           str  = "4K Ultra HD"
    upscale_factor:    int  = 2
    scratch_reduction: int  = 80
    denoise_level:     int  = 50
    do_colorize:       bool = True
    do_face_restore:   bool = True
    do_sharpen:        bool = True


class ProcessResponse(BaseModel):
    image:   str
    message: str = "OK"


# ─── Endpoints ───────────────────────────────────────────────────────────────

@app.get("/specs")
def get_specs():
    from shared.spec_database import list_specs
    return {"specs": list_specs()}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/enhance", response_model=ProcessResponse)
async def enhance(req: EnhanceRequest):
    try:
        img = decode_image(req.image)
        result = dispatch("enhance.process", img, req.model_dump(exclude={"image"}))
        return ProcessResponse(image=encode_image(result))
    except Exception as e:
        logger.exception("Enhance error")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/id-photo", response_model=ProcessResponse)
async def id_photo(req: IDPhotoRequest):
    try:
        img = decode_image(req.image)

        # Lấy spec từ shared.spec_database (giống pipeline_app)
        from shared.spec_database import get_spec, spec_from_cm
        if req.size == "Tùy chỉnh" and req.custom_width and req.custom_height:
            spec = spec_from_cm(req.custom_width, req.custom_height, dpi=req.dpi)
        else:
            spec = get_spec(req.size, dpi=req.dpi)
        if spec is None:
            raise HTTPException(400, f"Không tìm thấy spec: {req.size}")

        # Gọi pipeline id_photo.process đã có trong pipeline_app
        opts = req.model_dump(exclude={"image"})
        opts["spec"] = spec
        result = dispatch("id_photo.process", img, opts)
        return ProcessResponse(image=encode_image(result))
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("ID Photo error")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/restore", response_model=ProcessResponse)
async def restore(req: RestoreRequest):
    try:
        img    = decode_image(req.image)
        result = dispatch("restore.process", img, req.model_dump(exclude={"image"}))
        return ProcessResponse(image=encode_image(result))
    except Exception as e:
        logger.exception("Restore error")
        raise HTTPException(status_code=500, detail=str(e))
