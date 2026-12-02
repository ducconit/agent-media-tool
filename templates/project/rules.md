# Rules — <project>

Thứ tự ưu tiên: **lời user trong brief > rules project này > docs/AGENTS.md > docs/LEARNING.md > docs/STACK.md**.

## Từ user (priority cao nhất)

- (Ghi nguyên văn preference user đưa ra, kèm ngày）

## Từ kinh nghiệm đã kiểm chứng

- [ ] (Agent thêm ở đây sau khi promote experience: `python ../../scripts/memory.py experience promote <id> --scope project --project <slug>`)

## Không làm trong project này

- Không ghi đè `assets/raw/`.
- Chỉ dùng tool GPU khi `gpu_detected: true` (xem `../../docs/STACK.md` §4); không dùng cloud generator có credit.
- Mọi dependency nằm ở `../../tools/`; không cài global.
- (Thêm case cụ thể do user hoặc lần làm sai trước đó)

## Liên kết DB

```bash
source ../../tools/env.sh
python ../../scripts/memory.py rule list --project <slug>
python ../../scripts/memory.py experience recall --task <task> --project <slug>
```
