from __future__ import annotations

import ast
from typing import Any, Optional

from pygls.server import LanguageServer
from lsprotocol import types as lsp

ls = LanguageServer("dummymsg-async-lsp", "0.1.0")

DIAGNOSTIC_CODE = "DUMMY001"


def _analyze(source: str) -> Optional[lsp.Diagnostic]:
    """
    Parse the source and return a warning diagnostic if send() is called without
    handle_response() — the signal that responses will be silently queued forever.
    Encodes fix metadata (insertion line + callable reference) into diagnostic.data
    so the code-action handler can build the edit without re-parsing.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None

    module_aliases: set[str] = set()
    from_send = from_handle = False
    first_send: Optional[ast.Call] = None
    has_handle = False

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name == "dummymsg_async":
                    module_aliases.add(a.asname or "dummymsg_async")

        elif isinstance(node, ast.ImportFrom) and node.module == "dummymsg_async":
            for a in node.names:
                if a.name == "send":            from_send   = True
                if a.name == "handle_response": from_handle = True

        elif isinstance(node, ast.Call):
            fn = node.func
            via_module = (
                isinstance(fn, ast.Attribute)
                and isinstance(fn.value, ast.Name)
                and fn.value.id in module_aliases
            )
            if (via_module and fn.attr == "send") or (isinstance(fn, ast.Name) and fn.id == "send" and from_send):
                first_send = first_send or node
            if (via_module and fn.attr == "handle_response") or (isinstance(fn, ast.Name) and fn.id == "handle_response" and from_handle):
                has_handle = True

    if not (module_aliases or from_send or from_handle) or first_send is None or has_handle:
        return None

    line = first_send.lineno - 1
    col  = first_send.col_offset

    # Determine the correct callable reference for handle_response in this file.
    # If the user did `from dummymsg_async import ...` we call it bare; otherwise
    # we use whichever module alias they bound (e.g. `dm.handle_response`).
    if from_send or from_handle:
        handle_ref = "handle_response"
    else:
        handle_ref = f"{next(iter(module_aliases))}.handle_response"

    return lsp.Diagnostic(
        range=lsp.Range(
            start=lsp.Position(line=line, character=col),
            end=lsp.Position(line=line, character=getattr(first_send, "end_col_offset", col + 4)),
        ),
        message="dummymsg_async: send() called without handle_response() in this file.",
        severity=lsp.DiagnosticSeverity.Warning,
        source="dummymsg_async",
        code=DIAGNOSTIC_CODE,
        data={"insert_line": line, "handle_ref": handle_ref},
    )


def _publish(uri: str, source: str) -> None:
    """Analyze source and push the resulting diagnostics (0 or 1) to the client.
    Centralises analyze + publish so the LSP handlers stay trivial."""
    diag = _analyze(source)
    ls.publish_diagnostics(uri, [diag] if diag else [])


def _build_fix(handle_ref: str, insert_line: int) -> str:
    """
    Return the snippet to insert immediately before the first send() call.
    Generates a named handler function and the handle_response() registration
    so the user has working, editable boilerplate rather than an empty lambda.
    """
    # If the user calls handle_response bare (from-import style) we also emit a
    # bare import reminder; otherwise the module reference is already qualified.
    lines = [
        "def _on_response(response: str) -> None:",
        '    print(f"Response received: {response}")  # TODO: handle response',
        "",
        f"{handle_ref}(_on_response)",
        "",
    ]
    return "".join(f"{l}\n" for l in lines)


@ls.feature(
    lsp.TEXT_DOCUMENT_CODE_ACTION,
    lsp.CodeActionOptions(code_action_kinds=[lsp.CodeActionKind.QuickFix]),
)
def code_action(params: lsp.CodeActionParams) -> list[lsp.CodeAction]:
    """
    Offer a QuickFix whenever the cursor range overlaps our DUMMY001 diagnostic.
    Reads the insertion metadata from diagnostic.data so we don't need to re-parse,
    and returns a WorkspaceEdit that inserts the handler stub above the first send().
    """
    actions: list[lsp.CodeAction] = []

    for diag in params.context.diagnostics:
        if diag.code != DIAGNOSTIC_CODE or not isinstance(diag.data, dict):
            continue

        insert_line: int = diag.data["insert_line"]
        handle_ref: str  = diag.data["handle_ref"]
        snippet = _build_fix(handle_ref, insert_line)

        edit = lsp.WorkspaceEdit(
            changes={
                params.text_document.uri: [
                    lsp.TextEdit(
                        range=lsp.Range(
                            start=lsp.Position(line=insert_line, character=0),
                            end=lsp.Position(line=insert_line, character=0),
                        ),
                        new_text=snippet,
                    )
                ]
            }
        )

        actions.append(
            lsp.CodeAction(
                title="Add handle_response() handler",
                kind=lsp.CodeActionKind.QuickFix,
                diagnostics=[diag],
                edit=edit,
                is_preferred=True,
            )
        )

    return actions


@ls.feature(lsp.TEXT_DOCUMENT_DID_OPEN)
def did_open(params: lsp.DidOpenTextDocumentParams) -> None:
    """Analyze a file as soon as it's opened, giving immediate feedback."""
    doc = params.text_document
    if doc.language_id == "python":
        _publish(doc.uri, doc.text)


@ls.feature(lsp.TEXT_DOCUMENT_DID_CHANGE)
def did_change(params: lsp.DidChangeTextDocumentParams) -> None:
    """Re-analyze on every edit so diagnostics update while typing.
    Reads the full document from the workspace rather than the raw change payload,
    which may only be a diff under incremental sync."""
    if params.content_changes:
        doc = ls.workspace.get_text_document(params.text_document.uri)
        _publish(doc.uri, doc.source)


@ls.feature(lsp.TEXT_DOCUMENT_DID_SAVE)
def did_save(params: lsp.DidSaveTextDocumentParams) -> None:
    """Re-analyze on save as a safety net, catching any state drift since the last change event."""
    doc = ls.workspace.get_text_document(params.text_document.uri)
    _publish(doc.uri, doc.source)


@ls.feature(lsp.TEXT_DOCUMENT_DID_CLOSE)
def did_close(params: lsp.DidCloseTextDocumentParams) -> None:
    """Clear diagnostics when a file is closed so stale warnings don't linger in the Problems panel."""
    ls.publish_diagnostics(params.text_document.uri, [])


if __name__ == "__main__":
    ls.start_io()