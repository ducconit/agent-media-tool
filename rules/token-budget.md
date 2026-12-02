# Rules — token budget

Repo này dùng chung cho nhiều agent/user → context là tài nguyên cần tiết kiệm.

- Không đọc lại `AGENTS.md` root (harness đã inject). Load docs theo chủ đề, không load cả thư mục.
- Không dump nội dung file/JSON lớn vào chat — trích `head`, field cần thiết, hoặc ghi file rồi đưa path.
- Không mô tả ảnh bằng văn dài: đưa path + dùng skill `media-report` (HTML) cho user review.
- Nhiều ảnh → ghép contact sheet/before-after; một lần inspect thay vì N lần read.
- `experience recall` tối đa 5; không import cả DB vào context.
- Dùng pipeline/template có sẵn (`retouch.py`, `image_qc.py`) thay vì viết lại script mỗi job.
- Tool output JSON chỉ lấy field cần; không echo lại toàn bộ stderr/stdout khi đã parse được.
- `ensure_tool.py --list` chỉ gọi khi cần biết policy/GPU — không poll mỗi lượt.
