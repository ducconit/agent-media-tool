---
name: narration-script
description: Viết lời bình / narration / commentary / kịch bản tin từ nguồn có sẵn (truyện, transcript, bài báo, ghi chú), rồi xuất script + slot để TTS và burn phụ đề. Dùng khi cần video commentary, tóm tắt truyện, news recap, video overview.
---

# narration-script — từ nguồn thô → lời bình có nhịp

Viết lời bình là bước **không dùng tool**, chỉ dùng bạn (agent). Kỹ thuật/constraint dưới đây
port từ `vid_comm/comm_story_gen.py` + `dataset/presentation_style/commentary_present.txt`
của HKUDS/VideoAgent (MIT), rút gọn và thêm phần tiếng Việt.

## Đầu vào

- Nguồn: file transcript / truyện / bài báo / ghi chú (đọc bằng `read`, đừng dump vào chat).
- Ý user: chủ đề, độ dài (số từ/giây), giọng (kể chuyện, tin tức, review, hài).
- Nếu có: `out/work/beats.json` từ `scripts/beat_cut.py` để biết tổng thời lượng cần khớp.

## Cấu trúc (bắt buộc)

1. **3 câu mở đầu = móc câu**, chọn 1 trong 5 kiểu:
   - nhập thân: "Cô ấy tên Linh, bạn tưởng cô ấy là sinh viên bình thường. Không."
   - câu hỏi kiến thức: "Công việc nguy hiểm nhất thế giới là gì?"
   - giả định: "Nếu cho bạn một tỉ, đổi lại không được dùng điện thoại — bạn nhận không?"
   - tiết lộ sự thật: "Đây không phải phim. Đây là chuyện thật."
   - nghịch lý/nút thắt: "Anh ta có thể thấy ngày chết của người khác. Và đó là lời nguyền."
2. **Thân bài theo timeline sự kiện**, không tóm tắt chủ đề; mỗi đoạn đẩy cốt truyện đi tiếp.
3. **Kết**: chốt bằng chi tiết/hệ quả cụ thể, không giảng đạo lý.

## Ràng buộc câu chữ (giữ nguyên tinh thần gốc)

- Tối đa **3 dấu phẩy / câu**; câu ngắn, một ý một câu.
- Dùng nhiều từ nối tạo nhịp: *nhưng, thế nhưng, bỗng, hoá ra, thì ra, cuối cùng, cho đến khi, ai ngờ, kết quả là, bất ngờ, đúng lúc đó*.
- **Cấm** văn phân tích/tổng kết: "câu chuyện cho thấy…", "điều này thể hiện…", "tác phẩm khắc hoạ…", "nhân vật đã trải qua…". Không dùng chữ "câu chuyện/tác phẩm" trong lời bình.
- Không bịa lời thoại; chỉ dùng thoại có trong nguồn (dịch/nén được, không thêm).
- Không mô tả môi trường dài dòng; bỏ chi tiết không đẩy cốt truyện.
- Đúng độ dài user yêu cầu (đếm từ thật, sai ±10% thì viết lại).
- Tiếng Việt: xưng hô thống nhất (anh/cô/ông…), không trộn; số đọc được (một nghìn, không "1000").

## Đầu ra (ghi file, không in vào chat)

`projects/<slug>/out/work/script.txt` — lời bình liền mạch, không tiêu đề, không số chương.

Nếu cần khớp nhịp: `script.slots.json`

```json
{"total_seconds": 42.0, "sections": [
  {"index": 0, "start": 0.0, "end": 2.0, "text": "…", "beat_peak": true},
  {"index": 1, "start": 2.0, "end": 4.04, "text": "…", "beat_peak": false}]}
```

`start`/`end` lấy từ `beats.json` (`cut_plan`), `text` chia theo số section. Câu mạnh (hook, twist)
đặt vào section có `beat_peak: true`.

## Nối sang phần còn lại

| Bước | Op trong `recipes.yml` |
|---|---|
| TTS local | `audio.tts` (Piper) |
| Chuẩn hoá giọng | `audio.loudnorm` → `audio.loudnorm_qc` |
| Trộn BGM tự nhỏ khi nói | `audio.mix_bgm` |
| Lấy clip theo nhịp | `video.beat_sync_cut` |
| Cắt theo slot của script | `video.frame_accurate_cut` theo `start`/`end` |
| Phụ đề | `audio.transcribe` → `video.burn_subtitle` |
| Báo cáo | `report.html` |

## Preset

- **news recap**: mở bằng con số/sự kiện mới nhất, thân theo mốc thời gian, kết bằng hệ quả; câu ≤20 từ.
- **review/truyện**: giữ thoại gốc nhiều nhất có thể, nhịp nhanh, twist ở 2/3 thời lượng.
- **video overview**: mỗi section = 1 ý + 1 ví dụ; không quá 2 câu/section.

## Tự kiểm trước khi giao

Đếm từ · đọc to 1 lần (hoặc `audio.tts` rồi nghe độ dài) · kiểm 3 dấu phẩy/câu · grep các từ cấm
("câu chuyện", "cho thấy", "thể hiện") · so độ dài với `total_seconds` (lệch >15% thì cắt/viết thêm).
