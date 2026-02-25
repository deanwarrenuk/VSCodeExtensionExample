import * as path from "path";
import * as vscode from "vscode";
import {
  LanguageClient,
  LanguageClientOptions,
  ServerOptions,
  TransportKind,
} from "vscode-languageclient/node";

let client: LanguageClient | undefined;

/** Returns the Python interpreter to use for the server.
 *  Prefers an explicit setting, then a local .venv, then the system default. */
function getPythonCommand(context: vscode.ExtensionContext): string {
  const configured = vscode.workspace
    .getConfiguration("dummymsgAsyncLsp")
    .get<string>("pythonPath")
    ?.trim();
  if (configured) return configured;

  const venvPython = process.platform === "win32"
    ? context.asAbsolutePath(path.join("server", ".venv", "Scripts", "python.exe"))
    : context.asAbsolutePath(path.join("server", ".venv", "bin", "python"));
  return venvPython;
}

/** Builds and starts a fresh LanguageClient instance.
 *  Extracted so the restart command can create a clean client without reusing a stopped one. */
async function startClient(
  context: vscode.ExtensionContext,
  output: vscode.OutputChannel
): Promise<void> {
  const serverScript = context.asAbsolutePath(path.join("server", "server.py"));
  const pythonCmd = getPythonCommand(context);
  output.appendLine(`Starting server: ${pythonCmd} -u ${serverScript}`);

  const serverOptions: ServerOptions = {
    command: pythonCmd,
    args: ["-u", serverScript],  // -u = unbuffered stdio for reliable LSP communication
    transport: TransportKind.stdio,
  };

  const fileWatcher = vscode.workspace.createFileSystemWatcher("**/*.py");
  context.subscriptions.push(fileWatcher);

  const clientOptions: LanguageClientOptions = {
    documentSelector: [{ scheme: "file", language: "python" }],
    synchronize: { fileEvents: fileWatcher },
    outputChannel: output,
    traceOutputChannel: output,
  };

  client = new LanguageClient("dummymsgAsyncLsp", "dummymsg_async Language Server", serverOptions, clientOptions);
  client.onDidChangeState((e) => output.appendLine(`client state: ${e.newState}`));
  context.subscriptions.push(client);

  try {
    await client.start();
    output.appendLine("Language server started.");
  } catch (e: any) {
    output.appendLine(`Language server failed to start: ${e?.stack ?? e}`);
    vscode.window.showErrorMessage("dummymsg_async language server failed to start. See Output → dummymsgAsyncLsp.");
    client = undefined;
  }
}

/** Extension entry point — creates the output channel, registers the restart command, and starts the server. */
export async function activate(context: vscode.ExtensionContext): Promise<void> {
  const output = vscode.window.createOutputChannel("dummymsgAsyncLsp");
  context.subscriptions.push(output);
  output.appendLine("Activating dummymsgAsyncLsp...");

  context.subscriptions.push(
    vscode.commands.registerCommand("dummymsgAsyncLsp.restartServer", async () => {
      /** Stops the running server (if any) and starts a fresh one.
       *  Creates a new client instance rather than reusing the stopped one, which can be left in a broken state. */
      output.appendLine("Restarting language server...");
      if (client) {
        await client.stop().catch((e: any) => output.appendLine(`stop() error (ignored): ${e?.message ?? e}`));
        client = undefined;
      }
      await startClient(context, output);
      if (client) vscode.window.showInformationMessage("dummymsg_async language server restarted.");
    })
  );

  await startClient(context, output);
}

/** Extension teardown — stops the language server cleanly when VS Code shuts down or the extension is disabled. */
export async function deactivate(): Promise<void> {
  await client?.stop().catch(() => undefined);
  client = undefined;
}
