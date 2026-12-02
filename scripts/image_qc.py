#!/usr/bin/env python3
"""QC ảnh BY DELTA — so sánh với ảnh gốc, không dùng ngưỡng màu tuyệt đối.

Tránh 2 lỗi thường gặp khi agent tự viết QC:
  - `assert outside == 0` → inpaint luôn có halo vài pixel ngoài ROI.
  - `assert 8 < pixel < 250` → ảnh có highlight/hair đen tự nhiên → fail giả.

Dùng:
  python3 scripts/image_qc.py --original in.jpg --result out.png \
      --config project/qc.json --out project/out/receipts/qc.json
  python3 scripts/image_qc.py --original in.jpg --result out.png --set halo_px=8

Config JSON (mọi field đều optional):
{
  "roi": [{"kind":"ellipse","center":[320,258],"radii":[245,105]}],
  "exclude": [{"kind":"ellipse","center":[200,205],"radii":[82,50]}],
  "max_y": 345,
  "halo_px": 5,
  "delta_thresh": 3,
  "max_delta": 160,
  "spot": {"threshold": 20, "min_area": 6, "max_ratio": 0.5}
}

Output JSON: {"ok": bool, "checks": [...], "metrics": {...}}
Exit code 0 nếu mọi check đạt, 1 nếu có check fail.
"""

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageFilter
import numpy as np

DEFAULTS = {
    "roi": [],
    "exclude": [],
    "max_y": None,
    "halo_px": 5,
    "delta_thresh": 3,
    "max_delta": 160,
    "spot": None,
}


def load_config(path, overrides):
    cfg = dict(DEFAULTS)
    if path:
        data = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("config phải là JSON object")
        cfg.update(data)
    for item in overrides:
        if "=" not in item:
            raise ValueError(f"--set cần dạng key=value, nhận: {item}")
        key, raw = item.split("=", 1)
        try:
            cfg[key] = json.loads(raw)
        except json.JSONDecodeError:
            cfg[key] = raw
    return cfg


