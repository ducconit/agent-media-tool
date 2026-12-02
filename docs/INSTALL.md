# INSTALL.md — Cài đặt tool vào `./tools`

> Mục tiêu: **không cài global, không `sudo`**. Mọi dependency nằm trong `tools/`.
> Ngoại lệ duy nhất: app desktop (GIMP, Krita, WeftCut) và bản hệ thống khi không có bản portable.

---

## Auto-install khi thiếu tool (agent dùng)

Agent không hỏi từng lần — gọi helper, nó tự cài vào `tools/` và trả JSON:

```bash
python3 scripts/ensure_tool.py --list              # gpu_detected + policy từng tool
python3 scripts/ensure_tool.py --check-only ffmpeg # chỉ kiểm tra
python3 scripts/ensure_tool.py kinocut             # auto-install nếu thiếu
```

**Nguyên tắc ưu tiên:** nếu tool đã có trên máy (`PATH`, python hoặc node hệ thống) thì **dùng bản đó, không tải/copy vào `tools/`**. `tools/env.sh` vẫn giữ `$PATH` gốc nên các lệnh hệ thống gọi được bình thường. Helper tự kiểm tra hệ thống trước, rồi mới tới `./tools`.

| status | Agent làm gì |
|---|---|
| `already` (`source: system` hoặc `tools`) | Dùng bản có sẵn — **không cài, không copy** |
| `installed` | Verify rồi dùng; báo user đã cài cái gì |
| `failed` | Đọc stderr, đổi source/version, **không lặp y lệnh**; báo nếu vẫn lỗi |
| `needs_approval` | Hỏi user, rồi gọi lại với `--approved` |
| `unsupported` | Tool cần GPU nhưng máy không có → dùng fallback CPU (`STACK.md` §4) |

Policy: `auto` = pip vào `tools/venv`, npm vào `tools/node`, binary vào `tools/bin`, clone vào `tools/src`, model vào `tools/models`. `approval` = app desktop, build toolchain nặng, weights lớn. Không tool nào được cài ngoài `./tools`.

---

## 0. Khởi tạo môi trường

```bash
cd /path/to/agent-video-editor
source tools/env.sh          # Windows PowerShell: . .\tools\env.ps1

python3 --version            # >= 3.8 (3.11+ khuyến nghị cho kinocut)
node --version               # >= 22 cho HyperFrames
python3 -m venv tools/venv
source tools/env.sh          # load lại sau khi tạo venv
python -m pip install -U pip
```

`tools/env.sh` đặt:

- `PATH` ← `tools/bin`, `tools/node/node_modules/.bin`, `tools/venv/bin`
- `VIRTUAL_ENV` ← `tools/venv`
- `npm_config_prefix` ← `tools/node`, `npm_config_cache` ← `tools/cache/npm`
- `PIP_CACHE_DIR` ← `tools/cache/pip`
- `U2NET_HOME` ← `tools/models/u2net` (rembg / BiRefNet)

Kiểm tra:

```bash
echo "$VIRTUAL_ENV"          # .../tools/venv
npm config get prefix        # .../tools/node
python -c "import sys; print(sys.prefix)"   # .../tools/venv
```

---

## 1. Python tools

```bash
source tools/env.sh

# Bắt buộc
python -m pip install kinocut==2.2.0

# Ảnh CPU
python -m pip install pillow opencv-python-headless numpy pyvips

# Phụ trợ video
python -m pip install silero-vad
python -m pip install whisperx        # tuỳ chọn, nặng (torch); ưu tiên whisper.cpp ở §3
python -m pip install piper-tts       # tuỳ chọn

kino doctor
python -c "import PIL, cv2; print(PIL.__version__, cv2.__version__)"
```

`pyvips` cần thư viện hệ thống `libvips`. Nếu thiếu, bỏ qua — `sharp` (§2) hoặc Pillow đủ dùng.

### MCP config cho Kinocut

Dùng **đường dẫn tuyệt đối** tới binary trong venv (thay `/ABS/PATH` bằng đường dẫn thật của bạn):

```json
{
  "mcpServers": {
    "kinocut": {
      "command": "/ABS/PATH/tools/venv/bin/kino",
      "args": ["--mcp"]
    }
  }
}
```

Không dùng `uvx`/`pipx` ở đây vì chúng cài vào cache global.

---

## 2. Node tools

```bash
source tools/env.sh

npm install --prefix tools/node hyperframes
npm install --prefix tools/node sharp

tools/node/node_modules/.bin/hyperframes --version
```

