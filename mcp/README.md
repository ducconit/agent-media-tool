# mcp/ — cấu hình MCP của harness studio

`servers.json` là template dùng chung cho mọi máy. Placeholder `{{REPO_ROOT}}` được thay
bằng đường dẫn repo thật lúc sinh config — **không commit path của máy nào vào git**.

```bash
python3 scripts/mcp_config.py --client generic                 # format chung, mọi client
python3 scripts/mcp_config.py --client opencode --out opencode.json
python3 scripts/mcp_config.py --client claude-code             # in lệnh claude mcp add
```

| Server | Cần tool gì | Ghi chú |
|---|---|---|
| `kinocut` | `tools/venv/bin/kino` | Video typed tools, preflight + receipt |
| `imagemagick` | `tools/src/imagemagick-mcp/dist/index.js` + ImageMagick 7 | 57 tool edit ảnh |
| `comfyui` | ComfyUI chạy `127.0.0.1:8188` + GPU | Chỉ bật khi máy có GPU |

Chỉ bật server có tool tương ứng — `python3 scripts/ensure_tool.py <name>` nếu thiếu.
Sau khi đổi config, verify bằng `tools/list` / `/mcp` trong client. Schema do server công bố
là chuẩn, không phải file này.
