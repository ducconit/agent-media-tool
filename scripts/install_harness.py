#!/usr/bin/env python3
"""Cài "studio" (skills + rules + MCP) vào harness đang dùng — mặc định dry-run.

Skills trong `skills/` chỉ là file; mỗi harness lại đọc ở thư mục khác nhau:
  opencode   -> .opencode/skills/<name>/SKILL.md   (global: ~/.config/opencode/skills)
  claude-code-> .claude/skills/<name>/SKILL.md     (global: ~/.claude/skills)
  agents     -> .agents/skills/<name>/SKILL.md     (dùng chung nhiều harness)

Dùng:
  python3 scripts/install_harness.py --list
  python3 scripts/install_harness.py --target opencode --apply
  python3 scripts/install_harness.py --target all --global --apply
  python3 scripts/install_harness.py --target claude-code --copy --apply

Không bao giờ ghi đè thư mục/skill đã tồn tại không phải symlink của repo này.
"""

import argparse
import json
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"

TARGETS = {
    "opencode": (Path(".opencode/skills"), Path.home() / ".config/opencode/skills"),
    "claude-code": (Path(".claude/skills"), Path.home() / ".claude/skills"),
    "agents": (Path(".agents/skills"), Path.home() / ".agents/skills"),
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
    if not SKILLS.is_dir():
        return found
    for skill_file in sorted(SKILLS.glob("*/SKILL.md")):
        meta = parse_frontmatter(skill_file.read_text(encoding="utf-8"))
        found.append({
            "name": meta.get("name") or skill_file.parent.name,
            "dir": skill_file.parent,
            "description": meta.get("description", ""),
        })
    return found


def dest_for(target, use_global):
    local, glob = TARGETS[target]
    return glob if use_global else ROOT / local


def install_one(skill_dir, dest_root, mode, apply):
    dest = dest_root / skill_dir.name
    if dest.is_symlink():
        if dest.resolve() == skill_dir.resolve():
            return {"name": skill_dir.name, "action": "unchanged", "path": str(dest)}
        action = "relink"
    elif dest.exists():
        return {"name": skill_dir.name, "action": "skip-exists", "path": str(dest)}
    else:
        action = "link" if mode == "symlink" else "copy"

    if not apply:
        return {"name": skill_dir.name, "action": action + " (dry-run)", "path": str(dest)}

    dest_root.mkdir(parents=True, exist_ok=True)
    if action in ("link", "relink"):
        if dest.is_symlink():
            dest.unlink()
        os.symlink(skill_dir.resolve(), dest, target_is_directory=True)
    else:
        shutil.copytree(skill_dir, dest)
    return {"name": skill_dir.name, "action": action, "path": str(dest)}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--target", choices=tuple(TARGETS) + ("all",), default="all")
    parser.add_argument("--mode", choices=("symlink", "copy"), default="symlink")
    parser.add_argument("--global", dest="use_global", action="store_true",
                        help="Cài vào thư mục home của harness thay vì trong repo")
    parser.add_argument("--apply", action="store_true", help="Thực sự ghi (mặc định chỉ in ra)")
    parser.add_argument("--list", action="store_true", help="Chỉ liệt kê skills tìm được")
    args = parser.parse_args()

    skills = discover()
    if args.list:
        print(json.dumps({"repo": str(ROOT), "count": len(skills),
                          "skills": [{"name": s["name"], "description": s["description"]}
                                     for s in skills]}, ensure_ascii=False, indent=2))
        return

    targets = list(TARGETS) if args.target == "all" else [args.target]
    report = {"repo": str(ROOT), "apply": args.apply, "mode": args.mode, "targets": {}}
    for target in targets:
        dest_root = dest_for(target, args.use_global)
        report["targets"][target] = {
            "dest": str(dest_root),
            "results": [install_one(s["dir"], dest_root, args.mode, args.apply) for s in skills],
        }
    report["mcp_hint"] = ("python3 scripts/mcp_config.py --client <opencode|claude-code|generic> "
                          "[--out <file>]  # rồi trỏ config của harness vào file đó")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
