# STACK.md — Toolchain media cho `agent-video-editor`

> Nguyên tắc: **CPU-first · local-first · open-source/free · deterministic · có guardrail**.
> Không GPU, không upload, không API trả phí. Mọi dependency nằm trong `tools/` — xem [`INSTALL.md`](INSTALL.md).

---

## 0. Capability detection (chạy đầu mỗi session)

```bash
source tools/env.sh
command -v ffmpeg  && ffmpeg -version | head -1
command -v ffprobe
python3 --version
node --version && npx --version
command -v magick || command -v convert
python3 -c "import PIL, cv2; print(PIL.__version__, cv2.__version__)" 2>/dev/null || true
if command -v nvidia-smi >/dev/null 2>&1 || command -v rocm-smi >/dev/null 2>&1; \
  then echo "GPU=YES"; else echo "GPU=NO"; fi
```

- `GPU=NO` → dùng CPU stack; tool ở §4 sẽ bị `ensure_tool` trả `unsupported` → dùng fallback CPU.
- `GPU=YES` → tool GPU ở §4 được phép dùng (local model, không credit). Luôn giữ CPU fallback nếu OOM/lỗi model.

Tool thiếu thì tự cài: `python3 scripts/ensure_tool.py <name>`. Helper **check máy trước** — có sẵn (`source: system`) thì dùng luôn, không tải vào `tools/`; chỉ cài khi thật sự thiếu. Xem [`INSTALL.md`](INSTALL.md).

---

## 1. Ma trận công cụ

| Công cụ | License | Chức năng chính | Giao tiếp với agent | CPU |
|---|---|---|---|---|
| **FFmpeg / ffprobe** | LGPL hoặc GPL (tuỳ build) | Cắt, nối, scale, pad, overlay, subtitle, loudness, encode | CLI; bọc bởi Kinocut | ✅ |
| **Kinocut** (`kino`) | Apache-2.0 | Typed FFmpeg + preflight + Video Receipt + QC | MCP stdio + Python `Client` + CLI | ✅ |
| **HyperFrames** | Apache-2.0 | HTML/CSS/JS → MP4 deterministic; motion graphic, caption | CLI + Agent Skills + plugin | ✅ (headless Chrome) |
| **whisper.cpp** | MIT | Transcribe word-level, SRT/VTT | CLI | ✅ (quantized) |
| **WhisperX** | BSD-3 | Transcript word-level chính xác; cần torch | CLI/Python | ✅ nhưng nặng |
| **Silero VAD** | MIT | Tìm đoạn có tiếng nói → cắt silence | Python | ✅ |
| **Piper TTS** | MIT | Voiceover local | CLI | ✅ (tuỳ chọn) |
| **demucs** (`htdemucs`) | MIT | Tách vocal / trống / bass / hoà âm → cover, karaoke, BGM ducking | Python (`scripts/stems.py`) | △ CPU ≈0.8× realtime; chiếm ~5.4 GB trong `tools/venv`; cần `torchcodec` |
| **numpy/ffmpeg beat** | BSD / LGPL | Beat detect → cắt clip theo nhịp (`scripts/beat_cut.py`) | Python | ✅ |
| **WeftCut** | MIT (FFmpeg kèm LGPL/GPL) | Editor timeline + MCP + diff/approve | MCP + desktop app | ✅ (tuỳ chọn) |
| **ImageMagick 7** (`magick`) | ImageMagick License | Resize, crop, text, overlay, watermark, batch | CLI + ImageMagick MCP | ✅ |
| **libvips / sharp / pyvips** | LGPL / Apache-2.0 | Thumbnail, downscale; streaming, RAM thấp | Node/Python binding | ✅ |
| **Pillow + OpenCV** | HPND / Apache-2.0 | Pixel, màu, mask, `grabCut`, `cv2.inpaint`, frame analysis | Python | ✅ |
| **GIMP MCP** | GPL-3.0 | Layer, selection, text, GEGL + `get_state_snapshot` | MCP (cần GIMP 3.2+) | ✅ (tuỳ chọn) |
| **ComfyUI + comfyui-mcp** | GPL-3.0 / MIT | Sinh & sửa ảnh/video local: inpaint, outpaint, img2img, ControlNet, WAN/LTX | MCP + UI | ❌ cần GPU |
| **rembg / BiRefNet** | MIT | Xoá nền, matting | CLI / Python | △ CPU (`u2netp`) / GPU tốt hơn |
| **Real-ESRGAN / GFPGAN** | BSD-3 / Apache-2.0 | Upscale 2–4×, phục hồi mặt | CLI / Python | ❌ cần GPU (CPU rất chậm) |
| **`scripts/image_qc.py`** | repo script | QC ảnh bằng **delta** + halo, đếm đốm (cv2 tuỳ chọn) | CLI JSON | ✅ |
| **`templates/project/retouch.py`** | repo template | Pipeline xóa đốm nhỏ theo stage, nhúng lesson đã học | CLI JSON | ✅ |

