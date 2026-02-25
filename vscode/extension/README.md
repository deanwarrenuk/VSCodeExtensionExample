# dummymsg_async LSP Helper (v0.1)

This folder is a VS Code extension that launches a **Python** Language Server (LSP) over **stdio**.

- **Extension (TypeScript):** `src/` → builds to `dist/`
- **Python server:** `server/server.py` (uses `pygls`)

## What it checks
If a file imports `dummymsg_async` and calls `send(...)` but never calls `handle_response(...)`,
it publishes a **Warning** diagnostic at the first `send(...)` call.

## Run (dev)
Prereqs:
- Node.js + npm
- Python 3.10+

Steps:
1. Open **this** folder (`vscode/extension/`) in VS Code.
2. `npm install`
3. `npm run compile`
4. Press `F5` (Extension Development Host)

Python deps (in a terminal, in this folder):
```bash
python -m venv server/.venv
# Windows: server\.venv\Scripts\activate
# macOS/Linux: source server/.venv/bin/activate
pip install -r server/requirements.txt
```

### Choosing Python
By default, the extension uses:
- **Windows:** `python`
- **macOS/Linux:** `python3`

You can override via:
`Settings → dummymsg_async LSP → Python Path` (`dummymsgAsyncLsp.pythonPath`).
