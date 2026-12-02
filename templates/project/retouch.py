#!/usr/bin/env python3
"""CPU retouch cho đốm tối nhỏ (tàn nhang, mụn, vết bẩn) — pipeline có stage.

Stages: analyze → pass1 → pass2 → qc → finalize
Config: retouch.json (copy từ retouch.example.json, sửa ROI/ngưỡng cho ảnh của bạn).

Mọi path tương đối với repo root; KHÔNG hardcode đường dẫn máy. Script này nằm ở
templates/project/ và được copy sang projects/<slug>/ — parents[2] ở cả 2 chỗ là repo root.

Ví dụ:
  python retouch.py --config retouch.json --stage analyze
  python retouch.py --config retouch.json --stage pass1
  python retouch.py --config retouch.json --stage pass2
  python retouch.py --config retouch.json --stage qc --variant pass2-telea
  python retouch.py --config retouch.json --stage finalize --variant pass2-telea
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QC_SCRIPT = ROOT / "scripts" / "image_qc.py"

DEFAULTS = {
    "source": "",
    "roi": [],
    "exclude": [],
    "max_y": None,
    "pass1": {"blackhat": 9, "diff": 6},
    "pass2": {"blackhat": 6, "diff": 4},   # lesson: bắt đầu thấp, sau đó mới strict
    "dilate": 3,
    "radius": 3,
    "zoom": 2,
    "halo_px": 5,
    "max_delta": 160,
    "spot": {"threshold": 20, "min_area": 6, "max_ratio": 0.5},
}

try:
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw
except ImportError as exc:
    print(json.dumps({
        "error": f"Thiếu dependency: {exc}",
        "hint": "python3 scripts/ensure_tool.py opencv  (và pillow)",
    }, ensure_ascii=False))
    raise SystemExit(2)


def fail(message):
    print(json.dumps({"error": message}, ensure_ascii=False, indent=2))
    raise SystemExit(2)


def rel(path):
    """Path tương đối repo root nếu có thể, nếu không giữ nguyên (ảnh có thể ở ngoài repo)."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def load_config(path):
    cfg = dict(DEFAULTS)
    data = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        fail("config phải là JSON object")
    cfg.update(data)
    if not cfg["source"]:
        fail("config cần field 'source' (đường dẫn ảnh gốc, tương đối repo root)")
    return cfg


def paths(cfg):
    source = (ROOT / cfg["source"]).expanduser()
    if not source.is_file():
        fail(f"Không tìm thấy ảnh: {source}")
    base = source.parent
    return source, {
        "work": base / "out" / "work",
        "review": base / "out" / "review",
        "final": base / "out" / "final",
        "receipts": base / "out" / "receipts",
    }


def ellipse_mask(shape, spec):
    h, w = shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = spec["center"]
    rx, ry = spec["radii"]
    return ((xx - cx) / max(rx, 1)) ** 2 + ((yy - cy) / max(ry, 1)) ** 2 <= 1.0


def region_mask(shape, cfg):
    h, w = shape[:2]
    yy, _ = np.mgrid[0:h, 0:w]
    mask = np.zeros((h, w), bool)
    for spec in cfg["roi"] or []:
        mask |= ellipse_mask(shape, spec)
    if not (cfg["roi"] or []):
        mask[:] = True
    if cfg.get("max_y") is not None:
        mask &= yy < int(cfg["max_y"])
    for spec in cfg["exclude"] or []:
        mask &= ~ellipse_mask(shape, spec)
    return mask


def build_mask(rgb, cfg, thresholds):
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    blackhat = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, kernel)
    local = cv2.GaussianBlur(gray, (0, 0), 3)
    diff = np.clip(local.astype(np.int16) - gray.astype(np.int16), 0, 255).astype(np.uint8)
    cand = (
        (blackhat >= int(thresholds["blackhat"]))
        & (diff >= int(thresholds["diff"]))
    )
    mask = (cand & region_mask(gray.shape, cfg)).astype(np.uint8) * 255
    if cfg.get("dilate", 0):
        k = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE,
            (2 * int(cfg["dilate"]) + 1, 2 * int(cfg["dilate"]) + 1),
        )
        mask = cv2.dilate(mask, k)
    return mask


def inpaint(rgb, mask, cfg, method):
    flag = cv2.INPAINT_TELEA if method == "telea" else cv2.INPAINT_NS
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    out = cv2.inpaint(bgr, mask, int(cfg.get("radius", 3)), flag)
    return cv2.cvtColor(out, cv2.COLOR_BGR2RGB)


def roi_box(shape, cfg):
    h, w = shape[:2]
    specs = cfg["roi"] or []
    if not specs:
        return 0, 0, w - 1, h - 1
    xs, ys = [], []
    for s in specs:
        cx, cy = s["center"]
        rx, ry = s["radii"]
        xs += [cx - rx, cx + rx]
        ys += [cy - ry, cy + ry]
    return (
        max(0, int(min(xs))), max(0, int(min(ys))),
        min(w - 1, int(max(xs))), min(h - 1, int(max(ys))),
    )


def save_crop(image, box, zoom, out):
    x0, y0, x1, y1 = box
    crop = image.crop((x0, y0, x1 + 1, y1 + 1))
    if zoom != 1:
        crop = crop.resize((crop.width * zoom, crop.height * zoom), Image.Resampling.NEAREST)
    crop.save(out)


