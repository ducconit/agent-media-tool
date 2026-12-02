# Rules — reporting

Load khi sắp trả kết quả cho user.

- CLI harness (OpenCode CLI, Claude Code CLI, Antigravity CLI, Codex...) không hiển thị ảnh →
  tạo HTML qua `python3 scripts/media_report.py`, để script tự mở browser (`auto`).
- Desktop app có image display → không bắt buộc mở; vẫn tạo HTML nếu nhiều artifact cần review.
- Luôn nói rõ path: file final, before/after, receipt/QC. Kể cả khi browser đã mở.
- Báo ngắn gọn: cái gì đổi, QC số liệu chính, và xác nhận user có duyệt không.
- Không nhét base64 ảnh vào chat; HTML tham chiếu file tương đối.
- `MEDIA_REPORT_OPEN=always|never` hoặc `--open`/`--no-open` để ép hành vi.
