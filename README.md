# agent-video-editor

**Harness studio for agents** — tools, rules, skills, MCP, memory and self-learning for media work (image/video/audio). CPU-first, GPU when the device supports it. No cloud, no credits.

Start with [`docs/VISION.md`](docs/VISION.md); index in [`docs/README.md`](docs/README.md); behavior in [`docs/AGENTS.md`](docs/AGENTS.md).

```bash
source tools/env.sh                 # put ./tools on PATH
python3 scripts/memory.py init-db   # first run only
python3 scripts/memory.py doctor
python3 scripts/ensure_tool.py kinocut   # auto-install missing tool into ./tools
python3 scripts/mcp_config.py --client opencode --out opencode.json
```

`projects/` is gitignored and belongs to the user — never delete it.
