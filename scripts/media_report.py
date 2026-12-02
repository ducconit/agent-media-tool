#!/usr/bin/env python3
"""Tạo báo cáo HTML cho kết quả media và mở browser khi harness là CLI.

CLI (OpenCode/Claude Code/Antigravity/Codex...) thường không hiển thị ảnh → agent chỉ
đưa path là user khó trực quan. Script này sinh 1 file HTML tự chứa (ảnh/video/audio
tham chiếu tương đối) và tự mở trình duyệt mặc định nếu cần.

Không nhét nội dung media vào context agent — chỉ in 1 dòng JSON gồm path + trạng thái.

Dùng:
  python3 scripts/media_report.py --title "Xóa tàn nhang" \
      --item projects/demo/out/review/x__before-after.jpg:Before-after \
      --item projects/demo/out/final/x.png:Final \
      --qc projects/demo/out/receipts/qc-pass2-telea.json \
      --out projects/demo/out/review/report.html

Mở browser:
  --open / --no-open  (bắt buộc); mặc định auto theo env MEDIA_REPORT_OPEN=auto|always|never
  auto = mở khi phát hiện CLI harness (OPENCODE_SESSION_ID, CLAUDECODE, CODEX..., ...)
"""

import argparse
import html
import json
import os
import sys
import time
import webbrowser
from pathlib import Path

CLI_MARKERS = (
    "OPENCODE_SESSION_ID",
    "CLAUDECODE",
    "CODEX_SESSION_ID",
    "CODEX_HOME",
    "ANTIGRAVITY",
    "GEMINI_CLI",
    "CURSOR_AGENT",
    "TERMUX_VERSION",
)

STYLE = """
:root{color-scheme:dark;--bg:#0b1120;--card:#131c2e;--line:#263349;--fg:#e6edf7;--muted:#93a4c0;--ok:#3fb950;--bad:#f85149}
*{box-sizing:border-box}body{margin:0;padding:32px;background:var(--bg);color:var(--fg);
font:15px/1.55 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
h1{margin:0 0 4px;font-size:26px}.meta{color:var(--muted);font-size:13px;margin-bottom:24px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:20px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px;overflow:hidden}
.card h2{margin:0 0 12px;font-size:15px;font-weight:600}
img,video{width:100%;height:auto;border-radius:8px;display:block;background:#000}
audio{width:100%}a{color:#79c0ff}.notes{white-space:pre-wrap;margin:0 0 20px;color:var(--muted)}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left}
.pass{color:var(--ok)}.fail{color:var(--bad)}code{color:var(--muted);font-size:12px;word-break:break-all}
"""

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff"}
VIDEO_EXT = {".mp4", ".webm", ".mov", ".m4v", ".ogv"}
AUDIO_EXT = {".mp3", ".wav", ".ogg", ".m4a", ".flac"}


def parse_item(raw):
    if ":" in raw:
        path, label = raw.rsplit(":", 1)
    else:
        path, label = raw, Path(raw).name
    return Path(path).expanduser(), label


def render_item(path, label, base):
    try:
        src = html.escape(os.path.relpath(path.resolve(), base.resolve()))
    except ValueError:
        src = html.escape(path.resolve().as_uri())
    title = html.escape(label)
    suffix = path.suffix.lower()
    if suffix in IMAGE_EXT:
        body = f'<img src="{src}" alt="{title}">'
    elif suffix in VIDEO_EXT:
        body = f'<video controls preload="metadata" src="{src}"></video>'
    elif suffix in AUDIO_EXT:
        body = f'<audio controls preload="metadata" src="{src}"></audio>'
    else:
        body = f'<a href="{src}">{html.escape(path.name)}</a>'
    return f'<section class="card"><h2>{title}</h2>{body}</section>'


def render_qc(qc_path):
    data = json.loads(Path(qc_path).expanduser().read_text(encoding="utf-8"))
    checks = data.get("checks", [])
    rows = []
    for c in checks:
        ok = c.get("passed")
        cls = "pass" if ok else "fail"
        mark = "PASS" if ok else "FAIL"
        rows.append(
            f'<tr><td class="{cls}">{mark}</td><td>{html.escape(str(c.get("name","")))}</td>'
            f'<td>{html.escape(str(c.get("detail","")))}</td></tr>'
        )
    ok = data.get("ok", all(c.get("passed") for c in checks))
    cls = "pass" if ok else "fail"
    return (
        f'<section class="card"><h2>QC <span class="{cls}">'
        f'{"PASS" if ok else "FAIL"}</span></h2>'
        '<table><tr><th></th><th>Check</th><th>Chi tiết</th></tr>'
        + "".join(rows) + "</table></section>"
    )


def open_policy(explicit):
    if explicit in ("always", "never"):
        return explicit == "always", "explicit"
    env = os.environ.get("MEDIA_REPORT_OPEN", "auto").lower()
    if env in ("always", "never"):
        return env == "always", "env MEDIA_REPORT_OPEN"
    if any(marker in os.environ for marker in CLI_MARKERS):
        return True, "CLI harness detected"
    return False, "unknown harness — dùng --open nếu muốn"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--title", default="Media report")
    parser.add_argument("--item", action="append", default=[], metavar="PATH[:LABEL]")
    parser.add_argument("--qc", help="File JSON từ scripts/image_qc.py")
    parser.add_argument("--notes", default="")
    parser.add_argument("--out", required=True, help="Đường dẫn file .html")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--open", dest="open_mode", action="store_const", const="always")
    group.add_argument("--no-open", dest="open_mode", action="store_const", const="never")
    parser.set_defaults(open_mode="auto")
    args = parser.parse_args()

    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    cards = []
    for raw in args.item:
        path, label = parse_item(raw)
        if not path.exists():
            cards.append(
                f'<section class="card"><h2>{html.escape(label)}</h2>'
                f'<p class="fail">Thiếu file: {html.escape(str(path))}</p></section>'
            )
        else:
            cards.append(render_item(path, label, out.parent))
    if args.qc:
        cards.append(render_qc(args.qc))

    document = (
        "<!doctype html><html lang='vi'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>{html.escape(args.title)}</title><style>{STYLE}</style></head><body>"
        f"<h1>{html.escape(args.title)}</h1>"
        f"<div class='meta'>Generated {time.strftime('%Y-%m-%d %H:%M:%S')} · "
        f"{len(args.item)} item(s)</div>"
        f"<p class='notes'>{html.escape(args.notes)}</p>"
        "<div class='grid'>" + "".join(cards) + "</div></body></html>"
    )
    out.write_text(document, encoding="utf-8")

    should, reason = open_policy(args.open_mode)
    opened = False
    if should:
        try:
            opened = bool(webbrowser.open(out.resolve().as_uri()))
        except Exception:
            opened = False
        if not opened:
            reason = "browser không khả dụng — mở thủ công từ path"
    print(json.dumps({
        "html": str(out),
        "items": len(args.item),
        "opened": opened,
        "reason": reason,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
