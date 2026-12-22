import * as vscode from "vscode";
import { CONFIG_SECTION } from "./config";
import { PythonManager } from "./pythonmanger";

const PYTHON_VARIABLE = "ROBOTCODE_PYTHON";

/**
 * Keeps `ROBOTCODE_PYTHON` in the terminals at the interpreter that RobotCode uses for their workspace folder, which the
 * scripts in `bundled/scripts` start; terminals outside every folder get the interpreter without a folder.
 */
export class TerminalPythonManager implements vscode.Disposable {
  private readonly _disposables: vscode.Disposable[];
  // one update after the other, so that a slower, older answer never overwrites a newer one
  private _updates: Promise<void> = Promise.resolve();

  constructor(
    private readonly collection: vscode.GlobalEnvironmentVariableCollection,
    private readonly pythonManager: PythonManager,
    private readonly outputChannel: vscode.OutputChannel,
  ) {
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

  /** Updates the given folders, or every folder and the terminals without a folder. */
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
