#!/usr/bin/env python3
"""Tách stem (vocal / hoà âm / trống / bass) bằng demucs — local, CPU được, không API.

Dùng:
  python3 scripts/stems.py --check
  python3 scripts/stems.py --in projects/demo/assets/song.mp3 --out-dir out/work/stems --stems vocals
  python3 scripts/stems.py --in clip.mp4 --out-dir out/work/stems --stems vocals,no_vocals --mp3
  python3 scripts/stems.py --in a.mp3 --out-dir out/work/stems --two-stems --keep-all

Model mặc định `htdemucs` (MIT). `--two-stems` rẻ hơn 4-stem và đủ cho karaoke/cover.
Windows/macOS dùng được: mọi thứ chạy qua python của `./tools/venv`.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV_PY = ROOT / "tools" / "venv" / "bin" / "python"


def python_with_demucs():
    """Ưu tiên tools/venv, sau đó python3 hệ thống."""
    for candidate in (VENV_PY, Path(sys.executable)):
        if not candidate.exists():
            continue
        probe = subprocess.run([str(candidate), "-c", "import demucs"],
                               capture_output=True)
        if probe.returncode == 0:
            return str(candidate)
    return None


def find_stems(out_dir):
    """demucs ghi out_dir/<model>/<track>/<stem>.wav — gom lại cho agent dễ đọc."""
    found = {}
    for wav in sorted(out_dir.rglob("*.wav")) + sorted(out_dir.rglob("*.mp3")):
        found.setdefault(wav.stem, str(wav))
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--in", dest="src", help="Audio/video nguồn")
    parser.add_argument("--out-dir", default="out/work/stems")
    parser.add_argument("--stems", default="vocals",
                        help="Danh sách stem muốn giữ, vd: vocals,no_vocals,drums,bass")
    parser.add_argument("--model", default="htdemucs")
    parser.add_argument("--two-stems", action="store_true",
                        help="Chỉ vocals + no_vocals (rẻ hơn)")
    parser.add_argument("--device", default="cpu", choices=("cpu", "cuda", "mps"),
                        help="cpu là mặc định; chỉ đổi khi máy có GPU")
    parser.add_argument("--mp3", action="store_true", help="Xuất mp3 thay vì wav")
    parser.add_argument("--keep-all", action="store_true", help="Giữ toàn bộ stem demucs tạo ra")
    parser.add_argument("--jobs", type=int, default=0, help="Số worker (0 = demucs tự chọn)")
    parser.add_argument("--check", action="store_true", help="Chỉ kiểm tra demucs có sẵn không")
    args = parser.parse_args()

    py = python_with_demucs()
    if py is None:
        msg = ("demucs chưa có. Cài (hỏi user trước vì kéo torch):\n"
               "  python3 scripts/ensure_tool.py demucs --approved")
        if args.check:
            print(json.dumps({"ok": False, "hint": msg}, ensure_ascii=False))
            return
        raise SystemExit(msg)
    if args.check:
        print(json.dumps({"ok": True, "python": py}, ensure_ascii=False))
        return
    if not args.src:
        raise SystemExit("thiếu --in")

    src = Path(args.src)
    if not src.exists():
        raise SystemExit(f"không thấy file: {src}")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cmd = [py, "-m", "demucs", "-n", args.model, "-d", args.device,
           "-o", str(out_dir)]
    if args.two_stems:
        cmd += ["--two-stems", "vocals"]
    if args.mp3:
        cmd += ["--mp3"]
    if args.jobs:
        cmd += ["-j", str(args.jobs)]
    cmd.append(str(src))

    env = dict(os.environ, PYTHONPATH=os.environ.get("PYTHONPATH", ""))
    proc = subprocess.run(cmd, env=env)
    if proc.returncode != 0:
        raise SystemExit(f"demucs lỗi (exit {proc.returncode}) — đọc stderr phía trên")

    produced = find_stems(out_dir)
    wanted = {s.strip() for s in args.stems.split(",") if s.strip()}
    keep = set(produced) if args.keep_all else (wanted & set(produced)) or set(produced)

    # Gom stem giữ lại vào out_dir/stems/ cho path ổn định, xoá phần không cần.
    flat = out_dir / "stems"
    flat.mkdir(exist_ok=True)
    result = {}
    for name, path in produced.items():
        if name in keep:
            dest = flat / Path(path).name
            if Path(path).resolve() != dest.resolve():
                shutil.copy2(path, dest)
            result[name] = str(dest)
    if not args.keep_all:
        for name, path in produced.items():
            if name not in keep:
                Path(path).unlink(missing_ok=True)

    print(json.dumps({"source": str(src), "model": args.model, "device": args.device,
                      "stems": result, "out_dir": str(flat)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
