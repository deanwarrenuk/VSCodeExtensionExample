# VSCode Extension Example - using the 'dummymsg_async' library

A tiny in-memory async messaging library, paired with a VS Code extension that
detects common misuse at edit time.

This project exists as a demo: the library is intentionally useless so the focus
stays on the tooling around it — specifically, how a custom LSP server can encode
library-specific knowledge into editor diagnostics and quick-fixes that generic
AI tools like Copilot cannot reliably replicate (at present, anyhow).

---

## The library

### Installation

Copy `dummymsg_async.py` into your project, or add the`lib/` directory to your `PYTHONPATH`.


### API

Use as follows e.g.

```python
import dummymsg_async as dm

def on_response(response: str) -> None:
    print(response)  # called asynchronously, 1–20 s after send()

dm.handle_response(on_response)
dm.send("hello")
```

#### `handle_response(handler)`

Register a callback that receives each inbound response string. Can be called at
any point — responses that arrive before registration are buffered (up to 100) and
flushed immediately when a handler is eventually registered.

#### `send(message)`

Enqueue `message` for delivery. A simulated `"ACK: <message>"` response is
dispatched on a background daemon thread after a random 1–20 s delay, mimicking
real-world async I/O without any network dependency.

### Running the example

```bash
python example.py
```

```
[14:02:01] → sent: 'hello'
[14:02:01] → sent: 'world'
Waiting up to 25 s for async responses…
[14:02:08] ← ACK: hello
[14:02:19] ← ACK: world
done.
```

---

## The VS Code extension

The extension runs a Python LSP server alongside your editor and provides
library-aware diagnostics and quick-fixes for `dummymsg_async` usage — things a
generic tool like Copilot can only guess at.

### Features

**Diagnostic: missing `handle_response()`**

If `send()` is called anywhere in a file without a corresponding
`handle_response()` registration, a warning is raised on the first `send()` call.

```
dummymsg_async: send() called without handle_response() in this file.
Responses will be silently queued until a handler is registered.  [DUMMY001]
```

This catches the most common misuse pattern before you ever run the code.

**Quick-fix: Add handler stub**

Clicking ✨ → *Add handle_response() handler* inserts correct boilerplate
immediately above the offending `send()` call, respecting whichever import style
you used:

```python
# inserted automatically — import dummymsg_async as dm style:
def _on_response(response: str) -> None:
    print(f"Response received: {response}")  # TODO: handle response

dm.handle_response(_on_response)

dm.send("hello")  # ← warning clears after insertion
```

The fix is deterministic and AST-aware — it always uses the correct module alias
or bare name, never guesses.

### Why a custom LSP server rather than relying on Copilot?

Copilot reads your diagnostic message and surrounding code and makes an educated
guess. It does not know your library's calling conventions, buffering behaviour, or
what a correct handler looks like. The LSP server does, because you wrote it.
The quick-fix it produces is always structurally correct; Copilot's may not be.

### Requirements

- VS Code 1.85+
- Python 3.9+ with `pygls` and `lsprotocol` available (see `requirements.txt`)
- Node.js (to build the extension from source)

### Installation

```bash
cd vscode/extension
npm install
npm run compile
```

Then press `F5` in VS Code to launch an Extension Development Host, or package
with `vsce package` for local installation.

---

## Project structure

```
├── lib/
│   ├── dummymsg_async.py       # the library
│   └── example.py              # end-to-end usage demo
└── vscode/extension/
    ├── src/extension.ts        # VS Code extension entry point
    ├── server/
    │   ├── server.py           # Python LSP server (diagnostics + quick-fixes)
    │   └── requirements.txt    # pygls, lsprotocol
    ├── package.json            # extension manifest — declares its name, activation
    │                           # events, commands, settings, and npm dependencies
    ├── .vscode/
    │   ├── launch.json         # tells F5 how to open an Extension Development Host
    │   │                       # with the extension pre-loaded for debugging
    │   └── tasks.json          # runs `tsc` to compile extension.ts before launch
    └── tsconfig.json           # TypeScript compiler options
```

---

## License
The Unlicense