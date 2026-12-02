#!/usr/bin/env python3
"""Skills sống DUY NHẤT ở `.agents/skills` — harness nào không đọc được chỗ đó thì nhận symlink.

    .agents/skills/<name>/SKILL.md        ← nguồn duy nhất, track trong git
    .claude/skills      -> ../.agents/skills     (Claude Code)
    .opencode/skills    -> ../.agents/skills     (OpenCode)

Sửa 1 skill là mọi harness thấy ngay, không cần cài lại, không có bản copy nào lệch nhau.

PHẠM VI: chỉ trong repo này. Không ghi vào ~/.claude, ~/.config/opencode, ~/.agents —
studio (skills/rules/mcp) thuộc về repo, mỗi repo tự cài cho harness của nó.

Dùng:
  python3 scripts/install_harness.py --list        # liệt kê skill + description
  python3 scripts/install_harness.py               # xem trước (mặc định dry-run)
  python3 scripts/install_harness.py --apply       # tạo symlink trong repo
  python3 scripts/install_harness.py --check       # kiểm tra link gãy/thiếu
  python3 scripts/install_harness.py --target claude-code --apply
  python3 scripts/install_harness.py --mode copy --apply    # Windows: copy thay vì symlink
  python3 scripts/install_harness.py --force --apply        # thay symlink trỏ sai / dir chỉ chứa symlink cũ

Không bao giờ xoá thư mục thật có skill lạ; gặp thì báo `skip-real-dir`.
"""

import argparse
import json
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / ".agents" / "skills"          # nguồn duy nhất

# harness -> thư mục skill TRONG REPO (luôn là symlink tới SRC).
# Không có target global: skills/rules/mcp nằm trong phạm vi repo.
TARGETS = {
    "opencode": Path(".opencode/skills"),
    "claude-code": Path(".claude/skills"),
    "agents": Path(".agents/skills"),
}


def parse_frontmatter(text):
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    meta = {}
    for line in text[3:end].splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    return meta


def discover():
    found = []
    if not SRC.is_dir():
        return found
    for skill_file in sorted(SRC.glob("*/SKILL.md")):
        meta = parse_frontmatter(skill_file.read_text(encoding="utf-8"))
        found.append({
            "name": meta.get("name") or skill_file.parent.name,
            "dir": skill_file.parent,
            "description": meta.get("description", ""),
        })
    return found


def dir_is_ours(path):
    """Dir thật nhưng chỉ chứa symlink trỏ về SRC → được phép thay bằng symlink."""
    if not path.is_dir() or path.is_symlink():
        return False
    entries = list(path.iterdir())
    if not entries:
        return True
    for entry in entries:
        if not entry.is_symlink():
            return False
        try:
            entry.resolve().relative_to(SRC)
        except ValueError:
            return False
    return True


def link_to(target_dir, src, apply, force, mode="symlink"):
    """Tạo <target_dir> trỏ tới `src` (rel) hoặc copy nội dung khi mode=copy."""
    rel = os.path.relpath(src, target_dir.parent)
    if mode == "copy":
        if target_dir.is_symlink() or dir_is_ours(target_dir):
            if apply:
                if target_dir.is_symlink():
                    target_dir.unlink()
                else:
                    shutil.rmtree(target_dir)
            else:
                return {"action": "copy (dry-run, thay symlink cũ)", "path": str(target_dir)}
        elif target_dir.exists():
            return {"action": "skip-real-dir", "path": str(target_dir),
                    "fix": "dir thật có skill lạ — không ghi đè"}
        if apply:
            shutil.copytree(src, target_dir)
        return {"action": "copy" if apply else "copy (dry-run)", "path": str(target_dir)}

    if target_dir.is_symlink():
        if target_dir.resolve() == src.resolve():
            return {"action": "unchanged", "path": str(target_dir), "to": rel}
        if not force:
            return {"action": "skip-foreign-symlink", "path": str(target_dir),
                    "fix": "dùng --force để trỏ lại về .agents/skills"}
        if apply:
            target_dir.unlink()
            os.symlink(rel, target_dir, target_is_directory=True)
        return {"action": "relink" if apply else "relink (dry-run)",
                "path": str(target_dir), "to": rel}

    if target_dir.exists():
        if not force or not dir_is_ours(target_dir):
            return {"action": "skip-real-dir", "path": str(target_dir),
                    "fix": "dir thật đang có nội dung lạ — xem tay, hoặc --force nếu "
                           "toàn symlink cũ của repo"}
        if apply:
            shutil.rmtree(target_dir)
            os.symlink(rel, target_dir, target_is_directory=True)
        return {"action": "replace-dir" if apply else "replace-dir (dry-run)",
                "path": str(target_dir), "to": rel}

    if apply:
        target_dir.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(rel, target_dir, target_is_directory=True)
    return {"action": "link" if apply else "link (dry-run)",
            "path": str(target_dir), "to": rel}


def check():
    report = {"source": str(SRC), "scope": "repo", "problems": []}
    if not SRC.is_dir():
        report["problems"].append({"what": "source", "path": str(SRC),
                                   "why": "thiếu .agents/skills"})
    for target in ("opencode", "claude-code"):
        dest = ROOT / TARGETS[target]
        ok = dest.is_symlink() and dest.resolve() == SRC.resolve()
        if not ok:
            report["problems"].append({"what": target, "path": str(dest),
                                       "why": "chưa trỏ về .agents/skills"})
    for skill in discover():
        if not (skill["dir"] / "SKILL.md").exists():
            report["problems"].append({"what": "skill", "path": str(skill["dir"]),
                                       "why": "thiếu SKILL.md"})
    report["ok"] = not report["problems"]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--target", choices=tuple(TARGETS) + ("all",), default="all")
    parser.add_argument("--mode", choices=("symlink", "copy"), default="symlink")
    parser.add_argument("--apply", action="store_true", help="Thực sự ghi (mặc định dry-run)")
    parser.add_argument("--force", action="store_true",
                        help="Thay symlink trỏ sai / dir chỉ chứa symlink cũ của repo")
    parser.add_argument("--check", action="store_true", help="Kiểm tra link gãy/thiếu")
    parser.add_argument("--list", action="store_true", help="Liệt kê skill")
    args = parser.parse_args()

    skills = discover()
    if args.list:
        print(json.dumps({"source": str(SRC), "count": len(skills),
                          "skills": [{"name": s["name"], "description": s["description"]}
                                     for s in skills]}, ensure_ascii=False, indent=2))
        return
    if args.check:
        print(json.dumps(check(), ensure_ascii=False, indent=2))
        return

    report = {"apply": args.apply, "mode": args.mode, "source": str(SRC),
              "scope": "repo", "links": {}}
    targets = [t for t in TARGETS if t != "agents"]
    if args.target != "all":
        targets = [] if args.target == "agents" else [args.target]

    for target in targets:
        report["links"][target] = link_to(ROOT / TARGETS[target], SRC, args.apply,
                                          args.force, args.mode)
    report["mcp_hint"] = ("python3 scripts/mcp_config.py --client <opencode|claude-code|generic> "
                          "[--out <file>]")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
