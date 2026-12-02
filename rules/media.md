# Rules — media

Load khi làm việc với ảnh/video/âm thanh.

- Detect capability trước: `python3 scripts/ensure_tool.py --list` (`gpu_detected`). CPU-first, GPU khi máy hỗ trợ.
- Routing nhanh: cắt/caption/format → Kinocut hoặc FFmpeg; motion graphic → HyperFrames;
  resize/crop/text → ImageMagick MCP; đốm nhỏ → `retouch.py`; scale ảnh → Lanczos/Real-ESRGAN.
- QC ảnh dùng `scripts/image_qc.py` (delta + halo). Không viết assert màu tuyệt đối hay `outside == 0`.
- Mọi stage sinh ra artifact đều có path rõ ràng trong `out/work`; chỉ copy sang `out/final/` sau QC.
- Với video: luôn trích ít nhất 1 frame vào `out/review/` và nghe/kiểm tra audio trước khi duyệt.
- Với audio: chuẩn loudness -16 LUFS, cắt silence bằng Silero VAD, transcribe bằng whisper.cpp.
- Sau job: ghi experience + run/check vào `data/agent.db` (xem skill `self-learning`).
