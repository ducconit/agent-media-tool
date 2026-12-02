#!/usr/bin/env python3
"""Bộ nhớ dùng chung cho agent-video-editor — chỉ dùng Python stdlib.

Mọi output là JSON để agent dễ parse. Không GPU, không network, không dependency.

Ví dụ:
  python scripts/memory.py init-db
  python scripts/memory.py project add launch-video --name "Launch video" --brief "..."
  python scripts/memory.py project register <slug> --name "..."   # đăng ký thư mục có sẵn
  python scripts/memory.py project list
  python scripts/memory.py rule add --scope project --project launch-video --rule "..." --why "..."
  python scripts/memory.py rule list [--project launch-video]
  python scripts/memory.py rule hit <id>
  python scripts/memory.py experience add --task caption --situation "..." --action "..." \
      --outcome failure --signal "..." --lesson "..." [--project launch-video]
  python scripts/memory.py experience recall --task caption [--query "..."] [--limit 5]
  python scripts/memory.py experience apply <id>
  python scripts/memory.py experience promote <id> --scope project [--project launch-video]
  python scripts/memory.py experience list [--project launch-video]
  python scripts/memory.py preference set --key caption_style --value "..." [--context global]
  python scripts/memory.py preference list
  python scripts/memory.py run start --project launch-video --request "..."  # tự register nếu thư mục có sẵn
  python scripts/memory.py doctor --fix       # tự đăng ký mọi project orphan
  python scripts/memory.py run event <run_id> --level error --tool ffmpeg --message "..."
  python scripts/memory.py run finish <run_id> --status done --final out/final/x.mp4 --receipt out/receipts/x.json
  python scripts/memory.py check add <run_id> --check loudness --passed|--failed --detail "..."
  python scripts/memory.py stats
  python scripts/memory.py doctor
"""

import argparse
import json
import re
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data" / "agent.db"
SCHEMA = ROOT / "db" / "schema.sql"
TEMPLATE = ROOT / "templates" / "project"
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def emit(payload):
    print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))


def fail(message, code=1):
    print(json.dumps({"error": message}, ensure_ascii=False), file=sys.stderr)
    raise SystemExit(code)


def connect(path):
    path = Path(path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path), timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    return con


def require_db(path):
    if not Path(path).expanduser().exists():
        fail(f"DB chưa tồn tại: {path}. Chạy: python scripts/memory.py --db {path} init-db")
    return connect(path)


def rows_to_list(rows):
    return [dict(r) for r in rows]


def clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


# --------------------------------------------------------------------------
# db
# --------------------------------------------------------------------------
def cmd_init_db(args):
    if not SCHEMA.exists():
        fail(f"Thiếu file schema: {SCHEMA}")
    con = connect(args.db)
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    con.commit()
    tables = rows_to_list(con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall())
    emit({"ok": True, "db": str(args.db), "tables": [t["name"] for t in tables]})


# --------------------------------------------------------------------------
# projects
# --------------------------------------------------------------------------
def scaffold(slug, name):
    dest = ROOT / "projects" / slug
    if dest.exists():
        fail(f"Project đã tồn tại: {dest}")
    if TEMPLATE.exists():
        shutil.copytree(TEMPLATE, dest)
    else:
        for rel in ("memory", "assets/raw", "assets/derived", "references",
                    "out/work", "out/final", "out/review", "out/receipts"):
            (dest / rel).mkdir(parents=True, exist_ok=True)
            (dest / rel / ".gitkeep").touch(exist_ok=True)

    meta_path = dest / "meta.json"
    meta = {}
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta.update({"id": slug, "name": name, "status": "active", "created_at": now()})
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for md in dest.rglob("*.md"):
        text = md.read_text(encoding="utf-8")
        md.write_text(text.replace("<project>", name), encoding="utf-8")
    return dest