Cài đặt chi tiết từng cái: [`INSTALL.md`](INSTALL.md).

---

## 2. Cài đặt

Xem **[`INSTALL.md`](INSTALL.md)** — mọi thứ cài vào `./tools`, không cài global.

Tóm tắt:

```bash
source tools/env.sh
python3 -m venv tools/venv && source tools/env.sh
python -m pip install kinocut==2.2.0 pillow opencv-python-headless numpy pyvips silero-vad
npm install --prefix tools/node hyperframes sharp
kino doctor && python scripts/memory.py doctor
```

---

## 3. Cách dùng / recipes

> Giả thiết đã `source tools/env.sh` — các lệnh bên dưới dùng tên tool ngắn.

### FFmpeg cheatsheet

```bash
# Cắt chính xác (re-encode)
ffmpeg -ss 00:00:10 -i in.mp4 -t 20 -c:v libx264 -crf 18 -preset medium -c:a aac out/work/clip.mp4

# Cắt nhanh — CHỈ đúng keyframe
ffmpeg -ss 00:00:10 -to 00:00:30 -i in.mp4 -c copy out/work/clip-copy.mp4

# Nối
ffmpeg -f concat -safe 0 -i out/work/list.txt -c copy out/work/joined.mp4

# Reframe 16:9 → 9:16
ffmpeg -i in.mp4 -vf \
  "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2" \
  -c:a copy out/work/vertical.mp4

# Trích frame để inspect
ffmpeg -ss 00:00:03 -i in.mp4 -frames:v 1 out/review/frame-03.jpg

# Đốt subtitle
ffmpeg -i in.mp4 -vf "subtitles=out/work/subs.srt" -c:a copy out/captioned.mp4

# Loudness -16 LUFS
ffmpeg -i in.mp4 -af loudnorm=I=-16:TP=-1.5:LRA=11 -c:v copy out/work/normalized.mp4

# Probe
ffprobe -v error -show_entries format=duration,size \
  -show_entries stream=codec_name,width,height,r_frame_rate -of json in.mp4
```

### Kinocut

```python
from kinocut import Client
c = Client()
info = c.video_info("in.mp4")
```

```bash
kino direct "cắt đoạn im lặng rồi thêm caption" -i in.mp4 -o out/final/x.mp4
# thêm --apply chỉ sau khi user duyệt
```

Golden path: `video_info` → `video_doctor` → hot-path tool (`video_trim`, `video_merge`, `video_add_text`, `video_add_audio`, `video_extract_frame`, `video_shorts`) hoặc `list_operations` → `describe_operation` → family call → output path mới → `kino release-checkpoint` → xin user review. Mặc định 8 tool; bật thêm: `KINOCUT_TOOLS=profile:shorts` hoặc `all`.

### HyperFrames

```bash
npx skills add heygen-com/hyperframes
npx hyperframes init my-video
cd my-video
npx hyperframes preview
npx hyperframes render
npx hyperframes add data-chart
```

```html
<div id="stage" data-composition-id="intro" data-start="0" data-width="1920" data-height="1080">
  <h1 class="clip" data-start="1" data-duration="4" data-track-index="0">Launch day</h1>
  <audio data-start="0" data-duration="6" data-track-index="1" src="music.wav"></audio>
</div>
```

Skill: `/hyperframes` (đọc đầu), `/hyperframes-cli`, `/hyperframes-registry`, `/media-use`, `/reverse-any-video`.

### Transcribe / VAD / TTS

