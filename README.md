# agent-video-editor

Local, open-source media editing for AI agents. CPU-first, GPU when the device supports it. No cloud, no credits.

All documentation is in [`docs/`](docs/README.md). Agents start at [`docs/AGENTS.md`](docs/AGENTS.md).

```bash
source tools/env.sh                 # put ./tools on PATH
python3 scripts/memory.py init-db   # first run only
python3 scripts/memory.py doctor
python3 scripts/ensure_tool.py kinocut   # auto-install missing tool into ./tools
```

`projects/` is gitignored and belongs to the user — never delete it.
