#!/usr/bin/env python3
"""Phát hiện nhịp (beat) và cắt media theo beat — numpy + ffmpeg, không cần GPU/API.

Ý tưởng port từ `rhythm_detector` của HKUDS/VideoAgent (MIT), nhưng bỏ librosa để
không kéo numba/soundfile: onset envelope tự tính trên PCM do ffmpeg decode.

Dùng:
  # 1. Chỉ lấy beat + BPM
  python3 scripts/beat_cut.py --in projects/demo/assets/song.mp3 --out out/work/beats.json

  # 2. Cắt video thành clip dài đúng 4 beat
  python3 scripts/beat_cut.py --in song.mp3 --media clip.mp4 --out out/work/beats.json \
      --beats-per-cut 4 --cut-dir out/work/beatcuts --execute

  # 3. Chỉ in kế hoạch cắt (EDL) để agent tự gọi ffmpeg
  python3 scripts/beat_cut.py --in song.mp3 --out out/work/beats.json --beats-per-cut 2

Output JSON: bpm, beats[], cuts[{index,start,end,duration}] , và (nếu --execute) files[].
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

SR = 22050
HOP = 512
WIN = 1024


def decode_pcm(media_path):
    cmd = ["ffmpeg", "-v", "error", "-i", str(media_path), "-vn",
           "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg decode failed: {proc.stderr.decode()[:400]}")
    data = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    if data.size < SR:
        raise SystemExit("audio quá ngắn (<1s) hoặc không có audio track")
    return data


def onset_envelope(samples, bands=32):
    """Spectral flux trên các dải tần số log — rẻ, đủ tốt cho nhạc/phổ thông."""
    n_frames = 1 + max(0, (len(samples) - WIN) // HOP)
    if n_frames < 3:
        raise SystemExit("audio quá ngắn để phân tích")
    window = np.hanning(WIN).astype(np.float32)
    # biên dải tần theo thang log
    freqs = np.fft.rfftfreq(WIN, 1 / SR)
    edges = np.unique(np.round(np.geomspace(40, SR / 2, bands + 1)).astype(int))
    edges = edges[edges < len(freqs)]
    frames = np.lib.stride_tricks.sliding_window_view(samples, WIN)[::HOP][:n_frames]
    spec = np.abs(np.fft.rfft(frames * window, axis=1))
    band_energy = np.stack([spec[:, edges[i]:edges[i + 1]].mean(axis=1)
                            for i in range(len(edges) - 1)], axis=1)
    log_energy = np.log1p(band_energy * 10.0)
    flux = np.diff(log_energy, axis=0)
    env = np.maximum(flux, 0).sum(axis=1)
    peak = env.max() or 1.0
    return env / peak


def pick_peaks(env, min_gap=0.25, sensitivity=1.6, median_win=16):
    """Ngưỡng thích ứng: đỉnh cục bộ > median lân cận * sensitivity."""
    if env.size == 0:
        return np.array([], dtype=int)
    pad = median_win // 2
    padded = np.pad(env, pad, mode="edge")
    local_median = np.array([np.median(padded[i:i + median_win])
                             for i in range(env.size)])
    thresh = local_median * sensitivity + 0.02
    is_peak = (env > thresh) & (env >= np.roll(env, 1)) & (env > np.roll(env, -1))
    min_frames = max(1, int(round(min_gap * SR / HOP)))
    peaks, last = [], -min_frames
    for idx in np.flatnonzero(is_peak):
        if idx - last >= min_frames:
            peaks.append(int(idx))
            last = idx
    return np.array(peaks, dtype=int)


def build_cuts(beats, beats_per_cut, total_duration):
    cuts = []
    step = max(1, beats_per_cut)
    for i in range(0, max(0, len(beats) - 1), step):
        end_idx = min(i + step, len(beats) - 1)
        start, end = float(beats[i]), float(beats[end_idx])
        if end - start < 0.15:
            continue
        cuts.append({"index": len(cuts), "start": round(start, 3),
                     "end": round(end, 3), "duration": round(end - start, 3)})
    if cuts and total_duration > cuts[-1]["end"] + 0.15:
        tail = round(total_duration - cuts[-1]["end"], 3)
        if tail >= 0.3:
            cuts.append({"index": len(cuts), "start": cuts[-1]["end"],
                         "end": round(total_duration, 3), "duration": tail})
    return cuts


def ffprobe_duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def execute_cuts(media_path, cuts, cut_dir):
    cut_dir.mkdir(parents=True, exist_ok=True)
    made = []
    stem = Path(media_path).stem
    for cut in cuts:
        dest = cut_dir / f"{stem}_{cut['index']:03d}.mp4"
        cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{cut['start']:.3f}",
               "-i", str(media_path), "-t", f"{cut['duration']:.3f}",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
               "-c:a", "aac", "-b:a", "160k", str(dest)]
        proc = subprocess.run(cmd, capture_output=True)
        if proc.returncode != 0:
            print(f"cut {cut['index']} failed: {proc.stderr.decode()[:200]}",
                  file=sys.stderr)
            continue
        cut["file"] = str(dest)
        made.append(str(dest))
    return made


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--in", dest="src", required=True,
                        help="Audio hoặc video để phân tích nhịp")
    parser.add_argument("--media", help="Video để cắt (mặc định = --in)")
    parser.add_argument("--out", required=True, help="File JSON kết quả")
    parser.add_argument("--beats-per-cut", type=int, default=4,
                        help="Số beat mỗi clip (0 = không chia clip)")
    parser.add_argument("--min-gap", type=float, default=0.25,
                        help="Khoảng cách tối thiểu giữa 2 beat (giây)")
    parser.add_argument("--sensitivity", type=float, default=1.6,
                        help="Càng nhỏ càng nhiều beat")
    parser.add_argument("--cut-dir", help="Thư mục chứa clip (dùng với --execute)")
    parser.add_argument("--execute", action="store_true", help="Chạy ffmpeg cắt clip")
    args = parser.parse_args()

    src = Path(args.src)
    if not src.exists():
        raise SystemExit(f"không thấy file: {src}")

    samples = decode_pcm(src)
    duration = len(samples) / SR
    env = onset_envelope(samples)
    peak_idx = pick_peaks(env, args.min_gap, args.sensitivity)
    beats = [round(float(i) * HOP / SR, 3) for i in peak_idx]

    intervals = np.diff(beats) if len(beats) > 1 else np.array([])
    bpm = round(60.0 / float(np.median(intervals)), 1) if intervals.size else 0.0

    result = {
        "source": str(src),
        "duration": round(duration, 3),
        "bpm": bpm,
        "beat_count": len(beats),
        "beats": beats,
        "cut_plan": [],
    }
    if args.beats_per_cut > 0:
        result["cut_plan"] = build_cuts(beats, args.beats_per_cut, duration)

    media = Path(args.media) if args.media else src
    if args.execute and result["cut_plan"]:
        cut_dir = Path(args.cut_dir or (Path(args.out).parent / "beatcuts"))
        result["files"] = execute_cuts(media, result["cut_plan"], cut_dir)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("source", "duration", "bpm",
                                             "beat_count") }, ensure_ascii=False))
    print(json.dumps({"cut_count": len(result["cut_plan"]), "out": str(out_path),
                      "files": result.get("files", [])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