```bash
whisper-cli -m tools/models/ggml-base.bin -f out/work/select.wav -osrt
python -c "from silero_vad import load_silero_vad, read_audio, get_speech_timestamps; \
print(get_speech_timestamps(read_audio('audio.wav'), load_silero_vad()))"
```

### ImageMagick / vips / OpenCV

```bash
magick in.png -background white -alpha remove -alpha off out/work/flat.png
magick -size 1200x630 xc:'#0f172a' -gravity center -pointsize 64 \
  -fill white -annotate 0 'Launch day' out/work/card.png
python -c "import pyvips; pyvips.Image.new_from_file('big.jpg', access='sequential').thumbnail_image(1200).write_to_file('out/work/thumb.webp')"
```

```python
from PIL import Image
import cv2
im = Image.open("in.png")
im.resize((im.width*2, im.height*2), Image.Resampling.LANCZOS).save("out/work/x2.png")
bgr = cv2.imread("in.png")
mask = cv2.imread("mask.png", cv2.IMREAD_GRAYSCALE)
cv2.imwrite("out/work/inpaint.png", cv2.inpaint(bgr, mask, 3, cv2.INPAINT_TELEA))
```

### Recipe A — podcast → Short có caption

```bash
python scripts/speech_ranges.py in.wav > out/work/ranges.json      # Silero VAD
ffmpeg -ss 00:12:03 -i in.mp4 -t 45 -c:v libx264 -crf 20 -c:a aac out/work/select.mp4
whisper-cli -m tools/models/ggml-base.bin -f out/work/select.wav -osrt
ffmpeg -i out/work/select.mp4 \
  -vf "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,subtitles=out/work/select.srt" \
  -c:a copy out/work/vertical.mp4
ffmpeg -ss 3 -i out/work/vertical.mp4 -frames:v 1 out/review/frame-03.jpg
ffmpeg -i out/work/vertical.mp4 -af loudnorm=I=-16:TP=-1.5:LRA=11 -c:v copy out/final/short.mp4
```

### Recipe B — thumbnail từ frame

```bash
ffmpeg -ss 5 -i in.mp4 -frames:v 1 out/work/thumb-src.jpg
magick out/work/thumb-src.jpg -resize 1280x720^ -gravity center -extent 1280x720 \
  -fill 'rgba(0,0,0,0.45)' -draw 'rectangle 0,540 1280,720' \
  -fill white -pointsize 64 -gravity south -annotate +0+40 'LAUNCH DAY' \
  out/final/thumbnail.jpg
```

### Recipe C — xoá nền không ML

```bash
ffmpeg -i in.mp4 -vf "colorkey=0x00FF00:0.35:0.12" -c:a copy out/work/keyed.mp4
# nền phức tạp hơn: cv2.grabCut (xem snippet ở trên)
```

### Recipe D — xoá tàn nhang / đốm tối nhỏ (pipeline dùng lại)

```bash
cp templates/project/retouch.example.json projects/<slug>/retouch.json
# sửa "source" + ROI + exclude cho ảnh của bạn
python3 templates/project/retouch.py --config projects/<slug>/retouch.json --stage analyze
# inspect out/work/analyze-mask-overlay.png + analyze-mask-zoom.png
python3 templates/project/retouch.py --config projects/<slug>/retouch.json --stage pass2
# inspect out/work/pass2-{telea,ns}-crop.png
python3 templates/project/retouch.py --config projects/<slug>/retouch.json \
  --stage finalize --variant pass2-telea
```

`pass1` dùng ngưỡng strict (blackhat 9 / diff 6), `pass2` dùng ngưỡng mềm hơn
(blackhat 6 / diff 4) — chính là lesson từ session trước. `finalize` tự gọi `image_qc.py`;
QC fail thì **không xuất file final**. Không cần viết lại 6 script cho mỗi ảnh.

---

## 4. GPU tier — dùng khi máy hỗ trợ

Detect: `python3 scripts/ensure_tool.py --list` → `gpu_detected: true`. Nếu `false`, tool GPU trả `unsupported` → dùng fallback CPU.