Binary nằm ở `tools/node/node_modules/.bin/`, đã có trong PATH sau `env.sh`.

Skill cho agent (khác với dependency — skill được cài vào thư mục config của client, ví dụ `~/.claude/skills`):

```bash
npx skills add heygen-com/hyperframes
```

### ImageMagick MCP

```bash
source tools/env.sh
git clone https://github.com/bthurlow/imagemagick-mcp.git tools/src/imagemagick-mcp
cd tools/src/imagemagick-mcp
npm install
npm run build
# output: tools/src/imagemagick-mcp/dist/index.js
```

MCP config:

```json
{
  "mcpServers": {
    "imagemagick": {
      "command": "node",
      "args": ["/ABS/PATH/tools/src/imagemagick-mcp/dist/index.js"]
    }
  }
}
```

Yêu cầu ImageMagick 7 (`magick`) — xem §4.

---

## 3. FFmpeg / ffprobe (binary tĩnh về `tools/bin`)

Ưu tiên tải bản **static** rồi giải nén vào `tools/bin`. Nguồn tuỳ hệ điều hành:

- Linux: `johnvansickle.com/ffmpeg` hoặc `BtbN/FFmpeg-Builds` (GitHub releases)
- macOS: `evermeet.cx/ffmpeg` hoặc `osx-examples` builds
- Windows: `gyan.dev/ffmpeg/builds`

```bash
source tools/env.sh
# Thay <URL_TARBALL> bằng link bản tĩnh phù hợp với OS/arch của bạn
curl -fL "<URL_TARBALL>" -o tools/cache/ffmpeg-archive
mkdir -p tools/bin
tar -xf tools/cache/ffmpeg-archive -C tools/bin --strip-components=1
chmod +x tools/bin/ffmpeg tools/bin/ffprobe

ffmpeg -version | head -1
ffprobe -version | head -1
```

> ⚠️ Bản GPL có thể chứa codec patent (x264/x265). Chỉ dùng codec bạn được phép dùng.

Nếu không tìm được bản portable: `brew install ffmpeg` / `sudo apt install ffmpeg` — nhưng đây là phương án cuối, ghi rõ trong note của bạn.

---

## 4. ImageMagick 7

Ưu tiên binary portable đặt vào `tools/bin/` (trên Windows: zip từ imagemagick.org, giải nén vào `tools/bin/`). Nếu không có:

```bash
brew install imagemagick          # macOS
sudo apt-get install imagemagick  # Debian/Ubuntu (phương án cuối)
```

```bash
magick -version     # phải là ImageMagick 7 (lệnh là magick, không phải convert)
```

---

## 5. whisper.cpp (transcribe CPU)

```bash
source tools/env.sh
git clone https://github.com/ggml-org/whisper.cpp.git tools/src/whisper.cpp
cmake -S tools/src/whisper.cpp -B tools/src/whisper.cpp/build
cmake --build tools/src/whisper.cpp/build -j

cp tools/src/whisper.cpp/build/bin/whisper-cli tools/bin/    # hoặc symlink
bash tools/src/whisper.cpp/models/download-ggml-model.sh base
cp tools/src/whisper.cpp/models/ggml-base.bin tools/models/

whisper-cli -m tools/models/ggml-base.bin -f audio.wav -osrt
```

Máy yếu dùng `tiny` thay `base`. Tên binary tuỳ version: `whisper-cli` hoặc `main`.

---

## 5.1 GPU tier — chỉ khi máy hỗ trợ

```bash
source tools/env.sh
python3 scripts/ensure_tool.py --list | head -5        # gpu_detected: true/false

python3 scripts/ensure_tool.py rembg                   # CPU chạy được (u2netp), GPU nhanh hơn
python3 scripts/ensure_tool.py realesrgan              # unsupported nếu không có GPU
python3 scripts/ensure_tool.py comfyui                 # trả needs_approval (clone + requirements nặng)
python3 scripts/ensure_tool.py comfyui --approved      # sau khi user đồng ý
python3 scripts/ensure_tool.py comfyui-mcp

# Chạy ComfyUI local, không cloud
tools/venv/bin/python tools/src/ComfyUI/main.py --listen 127.0.0.1 --port 8188
```

Checkpoint / model weights để ở `tools/models/`. **License của từng model là riêng** — kiểm tra trước khi dùng thương mại. Không có GPU → `unsupported`, dùng fallback CPU trong `STACK.md` §4.