def cmd_project_add(args):
    slug = args.slug
    if not SLUG_RE.match(slug):
        fail("Slug không hợp lệ. Dùng chữ thường, số, '-' hoặc '_' (2-64 ký tự).")
    con = require_db(args.db)
    if con.execute("SELECT 1 FROM projects WHERE id = ?", (slug,)).fetchone():
        fail(f"Project đã có trong DB: {slug}")
    name = args.name or slug
    dest = scaffold(slug, name)
    con.execute(
        "INSERT INTO projects (id, name, path, brief) VALUES (?,?,?,?)",
        (slug, name, f"projects/{slug}", args.brief or ""),
    )
    con.commit()
    emit({"ok": True, "id": slug, "path": str(dest.relative_to(ROOT))})


def fill_missing_template(dest, name):
    """Copy file từ template còn thiếu; KHÔNG đụng vào file của user."""
    added = []
    if TEMPLATE.is_dir():
        for src in sorted(TEMPLATE.rglob("*")):
            if not src.is_file():
                continue
            target = dest / src.relative_to(TEMPLATE)
            if target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
            if target.suffix == ".md":
                target.write_text(
                    target.read_text(encoding="utf-8").replace("<project>", name),
                    encoding="utf-8",
                )
            added.append(str(target.relative_to(ROOT)))

    meta_path = dest / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    meta.update({"id": dest.name, "name": name, "status": "active"})
    meta.setdefault("created_at", now())
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return added


def ensure_project(con, slug):
    """Tự đăng ký thư mục projects/<slug> nếu có nhưng DB chưa có row."""
    if not slug or not SLUG_RE.match(slug):
        return None
    if con.execute("SELECT 1 FROM projects WHERE id = ?", (slug,)).fetchone():
        return None
    dest = ROOT / "projects" / slug
    if not dest.is_dir():
        fail(f"Project '{slug}' không có thư mục — tạo bằng: python scripts/memory.py project add {slug}")
    added = fill_missing_template(dest, slug)
    con.execute(
        "INSERT INTO projects (id, name, path, brief) VALUES (?,?,?,?)",
        (slug, slug, f"projects/{slug}", ""),
    )
    con.commit()
    return added


def cmd_project_register(args):
    """Đăng ký thư mục project đã tồn tại; không ghi đè file của user."""
    slug = args.slug
    if not SLUG_RE.match(slug):
        fail("Slug không hợp lệ. Dùng chữ thường, số, '-' hoặc '_' (2-64 ký tự).")
    dest = ROOT / "projects" / slug
    if not dest.is_dir():
        fail(f"Không tìm thấy thư mục project: {dest}")
    con = require_db(args.db)
    if con.execute("SELECT 1 FROM projects WHERE id = ?", (slug,)).fetchone():
        fail(f"Project đã có trong DB: {slug}")
    added = fill_missing_template(dest, args.name or slug)
    con.execute(
        "INSERT INTO projects (id, name, path, brief) VALUES (?,?,?,?)",
        (slug, args.name or slug, f"projects/{slug}", args.brief or ""),
    )
    con.commit()
    emit({"ok": True, "id": slug, "path": f"projects/{slug}", "added_files": added})


def cmd_project_list(args):
    con = require_db(args.db)
    rows = con.execute("""
        SELECT p.*,
               (SELECT COUNT(*) FROM assets a WHERE a.project_id = p.id) AS assets,
               (SELECT COUNT(*) FROM experiences e WHERE e.project_id = p.id) AS experiences,
               (SELECT COUNT(*) FROM rules r WHERE r.scope = 'project' AND r.project_id = p.id) AS rules
        FROM projects p ORDER BY p.updated_at DESC
    """).fetchall()
    emit(rows_to_list(rows))


# --------------------------------------------------------------------------
# rules
# --------------------------------------------------------------------------
def cmd_rule_add(args):
    con = require_db(args.db)
    if args.scope == "project":
        if not args.project:
            fail("--project là bắt buộc khi scope=project")
        if not con.execute("SELECT 1 FROM projects WHERE id=?", (args.project,)).fetchone():
            fail(f"Không tìm thấy project: {args.project}")
    project_id = args.project if args.scope == "project" else None
    cur = con.execute(
        "INSERT INTO rules (scope, project_id, rule, why, source, confidence) VALUES (?,?,?,?,?,?)",
        (args.scope, project_id, args.rule, args.why or "", args.source or "manual", args.confidence),
    )
    con.commit()
    emit({"ok": True, "id": cur.lastrowid})