| Tool GPU | Dùng cho | Cài (local, vào `tools/`) | Fallback CPU |
|---|---|---|---|
| ComfyUI + `comfyui-mcp` | inpaint/outpaint, img2img, ControlNet, WAN/LTX clip | `python3 scripts/ensure_tool.py comfyui` (approval) rồi `comfyui-mcp` | HyperFrames + `cv2.inpaint` / `grabCut` |
| Real-ESRGAN / GFPGAN | upscale 2–4×, phục hồi mặt | `python3 scripts/ensure_tool.py realesrgan` | Lanczos (`pyvips` / Pillow) |
| rembg / BiRefNet | xoá nền, matting | `python3 scripts/ensure_tool.py rembg` | `u2netp` trên CPU, hoặc `colorkey` / `grabCut` |
| WAN 2.2 / LTX-Video / HunyuanVideo | sinh clip local | ComfyUI workflow + model | HyperFrames (HTML → MP4) |

**Vẫn không dùng:** cloud generator có credit (Sora/Veo/Runway), Remotion (source-available), OpenChatCut / SupoClip (AGPL), DaVinci Studio ($295) — xem license §5. Model weights có license riêng: kiểm tra trước khi dùng thương mại.

---

## 5. License cần nhớ

| Nhóm | License |
|---|---|
| FFmpeg | LGPL hoặc GPL tuỳ build |
| Kinocut, HyperFrames, sharp, OpenCV, Silero VAD, whisper.cpp | Apache-2.0 / MIT |
| ImageMagick MCP, Krita MCP, rembg | MIT / CC0 |
| GIMP MCP, ComfyUI | GPL-3.0 |
| OpenChatCut, SupoClip | AGPL-3.0 |
| Model weights | Mỗi model license riêng — kiểm tra trước khi dùng |

"Free tool" ≠ "free model/credit". Ở stack này không có credit nào.

---

## 6. Layout output, project & bộ nhớ

Xem **[`PROJECTS.md`](PROJECTS.md)** cho cấu trúc project. Job rời rạc dùng root `out/`.

```text
tools/               # mọi dependency (gitignore)
data/agent.db        # experiences / rules / preferences / runs / QC
db/schema.sql        # schema
scripts/memory.py    # CLI duy nhất để đọc/ghi DB (tự register project)
scripts/ensure_tool.py   # tự cài tool thiếu (check máy trước)
scripts/image_qc.py  # QC ảnh delta + halo
scripts/media_report.py  # HTML report + auto-open browser trên CLI
scripts/mcp_config.py    # sinh MCP config theo client
rules/ .agents/skills/ mcp/   # module rule, SKILL.md, template MCP
templates/project/   # skeleton copy sang project mới (gồm retouch.py + retouch.example.json)
projects/            # GITIGNORED — dữ liệu của user
out/{work,final,review,receipts}/   # job không thuộc project
```

- **Không ghi đè input.** Mọi tool ghi file mới.
- Tên file deterministic: `<source-stem>__<op>__<timestamp>.<ext>`.
- Job quan trọng lưu receipt (`kino` tự tạo Video Receipt) + `run`/`check` trong DB.
- Không sửa `data/agent.db` bằng SQL tay — dùng `python scripts/memory.py`. Xem [`LEARNING.md`](LEARNING.md).

---

## 7. Vòng lặp bắt buộc

```text
plan → preflight → render → extract frame → inspect → fix → render lại → QC → xin review
```

Agent không được trả "xong" khi chưa inspect frame và chưa chạy QC (đen, im lặng, loudness).

---

## 8. Tham khảo

- [`VISION.md`](VISION.md) · [`INSTALL.md`](INSTALL.md) · [`PROJECTS.md`](PROJECTS.md) · [`LEARNING.md`](LEARNING.md) · [`AGENTS.md`](AGENTS.md)
- `../rules/`, `../.agents/skills/` (nguồn duy nhất của skill), `../mcp/` — module hành vi, skill, template MCP của studio
- Kinocut: https://kinocut.dev/llms.txt · https://github.com/KyaniteLabs/kinocut
- HyperFrames: https://github.com/heygen-com/hyperframes · https://hyperframes.heygen.com
- ImageMagick MCP: https://github.com/bthurlow/imagemagick-mcp
- WeftCut: https://github.com/WeftCut/WeftCut
- Index skill: https://github.com/vargHQ/awesome-ai-video-agents · https://github.com/zhuyansen/awesome-claude-video-skills
- So sánh MCP ảnh: https://github.com/a1adams/mcp-servers-for-image-editing
