# VISION.md — Repo này là harness studio cho agent

Đây **không chỉ là toolchain edit media**. Đây là một **studio cài đặt cho agent**: nơi chứa
công cụ, rule, skill, cấu hình MCP, bộ nhớ và quy trình tự học — để bất kỳ agent nào
(OpenCode, Claude Code, Codex, Cursor, Gemini CLI, Antigravity, ...) làm việc với
**ảnh, video, âm thanh** đều có cùng một "trạm làm việc".

## Các lớp

| Lớp | Vị trí | Vai trò |
|---|---|---|
| Tools | `tools/` | Dependency cài local (pip/npm/binary), không global; `env.sh` set PATH |
| Scripts | `scripts/` | Helper CLI: `memory`, `ensure_tool`, `image_qc`, `media_report`, `mcp_config`, `install_harness`, `beat_cut`, `stems` |
| Recipes | `recipes.yml` | Route op → tool (`tools`, `cmd`, `qc`); đọc trước `STACK.md` để tiết kiệm token |
| Rules | `rules/` | Module hành vi ngắn theo chủ đề: core / media / route / token-budget / reporting |
| Skills | `.agents/skills/` | **Nguồn duy nhất** (`SKILL.md` portable): `defreckle`, `media-report`, `self-learning`, `job-graph`, `narration-script`, `beat-storyboard`. Harness khác nhận symlink `→ .agents/skills` qua `install_harness.py` |
| MCP | `mcp/` | Template server + generator config theo client; placeholder `{{REPO_ROOT}}` |
| Memory | `data/agent.db`, `db/schema.sql` | Project, asset, rule, experience, preference, run, QC |
| Template | `templates/project/` | Skeleton copy sang project mới (brief, rules, retouch pipeline) |
| Projects | `projects/<slug>/` | **Gitignored** — media/user rules/lessons của từng project |
| Docs | `docs/` | Toàn bộ tài liệu; root `AGENTS.md` chỉ là entrypoint ngắn |

## Vòng lặp tự học

```text
job → run/check/receipt → experience (success | failure | partial, có signal + evidence)
    → recall ở job sau → promoted thành project rule / template / skill
    → ≥2 project + user duyệt → global rule
```

Kinh nghiệm dạng thủ thuật (vd ngưỡng inpaint) nên nhập **vào code/template**, không chỉ text —
agent sau chạy stage là tự áp dụng.

## Báo cáo cho user

CLI harness không hiển thị ảnh → `scripts/media_report.py` sinh HTML (img/video/audio + bảng QC)
và tự mở browser mặc định. Desktop app có image display thì không cần. Policy:
`--open` / `--no-open` / env `MEDIA_REPORT_OPEN=auto|always|never`.

Luôn trả path file trong câu trả lời, kể cả khi browser đã mở.

## Tiết kiệm token

- Docs load theo chủ đề, không đọc lại `AGENTS.md` đã inject.
- Không dump file/JSON lớn vào chat; ghi file rồi đưa path.
- Nhiều ảnh → contact sheet; `recall ≤ 5`; dùng template thay vì viết lại script.
- Report bằng HTML thay vì mô tả ảnh bằng văn bản.

## Portability

Mọi script lấy `ROOT` từ `__file__`, mọi config dùng path tương đối hoặc `{{REPO_ROOT}}`.
Studio chỉ sống trong repo: skills `.agents/skills/`, rules `rules/`, MCP `mcp/` + config sinh trong repo
(không `--global`, không ghi `~/.claude` / `~/.config/opencode`).
Không commit path máy/user. Tool thiếu tự cài vào `./tools` sau khi check máy (GPU tuỳ thiết bị).
`projects/` gitignored — không bao giờ xoá dữ liệu user.

## Thêm thành phần mới

- Op mới cho `recipes.yml` khi gặp thao tác chưa có (kèm `cmd` + `qc`) — dạng promote rẻ nhất.
- Skill mới: `.agents/skills/<name>/SKILL.md` (frontmatter `name`, `description`) → chạy
  `python3 scripts/install_harness.py --apply` (và `--check`) để mọi harness thấy ngay.
- Rule mới: file ngắn trong `rules/`, link từ `docs/AGENTS.md`.
- MCP server mới: thêm vào `mcp/servers.json` rồi sinh config bằng `scripts/mcp_config.py`.
- Kinh nghiệm mới: `scripts/memory.py experience add`; promote khi đủ điều kiện.
