# Lessons — <project> (bản người đọc)

**Nguồn truth là DB** `../../data/agent.db`. File này chỉ là bản tóm tắt cho người đọc;
agent phải ghi qua CLI, không chỉ sửa tay file này.

```bash
# Thêm kinh nghiệm (kể cả lần pass)
python ../../scripts/memory.py experience add --task <task> --situation "..." \
  --action "..." --outcome success|failure|partial --signal "..." --lesson "..." \
  --project <slug>

# Nhớ lại trước khi làm việc
python ../../scripts/memory.py experience recall --task <task> --project <slug>
```

| Ngày | Task | Outcome | Lesson | Confidence | ID |
|---|---|---|---|---|---|
| | | | | | |

> Kinh nghiệm lặp lại ≥3 lần, confidence ≥0.7 → promote thành rule (xem `../../docs/LEARNING.md`).