def overlay(rgb, mask):
    base = Image.fromarray(rgb).convert("RGB")
    red = Image.new("RGB", base.size, (255, 0, 0))
    alpha = Image.fromarray(np.where(mask > 0, 110, 0).astype(np.uint8), mode="L")
    return Image.composite(red, base, alpha)


def write_qc_config(cfg, out):
    data = {
        k: cfg[k] for k in ("roi", "exclude", "max_y", "halo_px", "max_delta", "spot")
        if k in cfg
    }
    path = out / "qc-config.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def stage_analyze(cfg, source, p):
    for d in p.values():
        d.mkdir(parents=True, exist_ok=True)
    rgb = np.asarray(Image.open(source).convert("RGB"))
    qc_cfg = write_qc_config(cfg, p["work"])
    mask = build_mask(rgb, cfg, cfg["pass2"])
    ov = overlay(rgb, mask)
    ov.save(p["work"] / "analyze-mask-overlay.png")
    save_crop(ov, roi_box(rgb.shape, cfg), int(cfg.get("zoom", 2)),
              p["work"] / "analyze-mask-zoom.png")
    report = {
        "source": rel(source),
        "candidate_pixels": int(np.count_nonzero(mask)),
        "roi_pixels": int(region_mask(rgb.shape, cfg).sum()),
        "qc_config": rel(qc_cfg),
    }
    (p["work"] / "analyze.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"stage": "analyze", **report}, ensure_ascii=False, indent=2))


def stage_pass(cfg, source, p, name):
    p["work"].mkdir(parents=True, exist_ok=True)
    rgb = np.asarray(Image.open(source).convert("RGB"))
    mask = build_mask(rgb, cfg, cfg[name])
    report = {"stage": name, "thresholds": cfg[name], "mask_pixels": int(np.count_nonzero(mask))}
    for method in ("telea", "ns"):
        result = inpaint(rgb, mask, cfg, method)
        Image.fromarray(result).save(p["work"] / f"{name}-{method}.png")
        save_crop(Image.fromarray(result), roi_box(rgb.shape, cfg),
                  int(cfg.get("zoom", 2)), p["work"] / f"{name}-{method}-crop.png")
    print(json.dumps(report, ensure_ascii=False, indent=2))


def stage_qc(cfg, source, p, variant):
    for d in p.values():
        d.mkdir(parents=True, exist_ok=True)
    result = p["work"] / f"{variant}.png"
    if not result.is_file():
        fail(f"Chưa có variant: {result} — chạy stage pass1/pass2 trước")
    qc_cfg = write_qc_config(cfg, p["work"])
    report = p["receipts"] / f"qc-{variant}.json"
    proc = subprocess.run(
        [sys.executable, str(QC_SCRIPT), "--original", str(source),
         "--result", str(result), "--config", str(qc_cfg), "--out", str(report)],
        cwd=ROOT, capture_output=True, text=True,
    )
    print(proc.stdout.strip() or proc.stderr.strip())
    return proc.returncode


def stage_finalize(cfg, source, p, variant):
    result = p["work"] / f"{variant}.png"
    if not result.is_file():
        fail(f"Chưa có variant: {result}")
    code = stage_qc(cfg, source, p, variant)   # fail → dừng, không xuất final
    if code != 0:
        raise SystemExit(code)
    for d in p.values():
        d.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    stem = source.stem
    final = p["final"] / f"{stem}__retouch__{stamp}.png"

    before = Image.open(source).convert("RGB")
    after = Image.open(result).convert("RGB")
    after.save(final)

    sheet = Image.new("RGB", (before.width * 2, before.height + 28), (255, 255, 255))
    sheet.paste(before, (0, 28))
    sheet.paste(after, (before.width, 28))
    draw = ImageDraw.Draw(sheet)
    draw.text((8, 8), "BEFORE", fill=(0, 0, 0))
    draw.text((before.width + 8, 8), "AFTER", fill=(0, 0, 0))
    review = p["review"] / f"{stem}__retouch__{stamp}__before-after.jpg"
    sheet.save(review, quality=90)

    receipt = p["receipts"] / f"{stem}__retouch__{stamp}.json"
    receipt.write_text(json.dumps({
        "source": rel(source),
        "final": rel(final),
        "review": rel(review),
        "variant": variant,
        "config": cfg,
        "qc": json.loads((p["receipts"] / f"qc-{variant}.json").read_text(encoding="utf-8")),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": True, "final": rel(final),
        "review": rel(review),
        "receipt": rel(receipt),
    }, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", required=True)
    parser.add_argument("--stage", required=True,
                        choices=("analyze", "pass1", "pass2", "qc", "finalize"))
    parser.add_argument("--variant", help="pass1-telea | pass1-ns | pass2-telea | pass2-ns")
    args = parser.parse_args()
    cfg = load_config(args.config)
    source, p = paths(cfg)
    if args.stage in ("qc", "finalize") and not args.variant:
        fail("stage qc/finalize cần --variant")
    code = {
        "analyze": lambda: stage_analyze(cfg, source, p),
        "pass1": lambda: stage_pass(cfg, source, p, "pass1"),
        "pass2": lambda: stage_pass(cfg, source, p, "pass2"),
        "qc": lambda: stage_qc(cfg, source, p, args.variant),
        "finalize": lambda: stage_finalize(cfg, source, p, args.variant),
    }[args.stage]()
    if isinstance(code, int) and code != 0:
        raise SystemExit(code)


if __name__ == "__main__":
    main()