def load_image(path):
    path = Path(path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(str(path))
    image = Image.open(path).convert("RGB")
    return image, np.asarray(image, dtype=np.int16)


def ellipse_mask(shape, spec):
    if spec.get("kind", "ellipse") != "ellipse":
        raise ValueError(f"kind không hỗ trợ: {spec.get('kind')}")
    h, w = shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = spec["center"]
    rx, ry = spec["radii"]
    return ((xx - cx) / max(rx, 1)) ** 2 + ((yy - cy) / max(ry, 1)) ** 2 <= 1.0


def allowed_mask(shape, cfg):
    h, w = shape[:2]
    yy, _ = np.mgrid[0:h, 0:w]
    mask = np.zeros((h, w), dtype=bool)
    for spec in cfg["roi"] or []:
        mask |= ellipse_mask(shape, spec)
    if not (cfg["roi"] or []):
        mask[:] = True
    if cfg.get("max_y") is not None:
        mask &= yy < int(cfg["max_y"])
    for spec in cfg["exclude"] or []:
        mask &= ~ellipse_mask(shape, spec)
    return mask


def dilate(mask, pixels):
    pixels = int(pixels)
    if pixels <= 0:
        return mask
    image = Image.fromarray((mask.astype(np.uint8) * 255), mode="L")
    image = image.filter(ImageFilter.MaxFilter(2 * pixels + 1))
    return np.asarray(image) > 0


def spot_count(image, mask, opts):
    """Đếm đốm tối cục bộ (blackhat) trong mask — cần OpenCV, có thì mới chạy."""
    try:
        import cv2
    except ImportError:
        return None, "skip: chưa có opencv (chạy: python3 scripts/ensure_tool.py opencv)"

    lab = cv2.cvtColor(np.asarray(image, dtype=np.uint8), cv2.COLOR_RGB2LAB)
    light = lab[:, :, 0]
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    blackhat = cv2.morphologyEx(light, cv2.MORPH_BLACKHAT, kernel)
    binary = (blackhat >= float(opts.get("threshold", 20))).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    min_area = int(opts.get("min_area", 6))
    return sum(
        1 for i in range(1, count)
        if stats[i, cv2.CC_STAT_AREA] >= min_area and np.any(mask[labels == i])
    ), ""


def check(name, passed, detail, **metrics):
    return {"name": name, "passed": bool(passed), "detail": detail, "metrics": metrics}


def run(original_path, result_path, cfg):
    original_im, original = load_image(original_path)
    result_im, result = load_image(result_path)
    if original.shape != result.shape:
        return {
            "ok": False,
            "checks": [check("size_match", False,
                             f"{original.shape} != {result.shape}")],
            "metrics": {},
        }

    allowed = allowed_mask(original.shape, cfg)
    expanded = dilate(allowed, cfg.get("halo_px", 5))
    diff = np.abs(original - result).max(axis=2)
    changed = diff > int(cfg.get("delta_thresh", 3))

    inside_changed = int(np.count_nonzero(changed & allowed))
    outside_changed = int(np.count_nonzero(changed & ~expanded))
    inside_delta = int(diff[allowed].max()) if inside_changed else 0
    changed_result = np.asarray(result_im)[changed]
    hard_pixels = int(
        np.count_nonzero(
            np.any(changed_result == 0, axis=1) | np.any(changed_result == 255, axis=1)
        )
    ) if inside_changed else 0

    checks = [
        check("size_match", True, "kích thước khớp"),
        check("changed_inside", inside_changed > 0,
              f"{inside_changed} pixel thay đổi trong vùng xử lý",
              changed_inside=inside_changed),
        check("outside_halo", outside_changed == 0,
              f"{outside_changed} pixel thay đổi ngoài vùng + halo {cfg.get('halo_px', 5)}px",
              changed_outside=outside_changed),
        check("delta_extremes", inside_delta <= int(cfg.get("max_delta", 160)),
              f"delta lớn nhất trong vùng = {inside_delta} (giới hạn {cfg.get('max_delta', 80)})",
              max_delta=inside_delta),
        check("no_hard_holes", hard_pixels == 0,
              f"{hard_pixels} pixel chuyển thành đen/trắng tuyệt đối",
              hard_pixels=hard_pixels),
    ]

    spot_cfg = cfg.get("spot")
    if spot_cfg:
        before, note = spot_count(original_im, allowed, spot_cfg)
        after, note2 = spot_count(result_im, allowed, spot_cfg)
        if before is None:
            checks.append(check("spot_count", True, note or note2 or "bỏ qua", skipped=True))
        else:
            ratio = after / before if before else 0.0
            checks.append(check(
                "spot_count", ratio <= float(spot_cfg.get("max_ratio", 0.5)),
                f"đốm tối {before} → {after} ({ratio:.0%}), giới hạn {spot_cfg.get('max_ratio', 0.5)}",
                before=before, after=after, ratio=round(ratio, 4),
            ))

    metrics = {
        "changed_inside": inside_changed,
        "changed_outside": outside_changed,
        "max_delta": inside_delta,
        "hard_pixels": hard_pixels,
        "allowed_pixels": int(allowed.sum()),
        "halo_px": cfg.get("halo_px", 5),
    }
    return {"ok": all(c["passed"] for c in checks), "checks": checks, "metrics": metrics}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--original", required=True)
    parser.add_argument("--result", required=True)
    parser.add_argument("--config")
    parser.add_argument("--out", help="Ghi JSON kết quả vào file")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                        help="Override config, có thể lặp")
    args = parser.parse_args()
    try:
        cfg = load_config(args.config, args.set)
        report = run(args.original, args.result, cfg)
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
        raise SystemExit(2)

    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        path = Path(args.out).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")
    print(text)
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
