# Docs — agent-video-editor

Local, open-source media editing for AI agents. CPU-first, GPU when the device supports it. No cloud, no credits.

| File | Nội dung |
|---|---|
| [`AGENTS.md`](AGENTS.md) | Hard rules cho mọi agent (OpenCode/Claude/Codex/Cursor/Antigravity/...) |
| [`STACK.md`](STACK.md) | Tool, license, cách dùng, recipe, cái đã loại |
| [`INSTALL.md`](INSTALL.md) | Cài mọi thứ vào `./tools`, không cài global |
| [`LEARNING.md`](LEARNING.md) | Vòng lặp tự cải thiện: experience → rule |
| [`PROJECTS.md`](PROJECTS.md) | Cấu trúc project, assets, rules, kinh nghiệm |
| [`../db/schema.sql`](../db/schema.sql) | Schema SQLite |
| [`../scripts/memory.py`](../scripts/memory.py) | CLI thao tác bộ nhớ (stdlib, không dependency) |
| [`../scripts/ensure_tool.py`](../scripts/ensure_tool.py) | Tự cài tool thiếu vào `./tools` (check máy trước, GPU detect) |
| [`../scripts/image_qc.py`](../scripts/image_qc.py) | QC ảnh bằng delta + halo (tránh assert sai) |
| [`../templates/project/retouch.py`](../templates/project/retouch.py) | Pipeline xóa đốm nhỏ theo stage, dùng lại lesson |

Root `AGENTS.md` chỉ là entrypoint ngắn — agent phải đọc `docs/AGENTS.md`.

## Cấu trúc repo

```text
AGENTS.md  README.md          # entrypoint ngắn
docs/                         # TOÀN BỘ tài liệu
db/schema.sql
scripts/memory.py
scripts/ensure_tool.py        # auto-install tool thiếu
scripts/image_qc.py           # QC ảnh delta + halo
templates/project/retouch.py  # pipeline retouch dùng lại
tools/                        # dependency (gitignore), source tools/env.sh
  env.sh  env.ps1  README.md
data/agent.db                 # khởi tạo bằng init-db
templates/project/            # skeleton cho project mới
projects/                     # GITIGNORED — dữ liệu user, không xoá
out/                          # job không thuộc project cụ thể
```

## Quickstart

```bash
source tools/env.sh
python3 scripts/memory.py init-db      # lần đầu
python3 scripts/memory.py doctor

python3 scripts/memory.py project add my-video --name "Video của tôi" --brief "..."
python3 scripts/memory.py experience recall --task trim --project my-video
```

Yêu cầu: Python 3.8+ (stdlib), FFmpeg. Xem `INSTALL.md`.
