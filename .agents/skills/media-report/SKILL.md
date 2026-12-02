---
name: media-report
description: Tạo báo cáo HTML trực quan cho kết quả ảnh/video/âm thanh và tự mở browser khi harness là CLI (OpenCode, Claude Code, Antigravity...). Dùng khi có file kết quả cần user review.
---

# Media report

CLI harness thường chỉ trả text — user không thấy ảnh. Sinh HTML thay vì mô tả bằng chữ.

```bash
python3 scripts/media_report.py \
  --title "Kết quả xóa tàn nhang" \
  --item projects/demo/out/review/x__before-after.jpg:Before-after \
  --item projects/demo/out/final/x.png:Final \
  --qc projects/demo/out/receipts/qc-pass2-telea.json \
  --notes "Review trước khi duyệt; nói mình nếu muốn nhẹ tay hơn." \
  --out projects/demo/out/review/report.html
```

Script in **1 dòng JSON**: path HTML + `opened` + lý do. Không đọc ảnh vào context.

- `auto` (mặc định): mở browser khi phát hiện env CLI (`OPENCODE_SESSION_ID`, `CLAUDECODE`, `CODEX_HOME`, ...).
- Desktop app có image display → thường không mở; user vẫn có file HTML.
- Ép mở/không mở: `--open` / `--no-open`, hoặc env `MEDIA_REPORT_OPEN=always|never`.

Luôn gửi kèm path file trong câu trả lời, kể cả khi đã mở browser.
