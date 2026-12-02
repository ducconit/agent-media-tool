# PROJECTS.md — Cấu trúc project

> ⚠️ `projects/` nằm trong `.gitignore` — đây là **dữ liệu của user**. Không xoá, không ghi đè file có sẵn.

Mỗi thư mục con là một project độc lập: assets + quy tắc + kinh nghiệm của riêng nó.
Thông tin có cấu trúc (assets, rules, experiences, preferences, runs, QC) nằm trong
`data/agent.db`; file Markdown là bản con người đọc được.

## Cấu trúc một project

```text
projects/<slug>/
├── meta.json          # id, tên, status, tag, owner
├── brief.md           # mục tiêu, input, output mong đợi, tiêu chí xong
├── rules.md           # rules riêng của project (ưu tiên cao)
├── memory/LESSONS.md  # tóm tắt kinh nghiệm; truth là DB
├── assets/
│   ├── raw/           # FILE GỐC — không bao giờ ghi đè
│   └── derived/       # file đã xử lý
├── references/        # ảnh/video mẫu, brand kit, style reference
└── out/
    ├── work/          # intermediate, có thể xoá
    ├── final/         # chỉ deliverable sau QC
    ├── review/        # frame JPEG để agent/user inspect
    └── receipts/      # log/receipt của từng lần chạy
```

## Tạo / đăng ký project

```bash
source tools/env.sh
python scripts/memory.py project add my-video \
  --name "Tên project" --brief "Mô tả ngắn gọn mục tiêu"

# Thư mục đã có sẵn (vd bạn tự tạo + copy ảnh vào): không ghi đè file nào
python scripts/memory.py project register my-video --name "Tên project"

python scripts/memory.py project list
```

`add` copy `templates/project/` sang `projects/<slug>/`, điền `meta.json`, tạo row trong DB.
Template gồm `retouch.py` + `retouch.example.json` (copy thành `retouch.json` rồi sửa ROI/source).
`register` chỉ thêm file còn thiếu. `run start` / `experience add` cũng tự register nếu thư mục đã có.
Slug: chữ thường, số, `-`, `_` (2–64 ký tự).

## Quy tắc làm việc

1. Đọc: `brief.md` → `rules.md` → `memory/LESSONS.md` → `recall` từ DB → [`AGENTS.md`](AGENTS.md).
2. Asset gốc chỉ đọc. Output ghi vào `assets/derived/` hoặc `out/work|final/`.
3. Trước job: `run start`; sau job: `run finish` + `check add`.
4. QC fail hoặc user sửa/khen: `experience add` ngay — xem [`LEARNING.md`](LEARNING.md).
5. Không xoá project; đổi `status` thành `archived` trong `meta.json` + DB nếu không dùng nữa.

## Liên kết

- [`STACK.md`](STACK.md) — công cụ, recipe
- [`INSTALL.md`](INSTALL.md) — cài tool vào `./tools`
- [`AGENTS.md`](AGENTS.md) — hard rules
- [`LEARNING.md`](LEARNING.md) — tự cải thiện
- `../db/schema.sql` — schema DB
- `../scripts/memory.py` — CLI DB
