/**
 * localService.ts – Thay thế geminiService.ts
 * Đổi import trong App.tsx:
 *   from './services/geminiService'  →  from './services/localService'
 * Tên hàm giữ nguyên, không sửa gì khác trong App.tsx.
 */

const API = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

// ─── Helper ──────────────────────────────────────────────────────────────────

async function post<T>(endpoint: string, body: object): Promise<T> {
  const res = await fetch(`${API}${endpoint}`, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? `Lỗi server: ${res.status}`);
  }
  return res.json() as T;
}

interface ApiResponse { image: string; message: string }

// ─── Map màu nền ─────────────────────────────────────────────────────────────

const BG_MAP: Record<string, string> = {
  White: 'White', Blue: 'Blue', Red: 'Red',
  Black: 'Black', Gray: 'Gray', Custom: 'Custom',
};

// ─── Public API – cùng tên hàm với geminiService.ts ─────────────────────────

export async function enhanceImageWithGemini(
  imageUrl: string, settings: any,
): Promise<string> {
  const { image } = await post<ApiResponse>('/enhance', {
    image:           imageUrl,
    quality:         settings.quality        ?? '4K Ultra HD',
    retouch_level:   settings.retouchLevel   ?? 65,
    sharpen_level:   settings.sharpenLevel   ?? 30,
    upscale_level:   settings.upscaleLevel   ?? 25,
    do_colorize:     settings.colorize       ?? true,
    do_face_restore: settings.hyperRealism   ?? true,
    do_upscale:      (settings.upscaleLevel ?? 25) > 0,
    do_denoise:      true,
    do_sharpen:      (settings.sharpenLevel ?? 30) > 0,
  });
  return image;
}

export async function generateIDPhotoWithGemini(
  imageUrl: string, settings: any,
): Promise<string> {
  const isCustom = settings.size === 'Custom' || settings.size === 'Tùy chỉnh';
  const { image } = await post<ApiResponse>('/id-photo', {
    image:            imageUrl,
    size:             settings.size,
    custom_width:     isCustom ? settings.customWidth  : null,
    custom_height:    isCustom ? settings.customHeight : null,
    background_color: BG_MAP[settings.backgroundColor] ?? 'White',
    custom_bg_hex:    settings.customBackgroundColor   ?? '#FFFFFF',
    skin_smoothing:   settings.skinSmoothing  ?? 60,
    fix_lighting:     settings.fixLighting    ?? true,
    dpi:              300,
  });
  return image;
}

export async function restoreImageWithGemini(
  imageUrl: string, settings: any,
): Promise<string> {
  const { image } = await post<ApiResponse>('/restore', {
    image:             imageUrl,
    quality:           settings.quality          ?? '4K Ultra HD',
    upscale_factor:    settings.upscaleFactor    ?? 2,
    scratch_reduction: settings.scratchReduction ?? 80,
    denoise_level:     settings.denoiseLevel     ?? 50,
    do_colorize:       settings.colorRestoration ?? true,
    do_face_restore:   settings.faceRestoration  ?? true,
    do_sharpen:        settings.sharpenArtifacts ?? true,
  });
  return image;
}
