# Docs — agent-video-editor

Local, open-source media editing for AI agents. CPU-first, GPU when the device supports it. No cloud, no credits.

| File | Nội dung |
|---|---|
| [`VISION.md`](VISION.md) | Repo là harness studio: tool/rule/skill/MCP/memory, tự học, tiết kiệm token |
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
| [`../scripts/media_report.py`](../scripts/media_report.py) | Báo cáo HTML, tự mở browser trên CLI harness |
| [`../scripts/mcp_config.py`](../scripts/mcp_config.py) | Sinh MCP config theo client từ `mcp/servers.json` |
| [`../scripts/install_harness.py`](../scripts/install_harness.py) | Symlink `.agents/skills` (nguồn duy nhất) sang `.claude/skills`, `.opencode/skills`; có `--check` (dry-run mặc định) |
| [`../scripts/beat_cut.py`](../scripts/beat_cut.py) | Beat detect (numpy + ffmpeg) → `cut_plan` / cắt clip theo nhịp |
| [`../scripts/stems.py`](../scripts/stems.py) | Tách vocal / hoà âm bằng demucs (local, CPU được) |
| [`../recipes.yml`](../recipes.yml) | **Route op → tool** (39 op, kèm `cmd` + `qc`) — đọc file này trước `STACK.md` |
| [`../rules/`](../rules/) | Rule module ngắn theo chủ đề (load khi cần) |
| [`../.agents/skills/`](../.agents/skills/) | **Nguồn duy nhất** của skill: `job-graph`, `narration-script`, `beat-storyboard`, `defreckle`, `media-report`, `self-learning` |
| [`../mcp/`](../mcp/) | Template server MCP + generator |

Root `AGENTS.md` chỉ là entrypoint ngắn — agent phải đọc `docs/AGENTS.md`.

## Cấu trúc repo

```text
AGENTS.md  README.md          # entrypoint ngắn
docs/                         # TOÀN BỘ tài liệu (VISION.md đọc đầu)
rules/  .agents/skills/  mcp/  # rule modules, SKILL.md, template MCP
templates/project/retouch.py   # pipeline dùng lại
db/schema.sql
scripts/memory.py
scripts/ensure_tool.py        # auto-install tool thiếu
scripts/image_qc.py           # QC ảnh delta + halo
scripts/media_report.py       # HTML report, auto-open trên CLI
scripts/mcp_config.py         # sinh MCP config theo client
scripts/install_harness.py    # nối skills vào harness (dry-run mặc định)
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