def cmd_rule_list(args):
    con = require_db(args.db)
    rows = con.execute("""
        SELECT * FROM rules
        WHERE enabled = 1 AND (? IS NULL OR project_id IS NULL OR project_id = ?)
        ORDER BY confidence DESC, hits DESC, id DESC
    """, (args.project, args.project)).fetchall()
    emit(rows_to_list(rows))


def cmd_rule_hit(args):
    con = require_db(args.db)
    cur = con.execute(
        "UPDATE rules SET hits = hits + 1, updated_at = ? WHERE id = ?", (now(), args.id)
    )
    if cur.rowcount == 0:
        fail(f"Không tìm thấy rule id={args.id}")
    con.commit()
    emit({"ok": True, "id": args.id})


# --------------------------------------------------------------------------
# experiences
# --------------------------------------------------------------------------
def cmd_experience_add(args):
    con = require_db(args.db)
    auto_registered = ensure_project(con, args.project)
    if args.project and not con.execute(
        "SELECT 1 FROM projects WHERE id=?", (args.project,)
    ).fetchone():
        fail(f"Không tìm thấy project: {args.project}")
    evidence = json.dumps(args.evidence or [], ensure_ascii=False)

    # Dedup: cùng task + lesson (không phân biệt hoa thường) → tăng confidence.
    dup = con.execute("""
        SELECT id, confidence, severity FROM experiences
        WHERE lower(task_type) = lower(?) AND lower(lesson) = lower(?)
        ORDER BY id LIMIT 1
    """, (args.task, args.lesson)).fetchone()
    if dup:
        confidence = clamp(dup["confidence"] + 0.1)
        severity = max(dup["severity"], args.severity)
        con.execute(
            "UPDATE experiences SET confidence=?, severity=?, signal=coalesce(?,signal) WHERE id=?",
            (confidence, severity, args.signal, dup["id"]),
        )
        con.commit()
        emit({"ok": True, "duplicate": True, "id": dup["id"], "confidence": confidence,
              "auto_registered": bool(auto_registered)})
        return

    cur = con.execute("""
        INSERT INTO experiences
          (project_id, task_type, situation, action, outcome, signal, lesson,
           evidence, confidence, severity)
        VALUES (?,?,?,?,?,?,?,?,?,?)
    """, (args.project, args.task, args.situation, args.action_text, args.outcome,
          args.signal or "", args.lesson, evidence, args.confidence, args.severity))
    con.commit()
    emit({"ok": True, "duplicate": False, "id": cur.lastrowid,
          "auto_registered": bool(auto_registered)})


def cmd_experience_recall(args):
    con = require_db(args.db)
    kw = f"%{args.query.lower()}%" if args.query else None
    exps = con.execute("""
        SELECT * FROM experiences
        WHERE (? IS NULL OR project_id IS NULL OR project_id = ?)
          AND (? IS NULL OR lower(task_type) LIKE ?
               OR lower(situation) LIKE ? OR lower(lesson) LIKE ?)
        ORDER BY (confidence * 2 + severity) DESC, created_at DESC
        LIMIT ?
    """, (args.project, args.project, kw, kw, kw, kw, args.limit)).fetchall()
    rules = con.execute("""
        SELECT id, scope, project_id, rule, confidence, hits FROM rules
        WHERE enabled = 1 AND (? IS NULL OR project_id IS NULL OR project_id = ?)
        ORDER BY confidence DESC, hits DESC LIMIT ?
    """, (args.project, args.project, min(args.limit, 5))).fetchall()
    emit({"experiences": rows_to_list(exps), "rules": rows_to_list(rules)})


def cmd_experience_apply(args):
    con = require_db(args.db)
    cur = con.execute("""
        UPDATE experiences SET times_applied = times_applied + 1, last_applied_at = ? WHERE id = ?
    """, (now(), args.id))
    if cur.rowcount == 0:
        fail(f"Không tìm thấy experience id={args.id}")
    con.commit()
    emit({"ok": True, "id": args.id})


