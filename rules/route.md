# Rules — route

Load khi bắt đầu một job media: chọn tool/lệnh nhanh, không đọc cả `docs/STACK.md`.

- **Route bằng `recipes.yml` trước.** 39 op (video / audio / image / report) với `tools`, `cmd`,
  `script`, `qc`. Đọc một entry rẻ hơn đọc `STACK.md` 500 dòng.
- Op chưa có trong `recipes.yml` → làm xong thì **thêm entry** (tools + cmd + qc + note). Đây là
  dạng promote rẻ nhất của vòng tự học, không cần hỏi user.
- `cmd` là *gợi ý đúng cú pháp*, không phải hợp đồng: đổi tham số cho khớp thực tế, nhưng giữ
  `qc` — mỗi op phải kiểm được output.
- Job ≥3 bước hoặc nhiều nhánh → dùng skill `job-graph` để plan + tự judge trước khi render.
  Job 1–2 bước thì chạy thẳng.
- Tool trong `tools:` chưa có → `python3 scripts/ensure_tool.py <name>` (check máy trước, cài vào
  `./tools`). Không bịa lệnh cho tool không tồn tại.
- Đường dẫn output luôn theo chuẩn repo: `out/work/` → `out/review/` → `out/final/`,
  receipt trong `out/receipts/`. Báo user bằng path, kèm report HTML nếu là CLI harness.

## Biết repo có gì mà không cần scan

| Cần gì | Op |
|---|---|
| Cắt theo nhịp nhạc | `video.beat_sync_cut`, `audio.beat_detect` (`scripts/beat_cut.py`) |
| Tách vocal / beat | `video.stems_separate` (`scripts/stems.py`) |
| BGM tự nhỏ khi có tiếng nói | `audio.mix_bgm` (sidechain ducking) |
| QC ảnh có halo/đốm | `image.qc_delta` (`scripts/image_qc.py`) |
| Xoá đốm nhỏ trên ảnh | `image.inpaint_small` (`templates/project/retouch.py`) |
| Report trực quan | `report.html` (`scripts/media_report.py`, tự mở browser trên CLI) |
