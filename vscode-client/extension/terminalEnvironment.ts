import * as vscode from "vscode";
import path from "path";
import { CONFIG_SECTION } from "./config";
import { PythonManager } from "./pythonmanger";

const PYTHON_VARIABLE = "ROBOTCODE_PYTHON";

/**
 * The environment that RobotCode gives VS Code's terminals, so that the scripts in `bundled/scripts` run the bundled
 * `robotcode` there: the scripts on the `PATH`, and `ROBOTCODE_PYTHON` kept at the interpreter that RobotCode uses for
 * the terminal's workspace folder; terminals outside every folder get the interpreter without a folder.
 */
export class TerminalEnvironment implements vscode.Disposable {
  private readonly _disposables: vscode.Disposable[];
  private readonly collection: vscode.GlobalEnvironmentVariableCollection;
  // one update after the other, so that a slower, older answer never overwrites a newer one
  private _updates: Promise<void> = Promise.resolve();

  constructor(
    context: vscode.ExtensionContext,
    private readonly pythonManager: PythonManager,
    private readonly outputChannel: vscode.OutputChannel,
  ) {
    const collection = (this.collection = context.environmentVariableCollection);
    collection.description = new vscode.MarkdownString("RobotCode specific variables.");
    collection.clear();

    const pathSeparator = process.platform === "win32" ? ";" : ":";
    collection.append("PATH", `${pathSeparator}${context.asAbsolutePath(path.join("bundled", "scripts"))}`, {
      applyAtShellIntegration: true,
    });
    collection.replace("ROBOTCODE_DISABLE_ANSI_LINKS", "1");
    collection.replace("ROBOTCODE_BUNDLED_ROBOTCODE_MAIN", pythonManager.robotCodeMain);
    if (context.storageUri) {
      collection.replace("ROBOTCODE_CACHE_DIR", context.storageUri.fsPath);
    }

    this._disposables = [
      pythonManager.onDidChangeEnvironment((event) => {
        if (event.reason !== "packages") this.update(event.folder === undefined ? undefined : [event.folder]);
      }),
      vscode.workspace.onDidChangeConfiguration((event) => {
        if (event.affectsConfiguration(`${CONFIG_SECTION}.python`)) this.update();
      }),
      vscode.workspace.onDidChangeWorkspaceFolders((event) => {
        for (const folder of event.removed) collection.getScoped({ workspaceFolder: folder }).clear();
        if (event.added.length > 0) this.update(event.added);
      }),
    ];

    this.update();
  }

  dispose(): void {
    vscode.Disposable.from(...this._disposables).dispose();
  }

  /** Updates `ROBOTCODE_PYTHON` for the given folders, or for every folder and the terminals without a folder. */
  private update(folders?: readonly vscode.WorkspaceFolder[]): void {
    const scopes = folders ?? [undefined, ...(vscode.workspace.workspaceFolders ?? [])];
    this._updates = this._updates.then(async () => {
      for (const folder of scopes) await this.updateScope(folder);
    });
  }

  private async updateScope(folder: vscode.WorkspaceFolder | undefined): Promise<void> {
    const collection = folder === undefined ? this.collection : this.collection.getScoped({ workspaceFolder: folder });
    try {
      const environment = await this.pythonManager.resolveEnvironment(folder);
      const executable = environment.problem === undefined ? environment.executable : undefined;

      // VS Code marks open terminals for a relaunch on every change, so an unchanged value is not set again
      if (executable === undefined) {
        if (collection.get(PYTHON_VARIABLE) !== undefined) collection.delete(PYTHON_VARIABLE);
      } else if (collection.get(PYTHON_VARIABLE)?.value !== executable) {
        collection.replace(PYTHON_VARIABLE, executable);
      }
    } catch (ex: unknown) {
      this.outputChannel.appendLine(
        `Cannot set ${PYTHON_VARIABLE} for ${folder?.uri.toString() ?? "terminals without a folder"}: ${ex?.toString() ?? ""}`,
      );
    }
  }
}