def cmd_experience_promote(args):
    """Biến một experience thành rule. Promote global bắt buộc có user duyệt (xem LEARNING.md)."""
    con = require_db(args.db)
    exp = con.execute("SELECT * FROM experiences WHERE id=?", (args.id,)).fetchone()
    if not exp:
        fail(f"Không tìm thấy experience id={args.id}")
    if args.scope == "project":
        project_id = args.project or exp["project_id"]
        if not project_id:
            fail("Cần --project để promote lên project rule")
        if not con.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
            fail(f"Không tìm thấy project: {project_id}")
    else:
        project_id = None
    cur = con.execute(
        "INSERT INTO rules (scope, project_id, rule, why, source, confidence) VALUES (?,?,?,?,?,?)",
        (args.scope, project_id, exp["lesson"], exp["signal"],
         f"experience:{exp['id']}", exp["confidence"]),
    )
    con.commit()
    emit({"ok": True, "rule_id": cur.lastrowid, "scope": args.scope})


def cmd_experience_list(args):
    con = require_db(args.db)
    rows = con.execute("""
        SELECT id, project_id, task_type, outcome, signal, lesson, confidence,
               severity, times_applied, created_at
        FROM experiences
        WHERE (? IS NULL OR project_id IS NULL OR project_id = ?)
        ORDER BY created_at DESC LIMIT ?
    """, (args.project, args.project, args.limit)).fetchall()
    emit(rows_to_list(rows))


# --------------------------------------------------------------------------
# preferences
# --------------------------------------------------------------------------
def cmd_preference_set(args):
    con = require_db(args.db)
    con.execute("""
        INSERT INTO preferences (key, value, context, confidence, source_experience_id, updated_at)
        VALUES (?,?,?,?,?,?)
        ON CONFLICT(key) DO UPDATE SET
          value = excluded.value,
          context = excluded.context,
          confidence = excluded.confidence,
          source_experience_id = excluded.source_experience_id,
          updated_at = excluded.updated_at
    """, (args.key, args.value, args.context, args.confidence, args.from_experience, now()))
    con.commit()
    emit({"ok": True, "key": args.key})


def cmd_preference_list(args):
    con = require_db(args.db)
    emit(rows_to_list(con.execute("SELECT * FROM preferences ORDER BY key").fetchall()))


# --------------------------------------------------------------------------
# runs / QC
# --------------------------------------------------------------------------
def cmd_run_start(args):
    con = require_db(args.db)
    auto_registered = ensure_project(con, args.project)
    if args.project and not con.execute(
        "SELECT 1 FROM projects WHERE id=?", (args.project,)
    ).fetchone():
        fail(f"Không tìm thấy project: {args.project}")
    plan = Path(args.plan).read_text(encoding="utf-8") if args.plan else None
    cur = con.execute(
        "INSERT INTO runs (project_id, request, plan_json) VALUES (?,?,?)",
        (args.project, args.request, plan),
    )
    con.commit()
    emit({"ok": True, "run_id": cur.lastrowid, "auto_registered": bool(auto_registered)})


def cmd_run_event(args):
    con = require_db(args.db)
    con.execute("""
        INSERT INTO run_events (run_id, level, tool, args_json, result_json, message)
        VALUES (?,?,?,?,?,?)
    """, (args.run_id, args.level, args.tool, args.args_json, args.result_json, args.message))
    con.commit()
    emit({"ok": True, "run_id": args.run_id})


def cmd_run_finish(args):
    con = require_db(args.db)
    cur = con.execute("""
        UPDATE runs SET status=?, final_path=?, receipt_path=?, ended_at=? WHERE id=?
    """, (args.status, args.final, args.receipt, now(), args.run_id))
    if cur.rowcount == 0:
        fail(f"Không tìm thấy run id={args.run_id}")
    con.commit()
    emit({"ok": True, "run_id": args.run_id, "status": args.status})


def cmd_check_add(args):
    con = require_db(args.db)
    if not con.execute("SELECT 1 FROM runs WHERE id=?", (args.run_id,)).fetchone():
        fail(f"Không tìm thấy run id={args.run_id}")
    cur = con.execute(
        "INSERT INTO quality_checks (run_id, check_name, passed, detail) VALUES (?,?,?,?)",
        (args.run_id, args.check, 1 if args.passed else 0, args.detail or ""),
    )
    con.commit()
    emit({"ok": True, "id": cur.lastrowid})


