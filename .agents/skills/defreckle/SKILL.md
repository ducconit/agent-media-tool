---
name: defreckle
description: Xóa tàn nhang/đốm tối nhỏ trên ảnh bằng CPU, dùng pipeline retouch có sẵn trong repo kèm QC delta. Dùng cho ảnh chân dung, product shot, vết bẩn nhỏ.
---

# Defreckle / small-spot retouch

Không viết lại script cho mỗi ảnh. Copy config, sửa ROI, chạy stage.

```bash
cp templates/project/retouch.example.json projects/<slug>/retouch.json
# sửa source + roi + exclude cho ảnh cụ thể
python3 templates/project/retouch.py --config projects/<slug>/retouch.json --stage analyze
# inspect out/work/analyze-mask-*.png
python3 templates/project/retouch.py --config projects/<slug>/retouch.json --stage pass2
# inspect out/work/pass2-{telea,ns}-crop.png
python3 templates/project/retouch.py --config projects/<slug>/retouch.json \
  --stage finalize --variant pass2-telea
```

Lesson đã nhúng: bắt đầu `blackhat>=6`, `diff>=4`; `pass1` strict dùng khi da sạch.
`finalize` tự gọi `scripts/image_qc.py` — QC fail thì không xuất final.

Sau đó dùng skill `media-report` để tạo before/after HTML và mở browser trên CLI.
Ghi `experience add` kể cả khi pass; promote lesson lặp vào template.
