---
name: job-graph
description: Lập kế hoạch job media nhiều bước trước khi render — lọc tool đã cài, dựng graph (node=tool, cạnh=tham số), tự judge và reflect tối đa 3 vòng, ghi plan.json. Dùng cho job ≥3 bước hoặc có nhiều nhánh (video + audio + report).
---

# job-graph — plan trước khi render

Vòng lặp của repo là **render → inspect → fix**; skill này thêm vòng **plan → judge → reflect**
*trước* khi tốn thời gian render. Prompt/ý tưởng port từ HKUDS/VideoAgent (MIT, EMNLP 2026),
viết lại cho môi trường local: **bạn (harness agent) là LLM**, không gọi API nào.

## Khi dùng

- Job có ≥3 bước, hoặc phải kết hợp video + audio + ảnh + report.
- Job mà thứ tự bước có thể sai (audio trước khi cắt, subtitle sau khi burn, ...).
- Job lặp lại nhiều lần trong project (plan sinh ra được tái dùng).

Không cần cho job 1–2 bước: dùng `recipes.yml` là đủ.

## Bước 1 — Lấy danh sách tool thật

```bash
python3 scripts/ensure_tool.py --list        # tool có trên máy này, gpu_detected
python3 -c "import yaml;print(*list(yaml.safe_load(open('recipes.yml'))['ops']))" | tr ' ' '\n'
```

Chỉ được dùng op có trong `recipes.yml` và tool có trên máy. Tool thiếu → `ensure_tool.py <name>`
trước, hoặc chọn op khác (không bịa lệnh).

## Bước 2 — Dựng graph

Viết `projects/<slug>/out/receipts/plan.json`:

```json
{
  "requirement": "cắt highlight 45s từ clip 10 phút, thêm BGM ducking, burn phụ đề, report",
  "feasible": true,
  "graph": [
    {"node": "audio.transcribe", "op": "audio.transcribe",
     "inputs": [{"name": "in", "from": "user:source"}],
     "outputs": [{"name": "srt", "links": [{"video.burn_subtitle": "srt"}]}]},
    {"node": "video.beat_sync_cut", "op": "video.beat_sync_cut",
     "inputs": [{"name": "media", "from": "user:source"}, {"name": "n", "from": "user:beats_per_cut"}],
     "outputs": [{"name": "clips", "links": [{"video.concat": "list"}]}]}
  ],
  "chain": ["audio.transcribe", "video.beat_sync_cut", "video.concat", "audio.mix_bgm", "report.html"],
  "user_inputs": [{"node": "user:source", "description": "file gốc"},
                  {"node": "user:beats_per_cut", "description": "số beat mỗi clip"}],
  "reasoning": "≤200 từ: vì sao thứ tự này, QC ở đâu",
  "reflect_rounds": 0
}
```

Quy tắc graph:
- Tham số không có cạnh vào = **user phải cung cấp**; ghi vào `user_inputs`.
- Mỗi output phải trỏ tới input **có thật** của node sau, và khớp kiểu (path file ↔ path file).
- Không có node dư (ví dụ mix BGM 2 lần).
- Mỗi nhánh phải có điểm QC: `image.qc_delta`, `audio.loudnorm_qc`, `ffprobe`, frame review.

## Bước 3 — Judge (tự phản biện, bắt buộc)

Tự chấm plan vừa viết theo 4 tiêu chí, mỗi tiêu chí pass/fail + lý do ≤1 dòng:

1. **Thứ tự** — bước nào phụ thuộc bước nào; có bước dùng output chưa tồn tại?
2. **Routing** — mọi output có consumer đúng; có input nào không được cấp?
3. **Dư thừa** — node nào lặp chức năng; có bước đọc ghi file vô ích?
4. **Khả thi local** — tool có trên máy, không cần API cloud/GPU; dung lượng/thời gian chấp nhận?

## Bước 4 — Reflect (≤3 vòng)

`fail` → sửa đúng chỗ fail, tăng `reflect_rounds`, chấm lại. Sau 3 vòng vẫn fail:

- viết lý do vào plan (`feasible: false`) và **báo user** thay vì render mò;
- hoặc hạ scope (bỏ bước không khả thi) rồi chạy.

## Bước 5 — Chạy và ghi lại

1. Chạy `chain` đúng thứ tự, truyền tham số theo `links`.
2. QC ở các điểm đã khai báo; fail → quay lại Bước 2 với đúng nhánh đó.
3. Giữ `plan.json`; job sau cùng dạng thì **đọc plan cũ trước khi nghĩ lại** (tiết kiệm token).
4. Plan dùng lại ≥2 lần → promote thành entry trong `recipes.yml` hoặc template project
   (xem skill `self-learning`).

## Attribution

Prompt gốc: `environment/config/graph.txt` và `environment/agents/multi.py` của
[HKUDS/VideoAgent](https://github.com/HKUDS/VideoAgent) (MIT, EMNLP 2026), đã viết lại cho
tool local của repo này.
