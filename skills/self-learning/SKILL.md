---
name: self-learning
description: Cơ chế tự học của harness studio — recall trước job, ghi experience sau job (sai lẫn pass), promote thành rule/template/skill. Dùng trước và sau mỗi công việc media.
---

# Self-learning loop

Trước job:

```bash
python3 scripts/memory.py experience recall --task <task> --project <slug>   # tối đa 5
python3 scripts/memory.py rule list --project <slug>
python3 scripts/memory.py doctor --fix        # project orphan → tự đăng ký
```

Dùng experience/rule thì đánh dấu: `experience apply <id>`, `rule hit <id>`.

Sau job — **ghi cả sai lẫn pass**:

```bash
python3 scripts/memory.py experience add --task <task> \
  --situation "<ngữ cảnh + gpu_detected>" --action "<đã làm gì>" \
  --outcome success|failure|partial --signal "<bằng chứng>" \
  --lesson "<1 câu dùng lại được>" --evidence <path> --project <slug>
```

Promote: `confidence ≥ 0.7` + applied ≥ 3 → `experience promote <id> --scope project`.
Nếu lesson là thủ thuật code/config → nhập vào template/skill (xem `docs/LEARNING.md`).
**Không tự sửa `AGENTS.md` global** — đề xuất diff, chờ user duyệt.
