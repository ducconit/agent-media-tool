# Brief — <project>

> Đọc đầu tiên. Agent phải điền phần còn trống bằng câu hỏi với user, không tự đoán.

## Mục tiêu

Một đoạn mô tả ngắn: video/ảnh gì, dùng cho đâu, đối tượng xem.

## Input

| Đường dẫn | Loại | Vai trò | Ghi chú |
|---|---|---|---|
| `assets/raw/` | video/audio/ảnh | input | file gốc — KHÔNG ghi đè |
| `references/` | ảnh/video | reference | phong cách, brand, ví dụ |

## Output mong đợi

- Định dạng / codec:
- Aspect ratio & độ phân giải:
- Thời lượng:
- Ngôn ngữ / caption:
- Số lượng biến thể:

## Ràng buộc & preference

- Local, không upload, không credit cloud; CPU-first, dùng tool GPU nếu máy hỗ trợ (xem `../../docs/AGENTS.md`).
- Tool cài trong `../../tools/` — chạy `source ../../tools/env.sh` trước khi dùng.
- Các preference riêng của project ghi ở `rules.md` và DB (`preferences`).

## Tiêu chí xong

- [ ] Frame đã được inspect
- [ ] QC đạt (không frame đen, không silence ngoài ý muốn, loudness đúng)
- [ ] User đã review audio + hình
- [ ] File cuối nằm ở `out/final/`

---

Cập nhật lần cuối: (agent ghi timestamp khi chỉnh sửa)
