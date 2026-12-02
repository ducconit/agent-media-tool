#!/usr/bin/env python3
"""Kiểm tra và TỰ CÀI tool bị thiếu vào ./tools — không bao giờ cài global.

Dùng:
  python3 scripts/ensure_tool.py --list
  python3 scripts/ensure_tool.py kinocut
  python3 scripts/ensure_tool.py hyperframes
  python3 scripts/ensure_tool.py --check-only ffmpeg

Output JSON. status:
  already       — tool đã có trên máy (system hoặc ./tools) → dùng luôn, KHÔNG cài/copy
  installed     — đã cài xong vào ./tools (agent verify rồi dùng)
  failed        — cài lỗi; đọc stderr, đổi tham số/source, không lặp y lệnh
  needs_approval— nằm ngoài danh sách auto (app desktop/toolchain/cache lớn)
                  phải hỏi user, hoặc gọi lại với --approved sau khi user đồng ý
  unsupported   — tool cần GPU nhưng máy không phát hiện được GPU → dùng fallback CPU
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUTO = "auto"
APPROVAL = "approval"

# Mọi tool đều local/free/OSS. Tool GPU chỉ cài khi máy có GPU (xem has_gpu).
REGISTRY = {
    "kinocut": {
        "check": ["tools/venv/bin/python -c 'import kinocut'"],
        "install": [
            "test -x tools/venv/bin/python || python3 -m venv tools/venv",
            "tools/venv/bin/python -m pip install kinocut==2.2.0",
        ],
        "verify": ["tools/venv/bin/python -c 'import kinocut'"],
        "policy": AUTO,
        "note": "MCP: /ABS/PATH/tools/venv/bin/kino --mcp",
    },
    "pillow": {
        "check": ["tools/venv/bin/python -c 'import PIL'"],
        "install": [
            "test -x tools/venv/bin/python || python3 -m venv tools/venv",
            "tools/venv/bin/python -m pip install pillow",
        ],
        "verify": ["tools/venv/bin/python -c 'import PIL; print(PIL.__version__)'"],
        "policy": AUTO,
        "note": "",
    },
    "opencv": {
        "check": ["tools/venv/bin/python -c 'import cv2'"],
        "install": [
            "test -x tools/venv/bin/python || python3 -m venv tools/venv",
            "tools/venv/bin/python -m pip install opencv-python-headless numpy",
        ],
        "verify": ["tools/venv/bin/python -c 'import cv2; print(cv2.__version__)'"],
        "policy": AUTO,
        "note": "Dùng bản headless cho server không có display.",
    },
    "pyvips": {
        "check": ["tools/venv/bin/python -c 'import pyvips'"],
        "install": [
            "test -x tools/venv/bin/python || python3 -m venv tools/venv",
            "tools/venv/bin/python -m pip install pyvips",
        ],
        "verify": ["tools/venv/bin/python -c 'import pyvips'"],
        "policy": AUTO,
        "note": "Nếu import được nhưng chạy lỗi 'libvips not found' → cần system libvips, hỏi user.",
    },
    "silero-vad": {
        "check": ["tools/venv/bin/python -c 'import silero_vad'"],
        "install": [
            "test -x tools/venv/bin/python || python3 -m venv tools/venv",
            "tools/venv/bin/python -m pip install silero-vad",
        ],
        "verify": ["tools/venv/bin/python -c 'import silero_vad'"],
        "policy": AUTO,
        "note": "",
    },
    "piper": {
        "check": ["test -x tools/venv/bin/piper"],
        "install": [
            "test -x tools/venv/bin/python || python3 -m venv tools/venv",
            "tools/venv/bin/python -m pip install piper-tts",
        ],
        "verify": ["tools/venv/bin/piper --help"],
        "policy": AUTO,
        "note": "TTS local, tuỳ chọn.",
    },
    "hyperframes": {
        "check": ["test -x tools/node/node_modules/.bin/hyperframes"],
        "install": [
            "source tools/env.sh && npm install --prefix tools/node hyperframes",
        ],
        "verify": ["tools/node/node_modules/.bin/hyperframes --version"],
        "policy": AUTO,
        "note": "Cần Node >= 22. Skill: npx skills add heygen-com/hyperframes",
    },
    "sharp": {
        "check": ["test -d tools/node/node_modules/sharp"],
        "install": ["source tools/env.sh && npm install --prefix tools/node sharp"],
        "verify": [
            "node -e \"require('./tools/node/node_modules/sharp'); console.log('sharp ok')\""
        ],
        "policy": AUTO,
        "note": "",
    },
    "imagemagick-mcp": {
        "check": ["test -f tools/src/imagemagick-mcp/dist/index.js"],
        "install": [
            "test -d tools/src/imagemagick-mcp || git clone https://github.com/bthurlow/imagemagick-mcp.git tools/src/imagemagick-mcp",
            "cd tools/src/imagemagick-mcp && source ../../tools/env.sh && npm install && npm run build",
        ],
        "verify": ["test -f tools/src/imagemagick-mcp/dist/index.js"],
        "policy": AUTO,
        "note": "Cần ImageMagick 7 (magick) — xem tool 'magick'. MCP: node /ABS/PATH/tools/src/imagemagick-mcp/dist/index.js",
    },
    "ffmpeg": {
        "check": ["test -x tools/bin/ffmpeg && tools/bin/ffmpeg -version"],
        "install": [
            "test -x tools/venv/bin/python || python3 -m venv tools/venv",
            "mkdir -p tools/bin",
            "tools/venv/bin/python -m pip install imageio-ffmpeg",
            "ln -sf \"$(tools/venv/bin/python -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')\" tools/bin/ffmpeg",
        ],
        "verify": ["tools/bin/ffmpeg -version"],
        "policy": AUTO,
        "note": "imageio-ffmpeg chỉ có ffmpeg, KHÔNG có ffprobe. Nếu cần ffprobe → hỏi user (docs/INSTALL.md §3).",
    },
    "whispercpp": {
        "check": ["test -x tools/bin/whisper-cli"],
        "install": [
            "command -v cmake || { echo 'cmake missing'; exit 1; }",
            "test -d tools/src/whisper.cpp || git clone https://github.com/ggml-org/whisper.cpp.git tools/src/whisper.cpp",
            "cmake -S tools/src/whisper.cpp -B tools/src/whisper.cpp/build",
            "cmake --build tools/src/whisper.cpp/build -j",
            "cp tools/src/whisper.cpp/build/bin/whisper-cli tools/bin/",
        ],
        "verify": ["tools/bin/whisper-cli --help"],
        "policy": APPROVAL,
        "note": "Cần cmake + build toolchain; model tải riêng vào tools/models. Hỏi user trước.",
    },
    "magick": {
        "check": ["command -v magick && magick -version | grep -q 'ImageMagick 7'"],
        "install": [],
        "verify": [],
        "policy": APPROVAL,
        "note": "Không có bản cài local đáng tin trong repo — xin user chọn: binary portable vào tools/bin hay brew/apt (docs/INSTALL.md §4).",
    },
    "whisperx": {
        "check": ["tools/venv/bin/python -c 'import whisperx'"],
        "install": [
            "test -x tools/venv/bin/python || python3 -m venv tools/venv",
            "tools/venv/bin/python -m pip install whisperx",
        ],
        "verify": ["tools/venv/bin/python -c 'import whisperx'"],
        "policy": APPROVAL,
        "note": "Kéo torch (rất nặng). Ưu tiên whispercpp. Hỏi user trước.",
    },
    "demucs": {
        "check": ["tools/venv/bin/python -c 'import demucs'", "command -v demucs"],
        "install": [
            "test -x tools/venv/bin/python || python3 -m venv tools/venv",
            "tools/venv/bin/python -m pip install 'demucs==4.0.1' soundfile torchcodec",
        ],
        "verify": ["tools/venv/bin/python -c 'import demucs; print(demucs.__version__)'"],
        "policy": APPROVAL,
        "requires_gpu": False,
        "note": "Tách vocal/hoà âm (htdemucs, MIT). Kéo torch ~5.4GB trong ./tools/venv. CẦN torchcodec: demucs 4.0.1 + torchaudio mới sẽ lỗi 'TorchCodec is required' khi lưu wav. CPU test: audio 8s → 6.5s. Dùng scripts/stems.py.",
    },
    # ---- GPU tier: chỉ dùng khi máy hỗ trợ ----
    "rembg": {
        "check": ["tools/venv/bin/python -c 'import rembg'"],
        "install": [
            "test -x tools/venv/bin/python || python3 -m venv tools/venv",
            "tools/venv/bin/python -m pip install rembg onnxruntime",
        ],
        "verify": ["tools/venv/bin/python -c 'import rembg'"],
        "policy": AUTO,
        "requires_gpu": False,
        "note": "Chạy được CPU với model u2netp; model lớn/BiRefNet cần GPU. U2NET_HOME nằm trong tools/env.sh.",
    },
    "realesrgan": {
        "check": ["tools/venv/bin/python -c 'import realesrgan'"],
        "install": [
            "test -x tools/venv/bin/python || python3 -m venv tools/venv",
            "tools/venv/bin/python -m pip install realesrgan",
        ],
        "verify": ["tools/venv/bin/python -c 'import realesrgan'"],
        "policy": AUTO,
        "requires_gpu": True,
        "note": "Weights tải vào tools/models. Không có GPU → dùng Lanczos (pyvips/Pillow).",
    },
    "comfyui": {
        "check": ["test -f tools/src/ComfyUI/main.py"],
        "install": [
            "test -x tools/venv/bin/python || python3 -m venv tools/venv",
            "test -d tools/src/ComfyUI || git clone https://github.com/comfyanonymous/ComfyUI.git tools/src/ComfyUI",
            "tools/venv/bin/python -m pip install -r tools/src/ComfyUI/requirements.txt",
            "mkdir -p tools/models",
        ],
        "verify": ["test -f tools/src/ComfyUI/main.py"],
        "policy": APPROVAL,
        "requires_gpu": True,
        "note": "Clone + requirements nặng; user tải checkpoint vào tools/models rồi chạy main.py --port 8188.",
    },
    "comfyui-mcp": {
        "check": ["test -f tools/node/node_modules/comfyui-mcp/package.json"],
        "install": ["source tools/env.sh && npm install --prefix tools/node comfyui-mcp"],
        "verify": ["test -f tools/node/node_modules/comfyui-mcp/package.json"],
        "policy": AUTO,
        "requires_gpu": True,
        "note": "Cần ComfyUI chạy ở 127.0.0.1:8188. npm cache nằm ở tools/cache/npm.",
    },
}


# Tool có sẵn trên máy (PATH / python / node hệ thống) → dùng luôn, KHÔNG copy vào tools/.
SYSTEM_CHECKS = {
    "kinocut": ["command -v kino", "python3 -c 'import kinocut'"],
    "pillow": ["python3 -c 'import PIL'"],
    "opencv": ["python3 -c 'import cv2'"],
    "pyvips": ["python3 -c 'import pyvips'"],
    "silero-vad": ["python3 -c 'import silero_vad'"],
    "piper": ["command -v piper"],
    "hyperframes": ["command -v hyperframes"],
    "sharp": ["node -e \"require.resolve('sharp')\""],
    "imagemagick-mcp": [],
    "ffmpeg": ["command -v ffmpeg"],
    "whispercpp": ["command -v whisper-cli", "command -v whisper"],
    "magick": ["command -v magick"],
    "whisperx": ["python3 -c 'import whisperx'"],
    "rembg": ["command -v rembg", "python3 -c 'import rembg'"],
    "realesrgan": ["command -v realesrgan-ncnn-vulkan", "python3 -c 'import realesrgan'"],
    "comfyui": [],
    "comfyui-mcp": ["command -v comfyui-mcp"],
}


def emit(payload):
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def bash(command, timeout=600):
    try:
        result = subprocess.run(
            ["bash", "-c", command], cwd=ROOT, capture_output=True, text=True, timeout=timeout
        )
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", "timeout sau 600s"


def all_ok(commands):
    return all(bash(c)[0] == 0 for c in commands)


def detect_existing(name, entry):
    """Ưu tiên tool có sẵn trên máy, sau đó mới tới bản trong ./tools."""
    for source, commands in (
        ("system", SYSTEM_CHECKS.get(name, [])),
        ("tools", entry["check"]),
    ):
        for command in commands:
            code, stdout, _ = bash(command)
            if code == 0:
                return {
                    "source": source,
                    "command": command,
                    "value": stdout.strip(),
                }
    return None


def has_gpu():
    """Nvidia / ROCm / Apple Metal — trả True nếu phát hiện được thiết bị GPU."""
    probes = [
        "nvidia-smi -L",
        "rocm-smi --showproductname",
        "test \"$(uname -s)\" = Darwin && sysctl -n machdep.cpu.brand_string | grep -qi apple",
    ]
    return any(bash(c)[0] == 0 for c in probes)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("tool", nargs="?", help="Tên tool trong registry")
    parser.add_argument("--list", action="store_true", help="Liệt kê tool + policy")
    parser.add_argument("--check-only", action="store_true", help="Chỉ kiểm tra, không cài")
    parser.add_argument("--approved", action="store_true", help="Đã có user đồng ý (cho tool approval)")
    args = parser.parse_args()

    if args.list:
        gpu = has_gpu()
        emit({
            "gpu_detected": gpu,
            "tools": {
                name: {
                    "policy": e["policy"],
                    "requires_gpu": e.get("requires_gpu", False),
                    "note": e["note"],
                }
                for name, e in REGISTRY.items()
            },
        })
        return

    if not args.tool:
        parser.error("Cần tên tool (hoặc --list)")

    entry = REGISTRY.get(args.tool)
    if not entry:
        emit({"error": f"Tool '{args.tool}' không có trong registry", "available": sorted(REGISTRY)})
        raise SystemExit(2)

    if entry.get("requires_gpu") and not has_gpu():
        emit({
            "tool": args.tool,
            "status": "unsupported",
            "reason": "Không phát hiện GPU (nvidia-smi / rocm-smi / Apple Metal).",
            "fallback": "Dùng tool CPU tương ứng — xem docs/STACK.md §4.",
            "note": entry["note"],
        })
        return

    existing = detect_existing(args.tool, entry)
    if existing:
        emit({
            "tool": args.tool,
            "status": "already",
            "source": existing["source"],
            "found_via": existing["command"],
            "value": existing["value"],
            "action": "dùng bản có sẵn — KHÔNG tải/copy vào tools/",
            "note": entry["note"],
        })
        return

    if args.check_only:
        emit({
            "tool": args.tool,
            "status": "missing",
            "policy": entry["policy"],
            "action": "sẽ cài vào ./tools (chỉ khi chưa có bản hệ thống)",
            "note": entry["note"],
        })
        return

    if entry["policy"] == APPROVAL and not args.approved:
        emit({
            "tool": args.tool,
            "status": "needs_approval",
            "reason": entry["note"],
            "hint": "Hỏi user, sau đó gọi lại với --approved",
        })
        return

    if not entry["install"]:
        emit({"tool": args.tool, "status": "needs_approval", "reason": entry["note"]})
        return

    log = []
    for command in entry["install"]:
        code, stdout, stderr = bash(command)
        log.append({"command": command, "exit": code, "stdout": stdout[-2000:], "stderr": stderr[-2000:]})
        if code != 0:
            emit({
                "tool": args.tool, "status": "failed", "policy": entry["policy"],
                "note": entry["note"], "log": log,
            })
            raise SystemExit(1)

    if entry["verify"] and not all_ok(entry["verify"]):
        emit({
            "tool": args.tool, "status": "failed", "reason": "verify thất bại sau cài đặt",
            "note": entry["note"], "log": log,
        })
        raise SystemExit(1)

    emit({
        "tool": args.tool, "status": "installed", "policy": entry["policy"],
        "note": entry["note"], "log": log,
    })


if __name__ == "__main__":
    main()