# --------------------------------------------------------------------------
# maintenance
# --------------------------------------------------------------------------
TABLES = ("projects", "assets", "rules", "experiences", "preferences",
          "runs", "run_events", "quality_checks")


def cmd_stats(args):
    con = require_db(args.db)
    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES}
    integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    emit({"db": str(args.db), "counts": counts, "integrity": integrity})


def cmd_doctor(args):
    con = require_db(args.db)
    issues = []
    for table in TABLES:
        if not con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone():
            issues.append(f"Thiếu bảng: {table}")
    for p in con.execute("SELECT id, path FROM projects").fetchall():
        if not (ROOT / p["path"]).is_dir():
            issues.append(f"Project thiếu thư mục: {p['path']}")
    if not TEMPLATE.is_dir():
        issues.append(f"Thiếu template project: {TEMPLATE}")

    known = {r[0] for r in con.execute("SELECT id FROM projects").fetchall()}
    projects_dir = ROOT / "projects"
    orphans = sorted(
        d.name for d in projects_dir.iterdir()
        if d.is_dir() and SLUG_RE.match(d.name) and d.name not in known
    ) if projects_dir.is_dir() else []
    fixed = []
    if args.fix:
        for slug in orphans:
            added = ensure_project(con, slug)
            fixed.append({"slug": slug, "added_files": added or []})
        orphans = []
    emit({
        "ok": not issues,
        "db": str(args.db),
        "issues": issues,
        "orphan_projects": orphans,
        "auto_registered": fixed,
        "hint": "Chạy: python scripts/memory.py doctor --fix" if orphans else "",
    })


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--db", default=str(DEFAULT_DB), help=f"Đường dẫn DB (mặc định {DEFAULT_DB})")
    # Sub-parser chỉ override khi user gõ --db SAU tên lệnh; nếu không thì giữ giá trị parser chính.
    common_sub = argparse.ArgumentParser(add_help=False)
    common_sub.add_argument("--db", default=argparse.SUPPRESS)

    parser = argparse.ArgumentParser(parents=[common], description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init-db", parents=[common_sub], help="Tạo DB từ db/schema.sql")

    p = sub.add_parser("project", parents=[common_sub], help="Quản lý project")
    ps = p.add_subparsers(dest="action", required=True)
    pa = ps.add_parser("add", parents=[common_sub])
    pa.add_argument("slug")
    pa.add_argument("--name")
    pa.add_argument("--brief")
    pa.set_defaults(func=cmd_project_add)
    pr = ps.add_parser("register", parents=[common_sub])
    pr.add_argument("slug")
    pr.add_argument("--name")
    pr.add_argument("--brief")
    pr.set_defaults(func=cmd_project_register)
    ps.add_parser("list", parents=[common_sub]).set_defaults(func=cmd_project_list)

    p = sub.add_parser("rule", parents=[common_sub], help="Rule của project hoặc global")
    ps = p.add_subparsers(dest="action", required=True)
    pa = ps.add_parser("add", parents=[common_sub])
    pa.add_argument("--scope", choices=("global", "project"), required=True)
    pa.add_argument("--project")
    pa.add_argument("--rule", required=True)
    pa.add_argument("--why")
    pa.add_argument("--source")
    pa.add_argument("--confidence", type=float, default=0.6)
    pa.set_defaults(func=cmd_rule_add)
    pa = ps.add_parser("list", parents=[common_sub])
    pa.add_argument("--project")
    pa.set_defaults(func=cmd_rule_list)
    pa = ps.add_parser("hit", parents=[common_sub])
    pa.add_argument("id", type=int)
    pa.set_defaults(func=cmd_rule_hit)

    p = sub.add_parser("experience", parents=[common_sub], help="Kinh nghiệm từ lần làm sai/pass")
    ps = p.add_subparsers(dest="action", required=True)
    pa = ps.add_parser("add", parents=[common_sub])
    pa.add_argument("--task", required=True)
    pa.add_argument("--situation", required=True)
    pa.add_argument("--action", required=True, dest="action_text")
    pa.add_argument("--outcome", choices=("success", "failure", "partial"), required=True)
    pa.add_argument("--signal")
    pa.add_argument("--lesson", required=True)
    pa.add_argument("--project")
    pa.add_argument("--evidence", nargs="*", default=[])
    pa.add_argument("--confidence", type=float, default=0.5)
    pa.add_argument("--severity", type=int, default=1)
    pa.set_defaults(func=cmd_experience_add)
    pa = ps.add_parser("recall", parents=[common_sub])
    pa.add_argument("--task")
    pa.add_argument("--query")
    pa.add_argument("--project")
    pa.add_argument("--limit", type=int, default=5)
    pa.set_defaults(func=cmd_experience_recall)
    pa = ps.add_parser("apply", parents=[common_sub])
    pa.add_argument("id", type=int)
    pa.set_defaults(func=cmd_experience_apply)
    pa = ps.add_parser("promote", parents=[common_sub])
    pa.add_argument("id", type=int)
    pa.add_argument("--scope", choices=("project", "global"), required=True)
    pa.add_argument("--project")
    pa.set_defaults(func=cmd_experience_promote)
    pa = ps.add_parser("list", parents=[common_sub])
    pa.add_argument("--project")
    pa.add_argument("--limit", type=int, default=20)
    pa.set_defaults(func=cmd_experience_list)

    p = sub.add_parser("preference", parents=[common_sub], help="Preference của user")
    ps = p.add_subparsers(dest="action", required=True)
    pa = ps.add_parser("set", parents=[common_sub])
    pa.add_argument("--key", required=True)
    pa.add_argument("--value", required=True)
    pa.add_argument("--context", default="global")
    pa.add_argument("--confidence", type=float, default=0.6)
    pa.add_argument("--from-experience", type=int)
    pa.set_defaults(func=cmd_preference_set)
    ps.add_parser("list", parents=[common_sub]).set_defaults(func=cmd_preference_list)

    p = sub.add_parser("run", parents=[common_sub], help="Nhật ký lần chạy")
    ps = p.add_subparsers(dest="action", required=True)
    pa = ps.add_parser("start", parents=[common_sub])
    pa.add_argument("--project")
    pa.add_argument("--request", required=True)
    pa.add_argument("--plan")
    pa.set_defaults(func=cmd_run_start)
    pa = ps.add_parser("event", parents=[common_sub])
    pa.add_argument("run_id", type=int)
    pa.add_argument("--level", choices=("info", "warn", "error"), default="info")
    pa.add_argument("--tool")
    pa.add_argument("--message")
    pa.add_argument("--args-json")
    pa.add_argument("--result-json")
    pa.set_defaults(func=cmd_run_event)
    pa = ps.add_parser("finish", parents=[common_sub])
    pa.add_argument("run_id", type=int)
    pa.add_argument("--status", choices=("done", "failed", "partial"), required=True)
    pa.add_argument("--final")
    pa.add_argument("--receipt")
    pa.set_defaults(func=cmd_run_finish)

    p = sub.add_parser("check", parents=[common_sub], help="Kết quả QC")
    ps = p.add_subparsers(dest="action", required=True)
    pa = ps.add_parser("add", parents=[common_sub])
    pa.add_argument("run_id", type=int)
    pa.add_argument("--check", required=True)
    group = pa.add_mutually_exclusive_group(required=True)
    group.add_argument("--passed", action="store_true")
    group.add_argument("--failed", action="store_true")
    pa.add_argument("--detail")
    pa.set_defaults(func=cmd_check_add)

    sub.add_parser("stats", parents=[common_sub]).set_defaults(func=cmd_stats)
    pa = sub.add_parser("doctor", parents=[common_sub], help="Kiểm tra DB + project orphan")
    pa.add_argument("--fix", action="store_true", help="Tự đăng ký project có thư mục nhưng thiếu row")
    pa.set_defaults(func=cmd_doctor)
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    if args.cmd == "init-db":
        cmd_init_db(args)
        return
    if not hasattr(args, "func"):
        parser.error("Thiếu lệnh con")
    args.func(args)


if __name__ == "__main__":
    main()
