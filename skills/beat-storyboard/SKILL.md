---
name: beat-storyboard
description: Dựng storyboard theo nhịp nhạc từ beats.json (scripts/beat_cut.py) — mỗi scene khớp một đoạn beat, mô tả hình ảnh/ánh sáng/chuyển động, rồi xuất EDL để ffmpeg cắt ghép. Dùng cho music video, meme remix, Short có nhạc, video overview.
---

# beat-storyboard — nhịp nhạc → scene → EDL

Port từ `vid_rhythm/rhythm_story_gen.py` + `vid_editor.py` của HKUDS/VideoAgent (MIT), viết lại
cho tool local (ffmpeg + `scripts/beat_cut.py`); bỏ phần LLM API — bạn chính là phần đó.

## 1. Lấy nhịp trước

```bash
python3 scripts/beat_cut.py --in assets/song.mp3 --out out/work/beats.json --beats-per-cut 4
```

`beats.json` cho: `bpm`, `beats[]`, `cut_plan[{index,start,end,duration}]`.
`beats-per-cut` = độ dài mỗi scene (2 = cắt nhanh dồn dập, 8 = cảnh dài). Đổi số này thay vì
sửa timestamp bằng tay.

Nếu có sẵn media để cắt theo nhạc: thêm `--media clip.mp4 --cut-dir out/work/beatcuts --execute`.

## 2. Dựng storyboard JSON

`projects/<slug>/out/work/storyboard.json`

```json
{
  "duration": 42.0,
  "bpm": 117.5,
  "scenes": [
    {"index": 0, "start": 0.0, "end": 2.0, "intensity": "peak",
     "shot": "close-up", "subject": "nhân vật mặc áo trắng, tóc ướt, trên tàu",
     "action": "quay đầu về phía cửa sổ, ánh sáng chớp qua mặt",
     "source": "assets/clip.mp4", "source_in": 12.4},
    {"index": 1, "start": 2.0, "end": 4.04, "intensity": "valley",
     "shot": "wide", "subject": "toa tàu trống, đèn vàng",
     "action": "camera trôi chậm, khói mờ", "source": "assets/clip.mp4", "source_in": 3.0}
  ]
}
```

Quy tắc:
- **Số scene = số phần tử `cut_plan`**; `start`/`end` copy nguyên từ đó, không tự bịa timestamp.
- `intensity`: `peak` cho beat mạnh (cắt nhanh, close-up, chuyển động), `valley` cho đoạn lặng
  (wide, cảnh thở, camera tĩnh).
- Mỗi scene: **≤2 câu**; luôn nêu ngoại hình nhân vật + ánh sáng + chuyển động camera; không viết thoại.
- `source` + `source_in`: chọn điểm vào thật trong media; nếu thiếu footage đủ dài thì có thể dùng
  cùng một `source` với `source_in` khác nhau (đừng lặp y nguyên một frame).
- Kiểm: `end - start ≤ source_duration - source_in`, nếu không sẽ hụt khung cuối.

## 3. Xuất EDL → ffmpeg

`out/work/edl.json`: `[{"file": "out/work/beatcuts/x_000.mp4"}, …]` hoặc dạng cắt trực tiếp:

```bash
# mỗi scene cắt từ source rồi nối
ffmpeg -ss {source_in} -t {duration} -i {source} -c:v libx264 -crf 20 -an out/work/scenes/s{index}.mp4
ffmpeg -f concat -safe 0 -i out/work/scenes/list.txt -i assets/song.mp3 \
       -map 0:v -map 1:a -c:v libx264 -crf 20 -c:a aac -shortest out/work/mv.mp4
```

## 4. Nhạc + tiếng

| Việc | Op |
|---|---|
| Có lời bình đè nhạc | `audio.mix_bgm` (sidechain ducking) |
| Chỉ nhạc, cần đúng -16 LUFS | `audio.loudnorm_2pass` |
| Tách beat/vocal khỏi bài gốc | `video.stems_separate` (demucs, cần approve) |

## 5. QC trước khi giao

1. `ffprobe` độ dài output ≈ `duration` của storyboard (lệch < 0.2s).
2. Trích 3–4 frame ở `peak` và `valley` vào `out/review/` → **xem thật** (`read`/`look_at_image`):
   đúng nhân vật, không frame đen, không lệch tỉ lệ.
3. Nghe 10s đầu + chỗ chuyển scene (audio không cắt cụt).
4. `report.html` với contact sheet + video cuối.
