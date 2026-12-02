#!/usr/bin/env python3
"""Sinh MCP config cho từng client từ mcp/servers.json — không hardcode path máy.

PHẠM VI: chỉ trong repo này. MCP server của studio thuộc về repo — không sửa config global
(`~/.config/opencode`, `~/.claude.json`, ...). `--out` bắt buộc nằm trong repo.

Dùng:
  python3 scripts/mcp_config.py --client generic               # stdout JSON
  python3 scripts/mcp_config.py --client opencode --out .opencode/opencode.json
  python3 scripts/mcp_config.py --client claude-code           # in lệnh claude mcp add (chạy trong repo)
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "mcp" / "servers.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--client", choices=("generic", "opencode", "claude-code"), default="generic")
    parser.add_argument("--out", help="Ghi vào file thay vì stdout")
    args = parser.parse_args()

    data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    data.pop("_comment", None)
    servers = json.loads(json.dumps(data["mcpServers"]).replace("{{REPO_ROOT}}", str(ROOT)))

    if args.client == "claude-code":
        commands = []
        for name, cfg in servers.items():
            parts = [f"claude mcp add {name} --"]
            if cfg.get("env"):
                for key, value in cfg["env"].items():
                    parts.insert(2, f"-e {key}={value}")
            parts.append(cfg["command"])
            parts.extend(cfg.get("args", []))
            commands.append(" ".join(parts))
        result = "\n".join(commands)
    elif args.client == "opencode":
        mcp = {}
        for name, cfg in servers.items():
            mcp[name] = {
                "type": "local",
                "command": [cfg["command"]] + cfg.get("args", []),
                "environment": cfg.get("env", {}),
                "enabled": True,
            }
        result = json.dumps({"$schema": "https://opencode.ai/config.json", "mcp": mcp},
                            ensure_ascii=False, indent=2)
    else:
        result = json.dumps({"mcpServers": servers}, ensure_ascii=False, indent=2)

    if args.out:
        path = Path(args.out).expanduser()
        try:
            path.resolve().relative_to(ROOT)
        except ValueError:
            raise SystemExit(
                f"--out phải nằm trong repo ({ROOT}). Không ghi config MCP ra ngoài repo "
                "— studio là phạm vi repo, không sửa config global của harness."
            )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(result + "\n", encoding="utf-8")
        print(json.dumps({"client": args.client, "out": str(path)}, ensure_ascii=False))
    else:
        print(result)


if __name__ == "__main__":
    main()