MCP config cho ComfyUI (cache npm vẫn nằm trong repo):

```json
{
  "mcpServers": {
    "comfyui": {
      "command": "npx",
      "args": ["-y", "comfyui-mcp"],
      "env": { "npm_config_cache": "/ABS/PATH/tools/cache/npm" }
    }
  }
}
```

---

## 6. Không cài được vào `tools/` (ngoại lệ)

| Tool | Lý do |
|---|---|
| GIMP 3.2+ / Krita 5.2+ | App desktop, plugin cài vào thư mục config của app; MCP server chạy localhost |
| WeftCut | Desktop app (macOS/Windows/Linux) |
| DaVinci Resolve | App thương mại; MCP chỉ có trong Studio $295 |
| ComfyUI / model generative | Cài local qua `ensure_tool.py comfyui` **khi có GPU**; không có → fallback CPU (`STACK.md` §4) |

Khi cài các app này, vẫn ghi rõ phiên bản vào `docs/STACK.md` và không dùng `sudo` trừ khi bắt buộc.

---

## 7. Kiểm tra sau khi cài

```bash
source tools/env.sh
command -v ffmpeg
command -v ffprobe
command -v kino
command -v hyperframes || tools/node/node_modules/.bin/hyperframes --version
command -v magick
python -c "import PIL, cv2, kinocut; print('python ok')"
kino doctor
python scripts/memory.py doctor
```

---

## 7.1. Cài studio (skills + MCP) vào harness

**Skills sống duy nhất ở `.agents/skills/`** (track trong git). Harness nào không đọc được chỗ
này thì nhận **một symlink thư mục** — không copy, không sinh bản thứ hai:

```
.agents/skills/<name>/SKILL.md      ← nguồn duy nhất
.claude/skills    -> ../.agents/skills      (Claude Code)
.opencode/skills  -> ../.agents/skills      (OpenCode)
```

Sửa 1 skill là mọi harness thấy ngay, không cần cài lại.

```bash
python3 scripts/install_harness.py                  # xem trước (mặc định dry-run)
python3 scripts/install_harness.py --apply          # tạo symlink trong repo
python3 scripts/install_harness.py --check          # kiểm tra link gãy / thiếu
python3 scripts/install_harness.py --target claude-code --apply
```

**Phạm vi repo, không cài global.** Studio (skills / rules / MCP) thuộc về repo này; script
không có tuỳ chọn `--global` và `mcp_config.py --out` bắt buộc nằm trong repo. Repo khác muốn
dùng thì clone/copy rồi chạy `--apply` cho chính repo đó.

| Target | Thư mục (trong repo) |
|---|---|
| `opencode` | `.opencode/skills` → `.agents/skills` |
| `claude-code` | `.claude/skills` → `.agents/skills` |
| `agents` | chính là nguồn (`.agents/skills`) |

- `--mode copy` cho máy không theo symlink (Windows): copy thật vào thư mục harness; sửa skill thì
  chạy lại lệnh.
- `--force` khi cần thay symlink trỏ sai, hoặc thay thư mục cũ **chỉ chứa symlink của repo**
  (trường hợp cài kiểu per-skill trước đây). Thư mục có skill lạ thì script báo `skip-real-dir`,
  không xoá.
- Sau khi harness thêm/bớt skill: `--check` trả `ok: false` khi link gãy.

MCP: sinh config **trong repo** rồi trỏ harness vào file đó — không sửa config global.

```bash
python3 scripts/mcp_config.py --client opencode      # stdout JSON
python3 scripts/mcp_config.py --client opencode --out .opencode/opencode.json
python3 scripts/mcp_config.py --client claude-code   # in lệnh `claude mcp add ...` (chạy trong repo)
```

`.agents/*` (trừ `.agents/skills/`), `.opencode/`, `.claude/` đã gitignore — symlink là cấu hình
của máy, skill mới là nội dung của repo.

## 8. Gỡ / cài lại

```bash
rm -rf tools/venv tools/node tools/src tools/models tools/cache
find tools/bin -mindepth 1 ! -name '.gitkeep' -delete
# gỡ skills đã nối vào harness (chỉ xoá symlink trỏ về repo này)
rm -f .opencode/skills/* .claude/skills/* .agents/skills/*
```

Sau đó chạy lại §0. Không xoá `tools/env.sh`, `tools/env.ps1`, `tools/README.md`.
