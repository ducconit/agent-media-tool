# tools/

Every dependency is installed **here**, never globally. Source `env.sh` first:

```bash
source tools/env.sh          # Windows PowerShell: . .\tools\env.ps1
```

| Path | Chứa gì |
|---|---|
| `bin/` | Binary độc lập: `ffmpeg`, `ffprobe`, `whisper-cli`, … |
| `venv/` | Python virtualenv: kinocut, pillow, opencv, pyvips, silero-vad, piper |
| `node/` | npm prefix: hyperframes, sharp, imagemagick-mcp build |
| `src/` | Git clone nguồn (whisper.cpp, imagemagick-mcp, …) |
| `models/` | Model weights tải về (whisper ggml, …) |
| `cache/{npm,pip}/` | Cache, để không ghi vào `$HOME` |
| `env.sh` / `env.ps1` | Set PATH + VIRTUAL_ENV + npm/pip prefix |

Ưu tiên tool có sẵn trên máy (PATH/python/node hệ thống) — `source tools/env.sh` vẫn giữ `$PATH` gốc. Chỉ cài vào `tools/` khi `python3 scripts/ensure_tool.py <name>` trả `missing`.

Nội dung các thư mục trên được gitignore; chỉ file `README.md`, `env.sh`, `env.ps1`, `.gitkeep` được track.

Xem [`../docs/INSTALL.md`](../docs/INSTALL.md) cho lệnh cài cụ thể.
